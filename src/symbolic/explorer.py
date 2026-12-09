"""Phase 1 exploration of acyclic, semantically checked CFGs."""

from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import replace
from graphlib import CycleError, TopologicalSorter
from itertools import count

from src.contracts.ast_nodes import ReturnStmtNode, ValueType, VarDeclNode
from src.contracts.cfg_models import ControlFlowGraph, EdgeType
from src.contracts.symbolic_models import (
    AnalysisReport, ExceptionOutcome, ExecutionPath, InputRef, ReportStatus,
    ReturnOutcome, SSABinding, SSARef, SymbolicState,
)

from .evaluator import Evaluator


def explore_cfg(
    cfg: ControlFlowGraph,
    feasibility_checker: Callable[[SymbolicState], bool | None] | None = None,
    *,
    namespace: str = "cfg",
) -> AnalysisReport:
    """Return paths in original_paths, or UNSUPPORTED with a cycle diagnostic.

    A checker receives the SSA definitions and accumulated constraints. Only
    False prunes a candidate. Supply distinct namespaces when comparing CFGs.
    Symbolic boolean returns are partitioned by truth value, retaining the
    original return term (including its SSA identity).
    """
    blocks = {block.block_id: block for block in cfg.blocks}
    outgoing = defaultdict(dict)
    graph = TopologicalSorter()
    for edge in cfg.edges:
        outgoing[edge.source_block_id][edge.edge_type] = edge
        graph.add(edge.target_block_id, edge.source_block_id)
    try:
        graph.prepare()
    except CycleError as exc:
        cycle = " -> ".join(exc.args[1])
        return AnalysisReport(cfg.function_name, ReportStatus.UNSUPPORTED,
                              diagnostics=(f"Cycle unsupported in Phase 1: {cycle}",))

    inputs = {p.symbol_id: InputRef(p.value_type, i) for i, p in enumerate(cfg.parameters)}
    evaluator = Evaluator(inputs, feasibility_checker)
    definitions = count()
    paths = []
    entry = cfg.entry_block_id
    pending = deque([((entry,), SymbolicState(entry))])
    while pending:
        trace, initial = pending.popleft()
        states = [initial]
        for stmt in blocks[initial.block_id].instructions:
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
                        ref = SSARef(value.value_type, f"{namespace}/{next(definitions)}",
                                     symbol, version)
                        binding = SSABinding(ref, value)
                        continuing.append(replace(branch, bindings=branch.bindings + (binding,)))
            states = continuing

        edges = outgoing[initial.block_id]
        for state in states:
            if EdgeType.UNCONDITIONAL in edges:
                target = edges[EdgeType.UNCONDITIONAL].target_block_id
                pending.append((trace + (target,), replace(state, block_id=target)))
                continue
            for branch, guard in evaluator.evaluate(edges[EdgeType.TRUE].condition, state):
                if isinstance(guard, ExceptionOutcome):
                    paths.append(ExecutionPath(trace, branch, guard))
                    continue
                for truth, chosen in evaluator.choices(branch, guard):
                    target = edges[EdgeType.TRUE if truth else EdgeType.FALSE].target_block_id
                    pending.append((trace + (target,), replace(chosen, block_id=target)))

    return AnalysisReport(cfg.function_name, ReportStatus.COMPLETED, original_paths=tuple(paths))
