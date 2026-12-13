"""Integration facade orchestrating A1-A4 and B1-B2 into a serializable report."""

from __future__ import annotations

from dataclasses import dataclass, replace

from src.cfg import ast_to_dot, build_cfgs, cfg_to_dot
from src.contracts.ast_nodes import ProgramNode
from src.contracts.cfg_models import ControlFlowGraph, LoopBound
from src.contracts.symbolic_models import ReportStatus, Verdict
from src.parser import Diagnostic, parse
from src.semantics import SemanticResult, analyze
from src.solver import UnsupportedComparisonError, compare, compare_report, trace_cfg
from src.testgen import generate_regression_test, signature_from_cfg
from src.transformer import propose

from .dot_highlight import render_highlighted_cfg_dot
from .models import (
    PipelineMode,
    PipelineReport,
    ProposalSummary,
    StageDiagnostic,
    VersionArtifacts,
)


@dataclass
class _FrontendOutcome:
    artifacts: VersionArtifacts
    semantic: SemanticResult | None
    cfgs: tuple[ControlFlowGraph, ...]
    diagnostics: tuple[StageDiagnostic, ...]
    failed_stage: str | None


def _convert_diagnostics(
    items: tuple[Diagnostic, ...],
    version: str,
) -> tuple[StageDiagnostic, ...]:
    return tuple(
        StageDiagnostic(
            stage=diag.phase,
            version=version,
            message=diag.message,
            line=diag.line,
            column=diag.column,
        )
        for diag in items
    )


def _run_frontend(source: str, label: str) -> _FrontendOutcome:
    parsed = parse(source)
    if not isinstance(parsed, ProgramNode):
        diags = _convert_diagnostics(parsed, label)
        stage = diags[0].stage if diags else "syntax"
        return _FrontendOutcome(
            artifacts=VersionArtifacts(label=label, source=source),
            semantic=None,
            cfgs=(),
            diagnostics=diags,
            failed_stage=stage,
        )

    ast_dot = ast_to_dot(parsed)
    available = tuple(fn.name for fn in parsed.functions)

    checked = analyze(parsed)
    if not isinstance(checked, SemanticResult):
        diags = _convert_diagnostics(checked, label)
        return _FrontendOutcome(
            artifacts=VersionArtifacts(
                label=label,
                source=source,
                available_functions=available,
                ast=parsed,
                ast_dot=ast_dot,
            ),
            semantic=None,
            cfgs=(),
            diagnostics=diags,
            failed_stage="semantic",
        )

    cfgs = build_cfgs(checked)
    artifacts = VersionArtifacts(
        label=label,
        source=source,
        available_functions=tuple(cfg.function_name for cfg in cfgs),
        ast=checked.program,
        symbol_table=checked.symbol_table,
        ast_dot=ast_to_dot(checked.program),
    )
    return _FrontendOutcome(
        artifacts=artifacts,
        semantic=checked,
        cfgs=cfgs,
        diagnostics=(),
        failed_stage=None,
    )


