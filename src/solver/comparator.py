"""Semantic equivalence comparator powered by Z3 and concrete confirmation."""

from __future__ import annotations

from collections.abc import Callable

import z3

from src.contracts.ast_nodes import ValueType
from src.contracts.cfg_models import ControlFlowGraph, LoopBound
from src.contracts.symbolic_models import (
    AnalysisReport,
    ConcreteException,
    ConcreteOutcome,
    ConcreteReturn,
    Counterexample,
    EquivalenceResult,
    ExceptionOutcome,
    ExecutionPath,
    InputRef,
    ReportStatus,
    ReturnOutcome,
    SymbolicLiteral,
    SymbolicOutcome,
    SymbolicState,
    TruncatedOutcome,
    Verdict,
)
from src.symbolic import explore_cfg

from .concrete import execute_cfg
from .translator import Z3Translator

JAVA_INT_MIN = -2_147_483_648
JAVA_INT_MAX = 2_147_483_647
SMALL_INT_MIN = -100
SMALL_INT_MAX = 100

QueryRunner = Callable[[z3.Solver], z3.CheckSatResult]


class ComparisonError(ValueError):
    """Raised by ``compare`` when a comparison cannot produce a verdict."""

    def __init__(self, message: str, *, report: AnalysisReport) -> None:
        super().__init__(message)
        self.report = report


class InvalidComparisonError(ComparisonError):
    """Raised when inputs are structurally or signature-incompatible."""


class UnsupportedComparisonError(ComparisonError):
    """Raised when a CFG uses constructs outside Phase 1 (e.g., cycles)."""


def _check_signatures(
    original_cfg: ControlFlowGraph,
    modified_cfg: ControlFlowGraph,
) -> tuple[str, ...]:
    diagnostics: list[str] = []
    if len(original_cfg.parameters) != len(modified_cfg.parameters):
        diagnostics.append(
            f"Incompatible parameter count: original has {len(original_cfg.parameters)}, "
            f"modified has {len(modified_cfg.parameters)}"
        )
    else:
        for idx, (orig_param, mod_param) in enumerate(
            zip(original_cfg.parameters, modified_cfg.parameters)
        ):
            if orig_param.value_type is not mod_param.value_type:
                diagnostics.append(
                    f"Incompatible parameter type at position {idx}: "
                    f"original has {orig_param.value_type.value}, "
                    f"modified has {mod_param.value_type.value}"
                )
    if original_cfg.return_type is not modified_cfg.return_type:
        diagnostics.append(
            f"Incompatible return type: original returns {original_cfg.return_type.value}, "
            f"modified returns {modified_cfg.return_type.value}"
        )
    return tuple(diagnostics)


def _make_feasibility_checker(
    timeout_ms: int,
    query_runner: QueryRunner | None = None,
) -> Callable[[SymbolicState], bool | None]:
    """Build a Z3 feasibility checker that prunes only proven UNSAT states."""
    check_fn = query_runner if query_runner is not None else (lambda solver: solver.check())

    def is_feasible(state: SymbolicState) -> bool | None:
        translator = Z3Translator()
        solver = z3.Solver(ctx=translator.ctx)
        solver.set("timeout", timeout_ms)
        translator.assert_state(solver, state)
        result = check_fn(solver)
        if result == z3.unsat:
            return False
        if result == z3.sat:
            return True
        return None

    return is_feasible


def _outcomes_trivially_equal(
    orig_outcome: SymbolicOutcome,
    mod_outcome: SymbolicOutcome,
) -> bool:
    """Fast syntactic filter skipping Z3 when two outcomes cannot possibly differ."""
    if isinstance(orig_outcome, ExceptionOutcome) and isinstance(mod_outcome, ExceptionOutcome):
        return orig_outcome.exception_type == mod_outcome.exception_type
    if isinstance(orig_outcome, ReturnOutcome) and isinstance(mod_outcome, ReturnOutcome):
        v1, v2 = orig_outcome.value, mod_outcome.value
        if isinstance(v1, SymbolicLiteral) and isinstance(v2, SymbolicLiteral):
            return v1 == v2
        if isinstance(v1, InputRef) and isinstance(v2, InputRef):
            return v1 == v2
    return False


