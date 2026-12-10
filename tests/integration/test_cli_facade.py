"""Integration tests for the SemanticGuard CLI facade and PipelineReport."""

from pathlib import Path
import subprocess
import sys

from src.cli import PipelineMode, PipelineReport, compare_sources, refactor_source
from src.contracts.symbolic_models import (
    ConcreteReturn,
    ReportStatus,
    Verdict,
)
from src.testgen import JUnitRunStatus, TestGenStatus, verify_junit_test


def test_compare_sources_equivalent_and_json_roundtrip():
    v1 = """
    int max(int a, int b) {
        if (a > b) {
            return a;
        } else {
            return b;
        }
    }
    """
    v2 = """
    int max(int x, int y) {
        return x >= y ? x : y;
    }
    """
    report = compare_sources(v1, v2)
    assert report.mode is PipelineMode.COMPARE
    assert report.status is ReportStatus.COMPLETED
    assert report.function_name == "max"
    assert report.result is not None
    assert report.result.verdict is Verdict.EQUIVALENT
    assert report.testgen is None
    assert report.original.ast is not None
    assert report.original.symbol_table is not None
    assert report.original.cfg is not None
    assert report.original.ast_dot and "digraph AST" in report.original.ast_dot
    assert report.original.cfg_dot and "digraph CFG" in report.original.cfg_dot
    assert len(report.original.paths) >= 2
    assert report.modified is not None and len(report.modified.paths) >= 2

    assert PipelineReport.from_json(report.to_json()) == report


def test_compare_sources_age_18_witness_highlight_and_junit():
    v1 = """
    boolean isAdult(int age) {
        if (age >= 18) {
            return true;
        }
        return false;
    }
    """
    v2 = """
    boolean isAdult(int age) {
        if (age > 18) {
            return true;
        }
        return false;
    }
    """
    report = compare_sources(v1, v2)
    assert report.status is ReportStatus.COMPLETED
    assert report.result is not None
    assert report.result.verdict is Verdict.NON_EQUIVALENT
    assert report.result.counterexample is not None
    assert report.result.counterexample.inputs == (18,)
    assert report.result.counterexample.original == ConcreteReturn(True)
    assert report.result.counterexample.modified == ConcreteReturn(False)

    # Counterexample traces & highlighted DOT generated for both versions
    assert report.original.counterexample_trace
    assert report.original.highlighted_cfg_dot
    assert "#D93025" in report.original.highlighted_cfg_dot
    assert report.modified is not None
    assert report.modified.counterexample_trace
    assert report.modified.highlighted_cfg_dot

    # JUnit 5 test reproduced in Java and passes v1 / fails v2
    assert report.testgen is not None
    assert report.testgen.status is TestGenStatus.GENERATED
    assert report.testgen.reproduced_in_java is True
    assert report.testgen.test is not None
    assert verify_junit_test(report.testgen.test, v1).status is JUnitRunStatus.PASSED
    assert verify_junit_test(report.testgen.test, v2).status is JUnitRunStatus.ASSERTION_FAILED

    assert PipelineReport.from_json(report.to_json()) == report


def test_refactor_source_proposal_and_json_roundtrip():
    source = """
    int guarded(boolean enabled, int divisor) {
        if (enabled) {
            if (8 / divisor > 1) {
                return 1;
            }
        }
        return 0;
    }
    """
    report = refactor_source(source)
    assert report.mode is PipelineMode.REFACTOR
    assert report.status is ReportStatus.COMPLETED
    assert len(report.proposals) == 1
    assert report.selected_proposal_index == 0
    assert report.proposals[0].rule == "merge-nested-if"
    assert report.proposals[0].recommended is True
    assert report.result is not None
    assert report.result.verdict is Verdict.EQUIVALENT
    assert report.modified is not None
    assert report.modified.cfg is not None
    assert report.modified.paths

    assert PipelineReport.from_json(report.to_json()) == report


def test_invalid_source_preserves_partial_artifacts_and_diagnostics():
    valid_v1 = "int f(int x) { return x + 1; }"
    semantic_err_v2 = "int f(int x) { return x + true; }"

    report = compare_sources(valid_v1, semantic_err_v2)
    assert report.status is ReportStatus.INVALID_INPUT
    assert report.result is None
    assert report.diagnostics
    assert report.diagnostics[0].stage == "semantic"
    assert report.diagnostics[0].version == "modified"
    assert report.diagnostics[0].line is not None
    # Original succeeded through CFG; modified preserved AST before semantic error
    assert report.original.cfg is not None
    assert report.original.cfg_dot is not None
    assert report.modified is not None
    assert report.modified.ast is not None
    assert report.modified.ast_dot is not None
    assert report.modified.cfg is None
    assert "solver" in report.skipped_stages
    assert "testgen" in report.skipped_stages

    assert PipelineReport.from_json(report.to_json()) == report


def test_cli_entrypoint_compare_and_refactor(tmp_path: Path):
    v1_file = tmp_path / "v1.java"
    v2_file = tmp_path / "v2.java"
    json_out = tmp_path / "report.json"
    junit_dir = tmp_path / "junit"

    v1_file.write_text("boolean isAdult(int age) { return age >= 18; }\n", encoding="utf-8")
    v2_file.write_text("boolean isAdult(int age) { return age > 18; }\n", encoding="utf-8")

    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "src.cli",
            "compare",
            str(v1_file),
            str(v2_file),
            "--json",
            "--json-out",
            str(json_out),
            "--junit-out",
            str(junit_dir),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    parsed = PipelineReport.from_json(proc.stdout)
    assert parsed.result is not None
    assert parsed.result.verdict is Verdict.NON_EQUIVALENT
    assert json_out.is_file()
    assert (junit_dir / "IsAdultRegressionTest.java").is_file()