def _select_cfg_pair(
    orig_cfgs: tuple[ControlFlowGraph, ...],
    mod_cfgs: tuple[ControlFlowGraph, ...],
    function_name: str | None,
    modified_function_name: str | None,
) -> tuple[ControlFlowGraph | None, ControlFlowGraph | None, tuple[StageDiagnostic, ...]]:
    orig_by_name = {cfg.function_name: cfg for cfg in orig_cfgs}
    mod_by_name = {cfg.function_name: cfg for cfg in mod_cfgs}

    if function_name is not None:
        orig_cfg = orig_by_name.get(function_name)
        if orig_cfg is None:
            return (
                None,
                None,
                (
                    StageDiagnostic(
                        stage="selection",
                        version="original",
                        message=f"Method {function_name!r} not found in original source",
                    ),
                ),
            )
        target_mod_name = modified_function_name or function_name
        mod_cfg = mod_by_name.get(target_mod_name)
        if mod_cfg is None and modified_function_name is None and len(mod_cfgs) == 1:
            mod_cfg = mod_cfgs[0]
        if mod_cfg is None:
            return (
                orig_cfg,
                None,
                (
                    StageDiagnostic(
                        stage="selection",
                        version="modified",
                        message=f"Method {target_mod_name!r} not found in modified source",
                    ),
                ),
            )
        return orig_cfg, mod_cfg, ()

    if len(orig_cfgs) == 1 and len(mod_cfgs) == 1:
        return orig_cfgs[0], mod_cfgs[0], ()

    common = [cfg.function_name for cfg in orig_cfgs if cfg.function_name in mod_by_name]
    if len(common) == 1:
        name = common[0]
        return orig_by_name[name], mod_by_name[name], ()
    if len(common) > 1:
        name = common[0]
        return orig_by_name[name], mod_by_name[name], ()

    return (
        None,
        None,
        (
            StageDiagnostic(
                stage="selection",
                version="pipeline",
                message=(
                    "Could not pair methods automatically across versions; "
                    "specify function_name and modified_function_name."
                ),
            ),
        ),
    )


def _skipped_after(failed_stage: str | None) -> tuple[str, ...]:
    if failed_stage in ("lexical", "syntax"):
        return ("semantics", "cfg", "symbolic", "solver", "testgen")
    if failed_stage == "semantic":
        return ("cfg", "symbolic", "solver", "testgen")
    if failed_stage == "selection":
        return ("symbolic", "solver", "testgen")
    if failed_stage == "solver":
        return ("testgen",)
    return ()