def _extract_inputs(
    translator: Z3Translator,
    model: z3.ModelRef,
    cfg: ControlFlowGraph,
) -> tuple[int | bool, ...]:
    values: list[int | bool] = []
    for idx, param in enumerate(cfg.parameters):
        var = translator.input_var(idx, param.value_type)
        evaluated = model.eval(var, model_completion=True)
        if param.value_type is ValueType.BOOLEAN:
            values.append(z3.is_true(evaluated))
        else:
            values.append(evaluated.as_long())
    return tuple(values)


def _predicted_outcome(
    translator: Z3Translator,
    model: z3.ModelRef,
    outcome: SymbolicOutcome,
) -> ConcreteOutcome:
    if isinstance(outcome, ExceptionOutcome):
        return ConcreteException(outcome.exception_type)
    if isinstance(outcome, ReturnOutcome):
        return ConcreteReturn(translator.eval_concrete(model, outcome.value))
    raise TypeError(f"Cannot predict concrete outcome for {type(outcome).__name__}")


def _refine_witness_model(
    solver: z3.Solver,
    translator: Z3Translator,
    cfg: ControlFlowGraph,
    base_model: z3.ModelRef,
    *,
    timeout_ms: int,
    check_fn: QueryRunner,
) -> z3.ModelRef:
    """Prefer small and Java-32-bit witnesses when SAT, preserving soundness."""
    int_vars = [
        translator.input_var(idx, param.value_type)
        for idx, param in enumerate(cfg.parameters)
        if param.value_type is ValueType.INT
    ]
    if not int_vars:
        return base_model

    refine_timeout = min(timeout_ms, 500)
    for lo, hi in ((SMALL_INT_MIN, SMALL_INT_MAX), (JAVA_INT_MIN, JAVA_INT_MAX)):
        solver.push()
        solver.set("timeout", refine_timeout)
        for var in int_vars:
            solver.add(var >= lo, var <= hi)
        if check_fn(solver) == z3.sat:
            refined = solver.model()
            solver.pop()
            return refined
        solver.pop()
    return base_model


def _check_pair(
    orig_path: ExecutionPath,
    mod_path: ExecutionPath,
    original_cfg: ControlFlowGraph,
    modified_cfg: ControlFlowGraph,
    *,
    timeout_ms: int,
    prefer_java_int: bool,
    replay_max_steps: int,
    check_fn: QueryRunner,
) -> tuple[str, Counterexample | str | None]:
    """Query Z3 for an input where ``orig_path`` and ``mod_path`` diverge."""
    translator = Z3Translator()
    solver = z3.Solver(ctx=translator.ctx)
    solver.set("timeout", timeout_ms)

    translator.assert_state(solver, orig_path.state)
    translator.assert_state(solver, mod_path.state)

    orig_out = orig_path.outcome
    mod_out = mod_path.outcome
    if isinstance(orig_out, ReturnOutcome) and isinstance(mod_out, ReturnOutcome):
        solver.add(translator.translate(orig_out.value) != translator.translate(mod_out.value))
    elif isinstance(orig_out, ExceptionOutcome) and isinstance(mod_out, ExceptionOutcome):
        if orig_out.exception_type == mod_out.exception_type:
            return "unsat", None
    # ReturnOutcome vs ExceptionOutcome always differs; path compatibility suffices.

    status = check_fn(solver)
    if status == z3.unsat:
        return "unsat", None
    if status != z3.sat:
        reason = solver.reason_unknown() or "unknown"
        return "unknown", f"Z3 returned unknown ({reason})"

    model = solver.model()
    if prefer_java_int:
        model = _refine_witness_model(
            solver,
            translator,
            original_cfg,
            model,
            timeout_ms=timeout_ms,
            check_fn=check_fn,
        )

    inputs = _extract_inputs(translator, model, original_cfg)
    orig_pred = _predicted_outcome(translator, model, orig_out)
    mod_pred = _predicted_outcome(translator, model, mod_out)

    try:
        orig_actual = execute_cfg(original_cfg, inputs, max_steps=replay_max_steps)
        mod_actual = execute_cfg(modified_cfg, inputs, max_steps=replay_max_steps)
    except Exception as exc:
        return "unknown", f"Concrete validation failed for candidate {inputs}: {exc}"

    if orig_actual != orig_pred or mod_actual != mod_pred:
        return (
            "unknown",
            f"Candidate {inputs} did not match predicted outcomes "
            f"(predicted {orig_pred} vs {mod_pred}; observed {orig_actual} vs {mod_actual})",
        )
    if orig_actual == mod_actual:
        return "unknown", f"Candidate {inputs} produced identical concrete outcomes ({orig_actual})"

    return "sat", Counterexample(inputs, orig_actual, mod_actual)


