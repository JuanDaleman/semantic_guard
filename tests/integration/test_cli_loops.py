"""Integration tests for B2.4: CLI facade, PipelineReport, and DOT highlighting with loops."""

from pathlib import Path
import subprocess
import sys

from src.cli import PipelineMode, PipelineReport, compare_sources, refactor_source
from src.contracts.cfg_models import ControlFlowGraphV2
from src.contracts.symbolic_models import ConcreteReturn, ReportStatus, Verdict
from src.testgen import JUnitRunStatus, TestGenStatus, verify_junit_test


def test_compare_sources_exact_bound_and_v2_json_roundtrip():
    v1 = "int f() { int i = 0; while (i < 2) { i = i + 1; } return i; }"
    v2 = "int f() { return 2; }"

    rep_none = compare_sources(v1, v2)
    assert rep_none.status is ReportStatus.UNSUPPORTED
    assert rep_none.max_loop_iterations is None
    assert rep_none.diagnostics

    rep_k1 = compare_sources(v1, v2, max_loop_iterations=1)
    assert rep_k1.status is ReportStatus.COMPLETED
    assert rep_k1.max_loop_iterations == 1
    assert rep_k1.result is not None
    assert rep_k1.result.verdict is Verdict.UNKNOWN
    assert any("LOOP_LIMIT" in r for r in rep_k1.result.reasons)
    assert isinstance(rep_k1.original.cfg, ControlFlowGraphV2)
    assert PipelineReport.from_json(rep_k1.to_json()) == rep_k1

    rep_k2 = compare_sources(v1, v2, max_loop_iterations=2)
    assert rep_k2.status is ReportStatus.COMPLETED
    assert rep_k2.max_loop_iterations == 2
    assert rep_k2.result is not None
    assert rep_k2.result.verdict is Verdict.EQUIVALENT
    assert PipelineReport.from_json(rep_k2.to_json()) == rep_k2


def test_compare_sources_for_loop_witness_repeated_visits_and_junit():
    v1 = "int f() { int x = 0; for (int i = 0; i < 2; i = i + 1) { x = x + 1; } return x; }"
    v2 = "int f() { int x = 0; for (int i = 0; i < 1; i = i + 1) { x = x + 1; } return x; }"

    rep = compare_sources(v1, v2, max_loop_iterations=2)
    assert rep.status is ReportStatus.COMPLETED
    assert rep.max_loop_iterations == 2
    assert rep.result is not None
    assert rep.result.verdict is Verdict.NON_EQUIVALENT
    assert rep.result.counterexample is not None
    assert rep.result.counterexample.inputs == ()
    assert rep.result.counterexample.original == ConcreteReturn(2)
    assert rep.result.counterexample.modified == ConcreteReturn(1)

    # Trace includes repeated visits to loop header and highlighted DOT shows visit count & back-edge
    assert len(rep.original.counterexample_trace) > len(set(rep.original.counterexample_trace))
    assert rep.original.highlighted_cfg_dot is not None
    assert "visitas: x" in rep.original.highlighted_cfg_dot
    assert "(regreso)" in rep.original.highlighted_cfg_dot

    assert rep.testgen is not None
    assert rep.testgen.status is TestGenStatus.GENERATED
    assert rep.testgen.test is not None
    assert verify_junit_test(rep.testgen.test, v1).status is JUnitRunStatus.PASSED
    assert verify_junit_test(rep.testgen.test, v2).status is JUnitRunStatus.ASSERTION_FAILED
    assert PipelineReport.from_json(rep.to_json()) == rep


def test_invalid_loop_bound_returns_invalid_input_diagnostic():
    rep = compare_sources("int f(){return 0;}", "int f(){return 0;}", max_loop_iterations=-1)
    assert rep.status is ReportStatus.INVALID_INPUT
    assert rep.diagnostics
    assert rep.diagnostics[0].stage == "config"


def test_refactor_source_with_loop_bound():
    src = """
    boolean scan(int n) {
        int i = 0;
        while (i < 2) {
            if (i == n) {
                if (n > 0) {
                    return true;
                }
            }
            i = i + 1;
        }
        return false;
    }
    """
    rep_none = refactor_source(src)
    assert rep_none.status is ReportStatus.UNSUPPORTED

    rep_k1 = refactor_source(src, max_loop_iterations=1)
    assert rep_k1.mode is PipelineMode.REFACTOR
    assert rep_k1.status is ReportStatus.COMPLETED
    assert rep_k1.max_loop_iterations == 1
    assert rep_k1.proposals and rep_k1.proposals[0].recommended is False
    assert rep_k1.result is not None and rep_k1.result.verdict is Verdict.UNKNOWN

    rep_k2 = refactor_source(src, max_loop_iterations=2)
    assert rep_k2.status is ReportStatus.COMPLETED
    assert rep_k2.max_loop_iterations == 2
    assert rep_k2.proposals and rep_k2.proposals[0].recommended is True
    assert rep_k2.result is not None and rep_k2.result.verdict is Verdict.EQUIVALENT
    assert PipelineReport.from_json(rep_k2.to_json()) == rep_k2


def test_cli_entrypoint_accepts_loop_bound_flag(tmp_path: Path):
    v1 = tmp_path / "loop_v1.java"
    v2 = tmp_path / "loop_v2.java"
    junit_dir = tmp_path / "junit"
    v1.write_text(
        "int f() { int x = 0; for (int i = 0; i < 2; i = i + 1) { x = x + 1; } return x; }\n",
        encoding="utf-8",
    )
    v2.write_text(
        "int f() { int x = 0; for (int i = 0; i < 1; i = i + 1) { x = x + 1; } return x; }\n",
        encoding="utf-8",
    )

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.cli",
            "compare",
            str(v1),
            str(v2),
            "-k",
            "2",
            "--json",
            "--junit-out",
            str(junit_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    report = PipelineReport.from_json(proc.stdout)
    assert report.max_loop_iterations == 2
    assert report.result is not None and report.result.verdict is Verdict.NON_EQUIVALENT
    assert (junit_dir / "FRegressionTest.java").is_file()