def compare_sources(
    original_source: str,
    modified_source: str,
    *,
    function_name: str | None = None,
    modified_function_name: str | None = None,
    generate_test: bool = True,
    timeout_ms: int = 5000,
    max_queries: int | None = None,
    max_loop_iterations: int | None = None,
    replay_max_steps: int = 10_000,
) -> PipelineReport:
    """Run the full comparison pipeline from two MiniJava source strings."""
    try:
        try:
            bound = LoopBound(max_loop_iterations).max_loop_iterations
        except ValueError as exc:
            return PipelineReport(
                mode=PipelineMode.COMPARE,
                status=ReportStatus.INVALID_INPUT,
                original=VersionArtifacts(label="original", source=original_source),
                modified=VersionArtifacts(label="modified", source=modified_source),
                diagnostics=(StageDiagnostic(stage="config", version="pipeline", message=str(exc)),),
                skipped_stages=("parser", "semantics", "cfg", "symbolic", "solver", "testgen"),
            )

        orig_fe = _run_frontend(original_source, "original")
        mod_fe = _run_frontend(modified_source, "modified")

        orig_artifacts = orig_fe.artifacts
        mod_artifacts = mod_fe.artifacts

        # Populate default CFG/DOT previews when a single function succeeded on one side.
        if len(orig_fe.cfgs) == 1:
            c0 = orig_fe.cfgs[0]
            orig_artifacts = replace(
                orig_artifacts,
                function_name=c0.function_name,
                cfg=c0,
                cfg_dot=cfg_to_dot(c0),
            )
        if len(mod_fe.cfgs) == 1:
            c1 = mod_fe.cfgs[0]
            mod_artifacts = replace(
                mod_artifacts,
                function_name=c1.function_name,
                cfg=c1,
                cfg_dot=cfg_to_dot(c1),
            )

        fe_diags = orig_fe.diagnostics + mod_fe.diagnostics
        if fe_diags:
            earliest = orig_fe.failed_stage or mod_fe.failed_stage
            if "lexical" in {d.stage for d in fe_diags} or "syntax" in {d.stage for d in fe_diags}:
                earliest = "syntax"
            return PipelineReport(
                mode=PipelineMode.COMPARE,
                status=ReportStatus.INVALID_INPUT,
                original=orig_artifacts,
                modified=mod_artifacts,
                diagnostics=fe_diags,
                skipped_stages=_skipped_after(earliest),
                max_loop_iterations=bound,
            )

        orig_cfg, mod_cfg, sel_diags = _select_cfg_pair(
            orig_fe.cfgs,
            mod_fe.cfgs,
            function_name,
            modified_function_name,
        )
        if orig_cfg is not None:
            orig_artifacts = replace(
                orig_artifacts,
                function_name=orig_cfg.function_name,
                cfg=orig_cfg,
                cfg_dot=cfg_to_dot(orig_cfg),
            )
        if mod_cfg is not None:
            mod_artifacts = replace(
                mod_artifacts,
                function_name=mod_cfg.function_name,
                cfg=mod_cfg,
                cfg_dot=cfg_to_dot(mod_cfg),
            )
        if sel_diags or orig_cfg is None or mod_cfg is None:
            return PipelineReport(
                mode=PipelineMode.COMPARE,
                status=ReportStatus.INVALID_INPUT,
                original=orig_artifacts,
                modified=mod_artifacts,
                function_name=orig_cfg.function_name if orig_cfg else function_name,
                diagnostics=sel_diags,
                skipped_stages=_skipped_after("selection"),
                max_loop_iterations=bound,
            )

        analysis = compare_report(
            orig_cfg,
            mod_cfg,
            timeout_ms=timeout_ms,
            max_queries=max_queries,
            max_loop_iterations=bound,
            replay_max_steps=replay_max_steps,
        )
        orig_artifacts = replace(orig_artifacts, paths=analysis.original_paths)
        mod_artifacts = replace(mod_artifacts, paths=analysis.modified_paths)

        if analysis.status is not ReportStatus.COMPLETED or analysis.result is None:
            solver_diags = tuple(
                StageDiagnostic(stage="solver", version="pipeline", message=msg)
                for msg in analysis.diagnostics
            )
            return PipelineReport(
                mode=PipelineMode.COMPARE,
                status=analysis.status,
                original=orig_artifacts,
                modified=mod_artifacts,
                function_name=orig_cfg.function_name,
                diagnostics=solver_diags,
                skipped_stages=_skipped_after("solver"),
                max_loop_iterations=bound,
            )

        result = analysis.result
        testgen_result = None
        skipped: tuple[str, ...] = ()

        if result.verdict is Verdict.NON_EQUIVALENT and result.counterexample is not None:
            witness = result.counterexample
            _, orig_trace = trace_cfg(orig_cfg, witness.inputs, max_steps=replay_max_steps)
            _, mod_trace = trace_cfg(mod_cfg, witness.inputs, max_steps=replay_max_steps)
            orig_artifacts = replace(
                orig_artifacts,
                counterexample_trace=orig_trace,
                highlighted_cfg_dot=render_highlighted_cfg_dot(orig_cfg, orig_trace),
            )
            mod_artifacts = replace(
                mod_artifacts,
                counterexample_trace=mod_trace,
                highlighted_cfg_dot=render_highlighted_cfg_dot(mod_cfg, mod_trace),
            )
            if generate_test:
                assert orig_fe.semantic is not None and mod_fe.semantic is not None
                sig = signature_from_cfg(orig_cfg, mod_cfg)
                testgen_result = generate_regression_test(
                    witness,
                    sig,
                    orig_fe.semantic,
                    mod_fe.semantic,
                )
            else:
                skipped = ("testgen",)
        else:
            skipped = ("testgen",)

        return PipelineReport(
            mode=PipelineMode.COMPARE,
            status=ReportStatus.COMPLETED,
            original=orig_artifacts,
            modified=mod_artifacts,
            function_name=orig_cfg.function_name,
            result=result,
            testgen=testgen_result,
            skipped_stages=skipped,
            max_loop_iterations=bound,
        )
    except Exception as exc:
        return PipelineReport(
            mode=PipelineMode.COMPARE,
            status=ReportStatus.ANALYSIS_ERROR,
            original=VersionArtifacts(label="original", source=original_source),
            modified=VersionArtifacts(label="modified", source=modified_source),
            diagnostics=(
                StageDiagnostic(
                    stage="internal",
                    version="pipeline",
                    message=f"Unexpected analysis error: {exc}",
                ),
            ),
            skipped_stages=("solver", "testgen"),
        )


