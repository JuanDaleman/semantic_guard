"""Symbolic exploration of acyclic (v1) and bounded-loop (v2) CFGs."""

from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import replace
from graphlib import CycleError, TopologicalSorter
from itertools import count

from src.contracts.ast_nodes import ReturnStmtNode, ValueType, VarDeclNode
from src.contracts.cfg_models import (
    ControlFlowGraph,
    ControlFlowGraphV2,
    EdgeType,
    LoopBound,
    LoopRegion,
)
from src.contracts.symbolic_models import (
    AnalysisReport,
    ExceptionOutcome,
    ExecutionPath,
    InputRef,
    ReportStatus,
    ReturnOutcome,
    SSABinding,
    SSARef,
    SymbolicState,
    TruncatedOutcome,
)

from .evaluator import Evaluator


def explore_cfg(
    cfg: ControlFlowGraph,
    feasibility_checker: Callable[[SymbolicState], bool | None] | None = None,
    *,
    namespace: str = "cfg",
    max_loop_iterations: int | None = None,
) -> AnalysisReport:
    """Explore ``cfg`` and return paths in ``original_paths``.

    A checker receives the SSA definitions and accumulated constraints. Only
    ``False`` prunes a candidate. Supply distinct namespaces when comparing CFGs.
    Symbolic boolean returns are partitioned by truth value, retaining the
    original return term (including its SSA identity).

    ``max_loop_iterations`` defaults to ``None`` (acyclic Phase 1 mode). Any
    non-negative integer ``k`` bounds body entries per path and per dynamic
    activation of each structured loop in a ``ControlFlowGraphV2``. Exploring a
    graph with loops when ``max_loop_iterations is None`` returns
    ``ReportStatus.UNSUPPORTED``.
    """
    bound = LoopBound(max_loop_iterations).max_loop_iterations

    blocks = {block.block_id: block for block in cfg.blocks}
    outgoing: dict[str, dict[EdgeType, object]] = defaultdict(dict)
    for edge in cfg.edges:
        outgoing[edge.source_block_id][edge.edge_type] = edge

    headers: dict[str, LoopRegion] = {}
    members: dict[str, frozenset[str]] = {}
    unreachable: frozenset[str] = frozenset()

    if isinstance(cfg, ControlFlowGraphV2) and cfg.loops:
        if bound is None:
            return AnalysisReport(
                cfg.function_name,
                ReportStatus.UNSUPPORTED,
                diagnostics=(
                    f"Structured loops require an explicit max_loop_iterations bound "
                    f"({len(cfg.loops)} loop(s) in {cfg.function_name})",
                ),
            )
        headers = {loop.header_id: loop for loop in cfg.loops}
        members = {loop.loop_id: frozenset(loop.member_block_ids) for loop in cfg.loops}
        unreachable = frozenset(cfg.unreachable_block_ids)
    else:
        if isinstance(cfg, ControlFlowGraphV2):
            unreachable = frozenset(cfg.unreachable_block_ids)
        graph = TopologicalSorter()
        for edge in cfg.edges:
            graph.add(edge.target_block_id, edge.source_block_id)
        try:
            graph.prepare()
        except CycleError as exc:
            cycle = " -> ".join(exc.args[1])
            return AnalysisReport(
                cfg.function_name,
                ReportStatus.UNSUPPORTED,
                diagnostics=(f"Cycle unsupported in Phase 1: {cycle}",),
            )

    inputs = {p.symbol_id: InputRef(p.value_type, i) for i, p in enumerate(cfg.parameters)}
    evaluator = Evaluator(inputs, feasibility_checker)
    definitions = count()
    paths: list[ExecutionPath] = []
    entry = cfg.entry_block_id

    initial_counters: dict[str, int] = {}
    if entry in headers:
        initial_counters[headers[entry].loop_id] = 0

    pending: deque[tuple[tuple[str, ...], SymbolicState, dict[str, int]]] = deque(
        [((entry,), SymbolicState(entry), initial_counters)]
    )

    def _enter_target(
        source_block: str,
        target_block: str,
        base_counters: dict[str, int],
    ) -> dict[str, int]:
        updated = dict(base_counters)
        target_loop = headers.get(target_block)
        if target_loop is not None and source_block not in members[target_loop.loop_id]:
            updated[target_loop.loop_id] = 0
        return updated

    while pending:
        trace, initial, counters = pending.popleft()
        block_id = initial.block_id

        if block_id in unreachable:
            paths.append(
                ExecutionPath(
                    trace,
                    initial,
                    TruncatedOutcome(f"UNREACHABLE_TERMINAL:{block_id}"),
                )
            )
            continue

        states = [initial]
        for stmt in blocks[block_id].instructions:
            declaring = isinstance(stmt, VarDeclNode)
            expr = stmt.initializer if declaring else stmt.value
            if expr is None:
                continue
            continuing = []
            for state in states:
                for branch, value in evaluator.evaluate(expr, state):
                    if isinstance(value, ExceptionOutcome):
                        paths.append(ExecutionPath(trace, branch, value))
                    elif isinstance(stmt, ReturnStmtNode):
                        if value.value_type is ValueType.BOOLEAN:
                            returns = (s for _, s in evaluator.choices(branch, value))
                        else:
                            returns = (branch,)
                        for final in returns:
                            paths.append(ExecutionPath(trace, final, ReturnOutcome(value)))
                    else:
                        symbol = stmt.symbol_id if declaring else stmt.target.symbol_id
                        version = sum(b.reference.symbol_id == symbol for b in branch.bindings)
                        ref = SSARef(
                            value.value_type,
                            f"{namespace}/{next(definitions)}",
                            symbol,
                            version,
                        )
                        binding = SSABinding(ref, value)
                        continuing.append(replace(branch, bindings=branch.bindings + (binding,)))
            states = continuing

        edges = outgoing[block_id]
        header_loop = headers.get(block_id)

        for state in states:
            if EdgeType.UNCONDITIONAL in edges:
                target = edges[EdgeType.UNCONDITIONAL].target_block_id
                next_counters = _enter_target(block_id, target, counters)
                pending.append((trace + (target,), replace(state, block_id=target), next_counters))
                continue

            if EdgeType.TRUE not in edges or EdgeType.FALSE not in edges:
                continue

            for branch, guard in evaluator.evaluate(edges[EdgeType.TRUE].condition, state):
                if isinstance(guard, ExceptionOutcome):
                    paths.append(ExecutionPath(trace, branch, guard))
                    continue

                for truth, chosen in evaluator.choices(branch, guard):
                    if header_loop is not None:
                        current_count = counters.get(header_loop.loop_id, 0)
                        if truth:
                            assert bound is not None
                            if current_count < bound:
                                next_counters = dict(counters)
                                next_counters[header_loop.loop_id] = current_count + 1
                                target = edges[EdgeType.TRUE].target_block_id
                                target_loop = headers.get(target)
                                if target_loop is not None and target_loop.loop_id != header_loop.loop_id:
                                    next_counters[target_loop.loop_id] = 0
                                pending.append(
                                    (trace + (target,), replace(chosen, block_id=target), next_counters)
                                )
                            else:
                                paths.append(
                                    ExecutionPath(
                                        trace,
                                        chosen,
                                        TruncatedOutcome(
                                            f"LOOP_LIMIT:{header_loop.loop_id}:{bound}"
                                        ),
                                    )
                                )
                        else:
                            next_counters = dict(counters)
                            next_counters.pop(header_loop.loop_id, None)
                            target = edges[EdgeType.FALSE].target_block_id
                            next_counters = _enter_target(block_id, target, next_counters)
                            pending.append(
                                (trace + (target,), replace(chosen, block_id=target), next_counters)
                            )
                    else:
                        target = edges[EdgeType.TRUE if truth else EdgeType.FALSE].target_block_id
                        next_counters = _enter_target(block_id, target, counters)
                        pending.append(
                            (trace + (target,), replace(chosen, block_id=target), next_counters)
                        )

    return AnalysisReport(cfg.function_name, ReportStatus.COMPLETED, original_paths=tuple(paths))
