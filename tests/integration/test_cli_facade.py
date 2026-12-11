"""Integration tests for the SemanticGuard CLI facade and PipelineReport."""

from dataclasses import replace
from pathlib import Path
import subprocess
import sys

import pytest

from src.cfg import build_cfgs
from src.cli import facade
from src.cli import PipelineMode, PipelineReport, compare_sources, refactor_source
from src.contracts.symbolic_models import (
    ConcreteReturn,
    ReportStatus,
    Verdict,
)
from src.parser import parse
from src.semantics import analyze
from src.testgen import JUnitRunStatus, TestGenStatus, java_runner, verify_junit_test
from src.transformer import generate_source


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


@pytest.fixture
def compiled_targets(monkeypatch):
    compiled: list[dict[str, str]] = []
    run = subprocess.run

    def record_compilation(command, **kwargs):
        java_files = [Path(arg) for arg in command[1:] if arg.endswith(".java")]
        if Path(command[0]).stem == "javac" and any(p.name == "Target.java" for p in java_files):
            compiled.append({file.name: file.read_text(encoding="utf-8") for file in java_files})
        return run(command, **kwargs)

    monkeypatch.setattr(subprocess, "run", record_compilation)
    return compiled


@pytest.mark.parametrize("mode", ("compare", "refactor"))
def test_facade_compiles_only_the_regenerated_selected_methods(monkeypatch, compiled_targets, mode):
    v1 = (
        "int unselected() {return 0;}\n boolean isAdult( int age,boolean member ) {\n"
        "// EDITOR_ONLY_ORIGINAL\n if (age>=18 && member){return true;} else {return false;}\n}"
    )
    v2 = "boolean isAdult(int age, boolean member){ /* EDITOR_ONLY_MODIFIED */return age>18&&member;}"

    def unexpected_frontend(*args):
        pytest.fail("B2 ran the frontend again instead of using the validated unit")

    monkeypatch.setattr(java_runner, "parse", unexpected_frontend)
    monkeypatch.setattr(java_runner, "analyze", unexpected_frontend)

    if mode == "compare":
        report = compare_sources(v1, v2 + "\n int unselected() {return 1;}", function_name="isAdult")
    else:
        # Introduce an off-by-one proposal to exercise refactoring's regression path.
        propose = facade.propose
        changed = analyze(parse(v2))
        cfg, = build_cfgs(changed)

        def propose_bug(checked, compare):
            proposal, = propose(checked, compare)
            return (replace(
                proposal,
                source=v2,
                transformed=changed.program.functions[0],
                transformed_cfg=cfg,
                comparison=compare(proposal.original_cfg, cfg),
            ),)

        monkeypatch.setattr(facade, "propose", propose_bug)
        report = refactor_source(v1)

    assert report.testgen is not None and report.testgen.status is TestGenStatus.GENERATED, report
    assert report.modified is not None
    assert len(compiled_targets) == 2
    for artifacts, compiled in zip((report.original, report.modified), compiled_targets):
        assert artifacts.ast is not None
        method = next(fn for fn in artifacts.ast.functions if fn.name == "isAdult")
        assert compiled["Target.java"] == java_runner.wrap_target_class(generate_source(method))


def test_junit_compiles_regenerated_target_and_separate_test_artifact(compiled_targets):
    v1 = "boolean isAdult( int age ) {/* EDITOR_ONLY */return age>=18;}"
    v2 = "boolean isAdult(int age){return age>18;}"
    report = compare_sources(v1, v2)
    assert report.testgen is not None and report.testgen.test is not None
    artifact = report.testgen.test
    assert verify_junit_test(artifact, v1).status is JUnitRunStatus.PASSED

    assert report.original.ast is not None
    assert compiled_targets[-1] == {
        "Target.java": java_runner.wrap_target_class(generate_source(report.original.ast)),
        artifact.file_name: artifact.content,
    }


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
