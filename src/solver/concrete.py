"""Independent concrete evaluator for Phase 1 ControlFlowGraphs.

Re-executes concrete inputs directly on CFG AST instructions and edge guards
using the mathematical-integer model (with Java truncated-toward-zero division
and remainder, left-to-right evaluation, short-circuiting and
``java.lang.ArithmeticException``). Used to independently confirm Z3 witnesses
and to trace traversed blocks for diagnostics and UI highlighting.
"""

from __future__ import annotations

from collections import defaultdict

from src.contracts.ast_nodes import (
    AssignStmtNode,
    BinaryExprNode,
    BinaryOp,
    ConditionalExprNode,
    ExprNode,
    LiteralNode,
    ReturnStmtNode,
    UnaryExprNode,
    UnaryOp,
    ValueType,
    VarDeclNode,
    VarRefNode,
)
from src.contracts.cfg_models import ControlFlowGraph, ControlFlowGraphV2, EdgeType
from src.contracts.symbolic_models import (
    ConcreteException,
    ConcreteOutcome,
    ConcreteReturn,
)


class _JavaArithmeticError(Exception):
    """Internal signal for division or remainder by zero."""


def _java_div(left: int, right: int) -> int:
    if right == 0:
        raise _JavaArithmeticError("java.lang.ArithmeticException")
    magnitude = abs(left) // abs(right)
    return -magnitude if (left < 0) != (right < 0) else magnitude


def _java_rem(left: int, right: int) -> int:
    quotient = _java_div(left, right)
    return left - right * quotient


def _eval_expr(node: ExprNode, env: dict[str, int | bool]) -> int | bool:
    if isinstance(node, LiteralNode):
        return node.value

    if isinstance(node, VarRefNode):
        if node.symbol_id is None or node.symbol_id not in env:
            raise KeyError(f"Unbound symbol during concrete evaluation: {node.name!r} ({node.symbol_id!r})")
        return env[node.symbol_id]

    if isinstance(node, UnaryExprNode):
        operand = _eval_expr(node.operand, env)
        if node.operator is UnaryOp.NOT:
            return not bool(operand)
        if node.operator is UnaryOp.NEGATE:
            return -int(operand)
        raise ValueError(f"Unsupported unary operator: {node.operator!r}")

    if isinstance(node, ConditionalExprNode):
        cond = _eval_expr(node.condition, env)
        branch = node.when_true if cond else node.when_false
        return _eval_expr(branch, env)

    if isinstance(node, BinaryExprNode):
        op = node.operator
        left = _eval_expr(node.left, env)
        if op is BinaryOp.AND:
            return False if not left else bool(_eval_expr(node.right, env))
        if op is BinaryOp.OR:
            return True if left else bool(_eval_expr(node.right, env))

        right = _eval_expr(node.right, env)
        if op is BinaryOp.ADD:
            return int(left) + int(right)
        if op is BinaryOp.SUBTRACT:
            return int(left) - int(right)
        if op is BinaryOp.MULTIPLY:
            return int(left) * int(right)
        if op is BinaryOp.DIVIDE:
            return _java_div(int(left), int(right))
        if op is BinaryOp.REMAINDER:
            return _java_rem(int(left), int(right))
        if op is BinaryOp.EQUAL:
            return left == right
        if op is BinaryOp.NOT_EQUAL:
            return left != right
        if op is BinaryOp.LESS:
            return int(left) < int(right)
        if op is BinaryOp.LESS_EQUAL:
            return int(left) <= int(right)
        if op is BinaryOp.GREATER:
            return int(left) > int(right)
        if op is BinaryOp.GREATER_EQUAL:
            return int(left) >= int(right)
        raise ValueError(f"Unsupported binary operator: {op!r}")

    raise TypeError(f"Unsupported AST expression node: {type(node).__name__}")


def trace_cfg(
    cfg: ControlFlowGraph,
    inputs: tuple[int | bool, ...],
    *,
    max_steps: int = 10_000,
) -> tuple[ConcreteOutcome, tuple[str, ...]]:
    """Execute ``cfg`` concretely and return ``(outcome, visited_block_ids)``."""
    if len(inputs) != len(cfg.parameters):
        raise ValueError(f"Expected {len(cfg.parameters)} inputs, got {len(inputs)}")

    env: dict[str, int | bool] = {}
    for param, value in zip(cfg.parameters, inputs):
        expected_bool = param.value_type is ValueType.BOOLEAN
        if expected_bool != (type(value) is bool):
            raise TypeError(
                f"Input for parameter {param.name!r} must be {param.value_type.value}, got {type(value).__name__}"
            )
        assert param.symbol_id is not None
        env[param.symbol_id] = value

    blocks = {block.block_id: block for block in cfg.blocks}
    unreachable = frozenset(cfg.unreachable_block_ids) if isinstance(cfg, ControlFlowGraphV2) else frozenset()
    outgoing: dict[str, dict[EdgeType, object]] = defaultdict(dict)
    for edge in cfg.edges:
        outgoing[edge.source_block_id][edge.edge_type] = edge

    current_id = cfg.entry_block_id
    trace: list[str] = []

    for _ in range(max_steps):
        trace.append(current_id)
        if current_id in unreachable:
            raise RuntimeError(f"Concrete CFG execution reached unreachable terminal {current_id!r}")
        block = blocks[current_id]
        try:
            for stmt in block.instructions:
                if isinstance(stmt, VarDeclNode):
                    if stmt.initializer is not None:
                        assert stmt.symbol_id is not None
                        env[stmt.symbol_id] = _eval_expr(stmt.initializer, env)
                elif isinstance(stmt, AssignStmtNode):
                    assert stmt.target.symbol_id is not None
                    env[stmt.target.symbol_id] = _eval_expr(stmt.value, env)
                elif isinstance(stmt, ReturnStmtNode):
                    return ConcreteReturn(_eval_expr(stmt.value, env)), tuple(trace)
                else:
                    raise TypeError(f"Unsupported CFG instruction: {type(stmt).__name__}")

            edges = outgoing[current_id]
            if EdgeType.UNCONDITIONAL in edges:
                current_id = edges[EdgeType.UNCONDITIONAL].target_block_id
            elif EdgeType.TRUE in edges and EdgeType.FALSE in edges:
                guard_edge = edges[EdgeType.TRUE]
                assert guard_edge.condition is not None
                branch_taken = bool(_eval_expr(guard_edge.condition, env))
                current_id = edges[EdgeType.TRUE if branch_taken else EdgeType.FALSE].target_block_id
            else:
                raise ValueError(f"Block {current_id!r} has neither a return nor valid outgoing edges")
        except _JavaArithmeticError as exc:
            return ConcreteException(str(exc)), tuple(trace)

    raise RuntimeError(f"Concrete CFG execution exceeded {max_steps} steps without terminating")


def execute_cfg(
    cfg: ControlFlowGraph,
    inputs: tuple[int | bool, ...],
    *,
    max_steps: int = 10_000,
) -> ConcreteOutcome:
    """Execute ``cfg`` concretely under the Phase 1 model and return its outcome."""
    outcome, _ = trace_cfg(cfg, inputs, max_steps=max_steps)
    return outcome
