"""Integration tests for SemanticGuard Workbench (Streamlit UI over src.cli)."""

import ast as py_ast
from pathlib import Path

from streamlit.runtime.memory_media_file_storage import MemoryMediaFileStorage
from streamlit.testing.v1 import AppTest

from src.contracts.symbolic_models import ConcreteReturn, Verdict
from src.testgen import JUnitRunStatus, verify_junit_test

APP_PATH = Path(__file__).resolve().parents[2] / "src" / "ui" / "app.py"


def test_ui_imports_only_cli_facade():
    tree = py_ast.parse(APP_PATH.read_text(encoding="utf-8"))
    forbidden_prefixes = (
        "src.parser",
        "src.semantics",
        "src.cfg",
        "src.transformer",
        "src.symbolic",
        "src.solver",
        "src.testgen",
        "src.contracts",
        "z3",
    )
    imported: list[str] = []
    for node in py_ast.walk(tree):
        if isinstance(node, py_ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, py_ast.ImportFrom) and node.module:
            imported.append(node.module)
    for mod in imported:
        assert not any(mod == p or mod.startswith(p + ".") for p in forbidden_prefixes), (
            f"src/ui/app.py must consume only src.cli, found forbidden import {mod!r}"
        )


def test_workbench_age_18_end_to_end_and_junit_download(monkeypatch):
    v1 = "boolean isAdult(int age) { return age >= 18; }"
    v2 = "boolean isAdult(int age) { return age > 18; }"
    downloads = {}
    load_file = MemoryMediaFileStorage.load_and_get_id

    def record_download(storage, data, mimetype, kind, filename=None):
        file_id = load_file(storage, data, mimetype, kind, filename)
        if filename == "IsAdultRegressionTest.java":
            downloads[storage.get_url(file_id)] = data
        return file_id

    monkeypatch.setattr(MemoryMediaFileStorage, "load_and_get_id", record_download)
    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.run()
    assert not at.exception

    at.text_area(key="v1_source").set_value(v1)
    at.text_area(key="v2_source").set_value(v2)
    at.button(key="run_compare_btn").click().run()
    assert not at.exception

    error_texts = [el.value for el in at.error]
    assert any("NON_EQUIVALENT" in text for text in error_texts)

    metric_values = [el.value for el in at.metric]
    assert "age = 18" in metric_values

    report = at.session_state["last_report"]
    assert report.result is not None and report.result.verdict is Verdict.NON_EQUIVALENT
    assert report.result.counterexample is not None
    assert report.result.counterexample.inputs == (18,)
    assert report.original.cfg is not None and report.original.cfg.parameters[0].name == "age"
    assert report.testgen is not None
    assert report.testgen.reproduced_in_java is True
    assert report.testgen.java_original == ConcreteReturn(True)
    assert report.testgen.java_modified == ConcreteReturn(False)
    artifact = report.testgen.test
    assert artifact is not None and artifact.file_name == "IsAdultRegressionTest.java"
    assert "assertEquals(true, target.isAdult(18));" in artifact.content

    download, = [
        button.proto for button in at.get("download_button")
        if button.proto.label == "Descargar IsAdultRegressionTest.java"
    ]
    assert downloads[download.url] == artifact.content.encode("utf-8")

    original = verify_junit_test(artifact, v1)
    modified = verify_junit_test(artifact, v2)
    identity = "IsAdultRegressionTest#regressionForIsAdult()"
    assert original.status is JUnitRunStatus.PASSED, original
    assert original.diagnostic and identity in original.diagnostic
    assert modified.status is JUnitRunStatus.ASSERTION_FAILED, modified
    assert modified.diagnostic and identity in modified.diagnostic
    assert "expected: <true> but was: <false>" in modified.diagnostic
    print(f"age=18 {identity} | v1 {original.status.value} | v2 {modified.status.value}")


def test_workbench_equivalent_comparison_omits_junit():
    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.run()
    same_code = "boolean isAdult(int age) { return age >= 18; }\n"
    at.text_area(key="v1_source").set_value(same_code)
    at.text_area(key="v2_source").set_value(same_code)
    at.button(key="run_compare_btn").click().run()
    assert not at.exception

    success_texts = [el.value for el in at.success]
    assert any("EQUIVALENT" in text for text in success_texts)
    report = at.session_state["last_report"]
    assert report.testgen is None


def test_workbench_partial_report_on_invalid_input():
    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.run()
    at.text_area(key="v1_source").set_value("int f(int x) { return x + 1; }\n")
    at.text_area(key="v2_source").set_value("int f(int x) { return x + true; }\n")
    at.button(key="run_compare_btn").click().run()
    assert not at.exception

    error_texts = [el.value for el in at.error]
    assert any("INVALID_INPUT" in text for text in error_texts)
    report = at.session_state["last_report"]
    assert report.original.cfg is not None
    assert report.modified is not None and report.modified.ast is not None
    assert report.diagnostics


def test_workbench_refactor_mode():
    at = AppTest.from_file(str(APP_PATH), default_timeout=20)
    at.run()
    at.radio(key="mode_radio").set_value("refactor").run()
    assert not at.exception

    at.text_area(key="v1_source").set_value(
        "boolean isEligible(int age, boolean member) {\n"
        "    if (age >= 18 && member) {\n"
        "        return true;\n"
        "    } else {\n"
        "        return false;\n"
        "    }\n"
        "}\n"
    )
    at.button(key="run_refactor_btn").click().run()
    assert not at.exception

    success_texts = [el.value for el in at.success]
    assert any("EQUIVALENT" in text for text in success_texts)
    report = at.session_state["last_report"]
    assert report.proposals and report.proposals[0].recommended is True