def compare_report(
    original_cfg: ControlFlowGraph,
    modified_cfg: ControlFlowGraph,
    *,
    timeout_ms: int = 5000,
    max_queries: int | None = None,
    max_loop_iterations: int | None = None,
    replay_max_steps: int = 10_000,
    prune_infeasible: bool = True,
    prefer_java_int: bool = True,
    _query_runner: QueryRunner | None = None,
) -> AnalysisReport:
    """Compare two CFGs and return a full ``AnalysisReport`` with diagnostics.

    Signature mismatches return ``ReportStatus.INVALID_INPUT`` and cyclic CFGs
    without an explicit ``max_loop_iterations`` bound return
    ``ReportStatus.UNSUPPORTED``, without synthesizing a verdict.
    """
    if not isinstance(original_cfg, ControlFlowGraph) or not isinstance(modified_cfg, ControlFlowGraph):
        return AnalysisReport(
            function_name=None,
            status=ReportStatus.INVALID_INPUT,
            diagnostics=("Both arguments to compare_report must be ControlFlowGraph instances",),
        )

    bound = LoopBound(max_loop_iterations).max_loop_iterations

    sig_errors = _check_signatures(original_cfg, modified_cfg)
    if sig_errors:
        return AnalysisReport(
            function_name=original_cfg.function_name,
            status=ReportStatus.INVALID_INPUT,
            diagnostics=sig_errors,
        )

    check_fn = _query_runner if _query_runner is not None else (lambda solver: solver.check())
    checker = _make_feasibility_checker(timeout_ms, check_fn) if prune_infeasible else None

    orig_report = explore_cfg(
        original_cfg,
        checker,
        namespace="original",
        max_loop_iterations=bound,
    )
    mod_report = explore_cfg(
        modified_cfg,
        checker,
        namespace="modified",
        max_loop_iterations=bound,
    )

    orig_paths = orig_report.original_paths
    mod_paths = mod_report.original_paths

    if orig_report.status is not ReportStatus.COMPLETED or mod_report.status is not ReportStatus.COMPLETED:
        status = (
            orig_report.status
            if orig_report.status is not ReportStatus.COMPLETED
            else mod_report.status
        )
        diagnostics = tuple(
            [f"original: {msg}" for msg in orig_report.diagnostics]
            + [f"modified: {msg}" for msg in mod_report.diagnostics]
        )
        return AnalysisReport(
            function_name=original_cfg.function_name,
            status=status,
            original_paths=orig_paths,
            modified_paths=mod_paths,
            diagnostics=diagnostics,
        )

    truncation_checker = _make_feasibility_checker(timeout_ms, check_fn)
    incomplete_reasons: list[str] = []
    for label, paths in (("original", orig_paths), ("modified", mod_paths)):
        for path in paths:
            if isinstance(path.outcome, TruncatedOutcome):
                # Discard truncated continuations only if proven UNSAT; keep SAT or UNKNOWN.
                if truncation_checker(path.state) is False:
                    continue
                incomplete_reasons.append(f"{label} path truncated: {path.outcome.reason}")

    queries_run = 0
    budget_exhausted = False

    for orig_path in orig_paths:
        if isinstance(orig_path.outcome, TruncatedOutcome):
            continue
        for mod_path in mod_paths:
            if isinstance(mod_path.outcome, TruncatedOutcome):
                continue
            if _outcomes_trivially_equal(orig_path.outcome, mod_path.outcome):
                continue
            if max_queries is not None and queries_run >= max_queries:
                incomplete_reasons.append(f"Solver query budget exhausted ({max_queries})")
                budget_exhausted = True
                break

            queries_run += 1
            kind, payload = _check_pair(
                orig_path,
                mod_path,
                original_cfg,
                modified_cfg,
                timeout_ms=timeout_ms,
                prefer_java_int=prefer_java_int,
                replay_max_steps=replay_max_steps,
                check_fn=check_fn,
            )
            if kind == "sat":
                assert isinstance(payload, Counterexample)
                return AnalysisReport(
                    function_name=original_cfg.function_name,
                    status=ReportStatus.COMPLETED,
                    result=EquivalenceResult(
                        verdict=Verdict.NON_EQUIVALENT,
                        complete=False,
                        counterexample=payload,
                    ),
                    original_paths=orig_paths,
                    modified_paths=mod_paths,
                )
            if kind == "unknown":
                assert isinstance(payload, str)
                incomplete_reasons.append(payload)
        if budget_exhausted:
            break

    if incomplete_reasons:
        unique_reasons = tuple(dict.fromkeys(incomplete_reasons))
        result = EquivalenceResult(
            verdict=Verdict.UNKNOWN,
            complete=False,
            reasons=unique_reasons,
        )
    else:
        result = EquivalenceResult(
            verdict=Verdict.EQUIVALENT,
            complete=True,
        )

    return AnalysisReport(
        function_name=original_cfg.function_name,
        status=ReportStatus.COMPLETED,
        result=result,
        original_paths=orig_paths,
        modified_paths=mod_paths,
    )


