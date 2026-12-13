"""Integration tests for B2.5: Streamlit Workbench with bounded loops."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.contracts.symbolic_models import ConcreteReturn, ReportStatus, Verdict
from src.testgen import JUnitRunStatus, verify_junit_test

APP_PATH = Path(__file__).resolve().parents[2] / "src" / "ui" / "app.py"


def test_workbench_exact_bound_while_k1_unknown_and_k2_equivalent():
    v1 = "int f() { int i = 0; while (i < 2) { i = i + 1; } return i; }"
    v2 = "int f() { return 2; }"

    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.run()
    assert not at.exception

    # Without enabling loop bound -> UNSUPPORTED diagnostic, no crash, no JUnit download
    at.text_area(key="v1_source").set_value(v1)
    at.text_area(key="v2_source").set_value(v2)
    at.button(key="run_compare_btn").click().run()
    assert not at.exception
    assert at.session_state["last_report"].status is ReportStatus.UNSUPPORTED
    assert not any(
        "RegressionTest.java" in btn.proto.label for btn in at.get("download_button")
    )

    # Enable loop bound with k=1 -> UNKNOWN with LOOP_LIMIT warning, still no JUnit download
    at.checkbox(key="enable_loop_bound").check().run()
    at.number_input(key="loop_bound_k").set_value(1).run()
    at.button(key="run_compare_btn").click().run()
    assert not at.exception
    rep1 = at.session_state["last_report"]
    assert rep1.max_loop_iterations == 1
    assert rep1.result is not None and rep1.result.verdict is Verdict.UNKNOWN
    assert any("UNKNOWN" in w.value for w in at.warning)
    assert any("LOOP_LIMIT" in w.value for w in at.warning)
    assert not any(
        "RegressionTest.java" in btn.proto.label for btn in at.get("download_button")
    )

    # Increase bound to k=2 -> EQUIVALENT
    at.number_input(key="loop_bound_k").set_value(2).run()
    at.button(key="run_compare_btn").click().run()
    assert not at.exception
    rep2 = at.session_state["last_report"]
    assert rep2.max_loop_iterations == 2
    assert rep2.result is not None and rep2.result.verdict is Verdict.EQUIVALENT
    assert any("EQUIVALENT" in s.value for s in at.success)
    assert not any(
        "RegressionTest.java" in btn.proto.label for btn in at.get("download_button")
    )


def test_workbench_for_loop_difference_generates_and_downloads_junit():
    v1 = "int f() { int x = 0; for (int i = 0; i < 2; i = i + 1) { x = x + 1; } return x; }"
    v2 = "int f() { int x = 0; for (int i = 0; i < 1; i = i + 1) { x = x + 1; } return x; }"

    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.run()
    at.checkbox(key="enable_loop_bound").check().run()
    at.number_input(key="loop_bound_k").set_value(2).run()
    at.text_area(key="v1_source").set_value(v1)
    at.text_area(key="v2_source").set_value(v2)
    at.button(key="run_compare_btn").click().run()
    assert not at.exception

    rep = at.session_state["last_report"]
    assert rep.status is ReportStatus.COMPLETED
    assert rep.max_loop_iterations == 2
    assert rep.result is not None and rep.result.verdict is Verdict.NON_EQUIVALENT
    assert rep.result.counterexample is not None
    assert rep.result.counterexample.inputs == ()
    assert rep.result.counterexample.original == ConcreteReturn(2)
    assert rep.result.counterexample.modified == ConcreteReturn(1)

    assert rep.testgen is not None and rep.testgen.reproduced_in_java is True
    assert rep.testgen.test is not None
    assert any(
        btn.proto.label == "Descargar FRegressionTest.java"
        for btn in at.get("download_button")
    )

    assert verify_junit_test(rep.testgen.test, v1).status is JUnitRunStatus.PASSED
    assert verify_junit_test(rep.testgen.test, v2).status is JUnitRunStatus.ASSERTION_FAILED