def refactor_source(
    source: str,
    *,
    proposal_index: int = 0,
    generate_test: bool = True,
    timeout_ms: int = 5000,
    max_queries: int | None = None,
    max_loop_iterations: int | None = None,
    replay_max_steps: int = 10_000,
) -> PipelineReport:
    """Generate validated refactoring proposals from MiniJava source."""
    try:
        try:
            bound = LoopBound(max_loop_iterations).max_loop_iterations
        except ValueError as exc:
            return PipelineReport(
                mode=PipelineMode.REFACTOR,
                status=ReportStatus.INVALID_INPUT,
                original=VersionArtifacts(label="original", source=source),
                diagnostics=(StageDiagnostic(stage="config", version="pipeline", message=str(exc)),),
                skipped_stages=("parser", "semantics", "cfg", "transformer", "solver", "testgen"),
            )

        orig_fe = _run_frontend(source, "original")
        orig_artifacts = orig_fe.artifacts

        if len(orig_fe.cfgs) == 1:
            c0 = orig_fe.cfgs[0]
            orig_artifacts = replace(
                orig_artifacts,
                function_name=c0.function_name,
                cfg=c0,
                cfg_dot=cfg_to_dot(c0),
            )

        if orig_fe.diagnostics or orig_fe.semantic is None:
            return PipelineReport(
                mode=PipelineMode.REFACTOR,
                status=ReportStatus.INVALID_INPUT,
                original=orig_artifacts,
                diagnostics=orig_fe.diagnostics,
                skipped_stages=("transformer",) + _skipped_after(orig_fe.failed_stage),
                max_loop_iterations=bound,
            )

        def _bound_compare(c1: ControlFlowGraph, c2: ControlFlowGraph):
            return compare(
                c1,
                c2,
                timeout_ms=timeout_ms,
                max_queries=max_queries,
                max_loop_iterations=bound,
                replay_max_steps=replay_max_steps,
            )

        try:
            raw_proposals = propose(orig_fe.semantic, _bound_compare)
        except UnsupportedComparisonError as exc:
            return PipelineReport(
                mode=PipelineMode.REFACTOR,
                status=ReportStatus.UNSUPPORTED,
                original=orig_artifacts,
                function_name=orig_artifacts.function_name,
                diagnostics=(
                    StageDiagnostic(stage="solver", version="pipeline", message=str(exc)),
                ),
                skipped_stages=("solver", "testgen"),
                max_loop_iterations=bound,
            )

        summaries = tuple(
            ProposalSummary(
                index=idx,
                rule=prop.rule,
                function_name=prop.function_name,
                line=prop.line,
                column=prop.column,
                source=prop.source,
                status=prop.status,
                recommended=prop.recommended,
                comparison=prop.comparison,
            )
            for idx, prop in enumerate(raw_proposals)
        )

        if not raw_proposals:
            return PipelineReport(
                mode=PipelineMode.REFACTOR,
                status=ReportStatus.COMPLETED,
                original=orig_artifacts,
                function_name=orig_artifacts.function_name,
                proposals=(),
                skipped_stages=("solver", "testgen"),
                max_loop_iterations=bound,
            )

        if proposal_index < 0 or proposal_index >= len(raw_proposals):
            return PipelineReport(
                mode=PipelineMode.REFACTOR,
                status=ReportStatus.INVALID_INPUT,
                original=orig_artifacts,
                proposals=summaries,
                diagnostics=(
                    StageDiagnostic(
                        stage="selection",
                        version="proposal",
                        message=(
                            f"proposal_index {proposal_index} out of range "
                            f"(0..{len(raw_proposals) - 1})"
                        ),
                    ),
                ),
                skipped_stages=("solver", "testgen"),
                max_loop_iterations=bound,
            )

        chosen = raw_proposals[proposal_index]
        mod_fe = _run_frontend(chosen.source, "proposal")

        orig_artifacts = replace(
            orig_artifacts,
            function_name=chosen.original_cfg.function_name,
            cfg=chosen.original_cfg,
            cfg_dot=cfg_to_dot(chosen.original_cfg),
        )
        if mod_fe.semantic is None:
            return PipelineReport(
                mode=PipelineMode.REFACTOR,
                status=ReportStatus.INVALID_INPUT,
                original=orig_artifacts,
                modified=mod_fe.artifacts,
                function_name=chosen.function_name,
                diagnostics=mod_fe.diagnostics,
                proposals=summaries,
                selected_proposal_index=proposal_index,
                skipped_stages=_skipped_after(mod_fe.failed_stage),
                max_loop_iterations=bound,
            )
        mod_artifacts = replace(
            mod_fe.artifacts,
            function_name=chosen.transformed_cfg.function_name,
            cfg=chosen.transformed_cfg,
            cfg_dot=cfg_to_dot(chosen.transformed_cfg),
        )

        analysis = compare_report(
            chosen.original_cfg,
            chosen.transformed_cfg,
            timeout_ms=timeout_ms,
            max_queries=max_queries,
            max_loop_iterations=bound,
            replay_max_steps=replay_max_steps,
        )
        orig_artifacts = replace(orig_artifacts, paths=analysis.original_paths)
        mod_artifacts = replace(mod_artifacts, paths=analysis.modified_paths)

        result = analysis.result or chosen.comparison
        testgen_result = None
        skipped: tuple[str, ...] = ("testgen",)

        if result is not None and result.verdict is Verdict.NON_EQUIVALENT and result.counterexample is not None:
            witness = result.counterexample
            _, orig_trace = trace_cfg(chosen.original_cfg, witness.inputs, max_steps=replay_max_steps)
            _, mod_trace = trace_cfg(chosen.transformed_cfg, witness.inputs, max_steps=replay_max_steps)
            orig_artifacts = replace(
                orig_artifacts,
                counterexample_trace=orig_trace,
                highlighted_cfg_dot=render_highlighted_cfg_dot(chosen.original_cfg, orig_trace),
            )
            mod_artifacts = replace(
                mod_artifacts,
                counterexample_trace=mod_trace,
                highlighted_cfg_dot=render_highlighted_cfg_dot(chosen.transformed_cfg, mod_trace),
            )
            if generate_test:
                sig = signature_from_cfg(chosen.original_cfg, chosen.transformed_cfg)
                testgen_result = generate_regression_test(
                    witness,
                    sig,
                    orig_fe.semantic,
                    mod_fe.semantic,
                )
                skipped = ()

        return PipelineReport(
            mode=PipelineMode.REFACTOR,
            status=ReportStatus.COMPLETED,
            original=orig_artifacts,
            modified=mod_artifacts,
            function_name=chosen.function_name,
            result=result,
            testgen=testgen_result,
            proposals=summaries,
            selected_proposal_index=proposal_index,
            skipped_stages=skipped,
            max_loop_iterations=bound,
        )
    except Exception as exc:
        return PipelineReport(
            mode=PipelineMode.REFACTOR,
            status=ReportStatus.ANALYSIS_ERROR,
            original=VersionArtifacts(label="original", source=source),
            diagnostics=(
                StageDiagnostic(
                    stage="internal",
                    version="pipeline",
                    message=f"Unexpected refactoring pipeline error: {exc}",
                ),
            ),
            skipped_stages=("transformer", "solver", "testgen"),
        )