def compare(
    original_cfg: ControlFlowGraph,
    modified_cfg: ControlFlowGraph,
    *,
    timeout_ms: int = 5000,
    max_queries: int | None = None,
    max_loop_iterations: int | None = None,
    replay_max_steps: int = 10_000,
    prune_infeasible: bool = True,
    prefer_java_int: bool = True,
    _query_runner: QueryRunner | None = None,
) -> EquivalenceResult:
    """Compare two CFGs and return an ``EquivalenceResult``.

    Compatible with ``src.transformer.propose(validated, compare)``.
    Raises ``InvalidComparisonError`` for signature/input errors and
    ``UnsupportedComparisonError`` for unsupported CFG constructs (e.g., cycles
    without ``max_loop_iterations``) instead of turning diagnostics into a
    verdict.
    """
    report = compare_report(
        original_cfg,
        modified_cfg,
        timeout_ms=timeout_ms,
        max_queries=max_queries,
        max_loop_iterations=max_loop_iterations,
        replay_max_steps=replay_max_steps,
        prune_infeasible=prune_infeasible,
        prefer_java_int=prefer_java_int,
        _query_runner=_query_runner,
    )
    if report.status is ReportStatus.INVALID_INPUT:
        raise InvalidComparisonError("; ".join(report.diagnostics), report=report)
    if report.status is ReportStatus.UNSUPPORTED:
        raise UnsupportedComparisonError("; ".join(report.diagnostics), report=report)
    if report.status is not ReportStatus.COMPLETED or report.result is None:
        raise ComparisonError(
            "; ".join(report.diagnostics) or f"Comparison did not complete ({report.status.value})",
            report=report,
        )
    return report.result
