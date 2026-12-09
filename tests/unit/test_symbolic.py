"""Phase 1 exploration through the public CFG and symbolic contracts."""

from dataclasses import replace
from pathlib import Path

import pytest

from src.contracts.ast_nodes import (
    AssignStmtNode, BinaryExprNode, BinaryOp, ConditionalExprNode, LiteralNode,
    ReturnStmtNode, UnaryExprNode, UnaryOp, ValueType, VarRefNode,
)
from src.contracts.cfg_models import BasicBlock, CFGEdge, ControlFlowGraph, EdgeType
from src.contracts.symbolic_models import (
    AnalysisReport, ControlOp, ExceptionOutcome, InputRef, ReportStatus, ReturnOutcome,
    SymbolicLiteral, SymbolicOperation,
)
from src.symbolic import explore_cfg


MOCKS = Path(__file__).resolve().parents[1] / "mocks"
INT, BOOL = ValueType.INT, ValueType.BOOLEAN
N, BUMP = InputRef(INT, 0), InputRef(BOOL, 1)
ERROR = ExceptionOutcome("java.lang.ArithmeticException")


def mock(name):
    return ControlFlowGraph.from_json((MOCKS / f"{name}.json").read_text(encoding="utf-8"))


def lit(value):
    return SymbolicLiteral(BOOL if type(value) is bool else INT, value)


def neg(term):
    return SymbolicOperation(BOOL, ControlOp.NOT, (term,))


def comparison(op, left, right):
    return SymbolicOperation(BOOL, op, (left, right))


def paths(cfg, **options):
    report = explore_cfg(cfg, **options)
    assert report.status is ReportStatus.COMPLETED
    assert AnalysisReport.from_dict(report.to_dict()) == report
    assert AnalysisReport.from_json(report.to_json()) == report
    return report.original_paths


@pytest.mark.parametrize("version,op,order", [
    (1, BinaryOp.GREATER, (0, 1)), (2, BinaryOp.GREATER_EQUAL, (1, 0)),
])
def test_max(version, op, order):
    left, right = (InputRef(INT, i) for i in order)
    guard = comparison(op, left, right)
    result = paths(mock(f"pair1_equiv_v{version}"))
    assert {(p.block_ids, p.state.path_condition, p.outcome) for p in result} == {
        (("entry", "then"), (guard,), ReturnOutcome(left)),
        (("entry", "else"), (neg(guard),), ReturnOutcome(right)),
    }
    assert len(result) == 2


@pytest.mark.parametrize("version,op", [(1, BinaryOp.GREATER_EQUAL), (2, BinaryOp.GREATER)])
def test_adult(version, op):
    guard = comparison(op, N, lit(18))
    result = paths(mock(f"pair2_bug_v{version}"))
    assert len(result) == 2
    assert {p.state.path_condition for p in result} == {(guard,), (neg(guard),)}
    assert all(p.block_ids == ("entry",) and p.outcome == ReturnOutcome(guard) for p in result)


@pytest.mark.parametrize("version", [1, 2])
def test_adjust(version):
    result = paths(mock(f"pair3_nested_v{version}"))
    positive = comparison(BinaryOp.GREATER, N, lit(0))
    assert len(result) == 3
    by_condition = {p.state.path_condition: p for p in result}
    zero = by_condition[(neg(positive),)]
    assert zero.block_ids == (("entry", "zero", "exit") if version == 1 else ("entry", "exit"))
    assert zero.state.bindings[-1].value == lit(0)
    assert len(zero.state.bindings) == (2 if version == 1 else 1)
    for condition, block, op in [(BUMP, "plus", BinaryOp.ADD), (neg(BUMP), "minus", BinaryOp.SUBTRACT)]:
        p = by_condition[(positive, condition)]
        assert p.block_ids == ("entry", "nested", block, "exit")
        bindings = p.state.bindings
        assert len(bindings) == version + 1
        assert bindings[-2].value == N
        operand = N if version == 1 else bindings[-2].reference
        assert bindings[-1].value == SymbolicOperation(INT, op, (operand, lit(1)))
    for p in result:
        refs = [b.reference for b in p.state.bindings]
        assert [ref.version for ref in refs] == list(range(len(refs)))
        assert all(ref.symbol_id == "s_x" for ref in refs)
        assert p.outcome == ReturnOutcome(refs[-1])
    assert len({p.outcome.value for p in result}) == 3


def constant(value):
    return LiteralNode(1, 0, value)


def binary(op, left, right):
    return BinaryExprNode(1, 0, BinaryOp(op), left, right)


AGE = VarRefNode(1, 0, "age", "s_age")
ZERO_DIV = binary("/", constant(1), constant(0))
BAD_BOOL = binary("==", ZERO_DIV, constant(0))


def returning(expr, kind=INT, before=()):
    cfg = mock("pair2_bug_v1")
    block = BasicBlock("entry", (*before, ReturnStmtNode(1, 0, expr)))
    return replace(cfg, return_type=kind, blocks=(block,))


def test_renamed_parameters_and_distinct_comparison_namespaces():
    cfg = mock("pair1_equiv_v1")
    renamed = ControlFlowGraph.from_json(cfg.to_json().replace('"a"', '"first"')
                                        .replace('"s_a"', '"other_id"').replace('"b"', '"second"'))
    assert paths(renamed) == paths(cfg)
    cfg = mock("pair3_nested_v1")
    a, b = (paths(cfg, namespace=ns) for ns in ("original", "modified"))
    assert a[0].state.bindings[0].value == b[0].state.bindings[0].value == N
    assert a[0].state.bindings[0].reference != b[0].state.bindings[0].reference


@pytest.mark.parametrize("op", ["/", "%"])
def test_divisor_zero_stops_before_write_and_return(op):
    stmt = AssignStmtNode(1, 0, AGE, binary(op, AGE, constant(0)))
    p, = paths(returning(constant(2), before=(stmt,)))
    assert (p.outcome, p.state.bindings) == (ERROR, ())


@pytest.mark.parametrize("op", ["/", "%"])
def test_symbolic_divisor_and_left_to_right(op):
    expr = binary("+", binary(op, constant(2), AGE), ZERO_DIV)
    first, second = paths(returning(expr))
    guard = comparison(BinaryOp.EQUAL, N, lit(0))
    assert (first.state.path_condition, second.state.path_condition) == ((guard,), (neg(guard),))
    assert first.outcome == second.outcome == ERROR
    p, = paths(returning(binary("+", ZERO_DIV, expr)))
    assert p.outcome == ERROR and not p.state.path_condition
    normal, = [p for p in paths(returning(binary(op, constant(2), AGE))) if p.outcome != ERROR]
    assert normal.outcome.value == SymbolicOperation(INT, BinaryOp(op), (lit(2), N))


@pytest.mark.parametrize("op,a,b,expected", [
    ("/", -7, 3, -2), ("/", 7, -3, -2), ("/", -7, -3, 2),
    ("%", -7, 3, -1), ("%", 7, -3, 1), ("%", -7, -3, -1),
    ("/", -(10**50), -3, 10**50 // 3), ("*", 2**30, 8, 2**33),
])
def test_mathematical_integers(op, a, b, expected):
    p, = paths(returning(binary(op, constant(a), constant(b))))
    assert p.outcome == ReturnOutcome(lit(expected))


@pytest.mark.parametrize("op,left", [("&&", False), ("||", True)])
def test_short_circuit(op, left):
    p, = paths(returning(binary(op, constant(left), BAD_BOOL), BOOL))
    assert (p.state.path_condition, p.outcome) == ((), ReturnOutcome(lit(left)))
    p, = paths(returning(binary(op, constant(not left), BAD_BOOL), BOOL))
    assert p.outcome == ERROR


@pytest.mark.parametrize("op,skipped", [("&&", False), ("||", True)])
def test_symbolic_short_circuit(op, skipped):
    guard = binary("<", AGE, constant(1))
    term = comparison(BinaryOp.LESS, N, lit(1))
    result = paths(returning(binary(op, guard, BAD_BOOL), BOOL))
    assert {(p.state.path_condition, p.outcome) for p in result} == {
        ((term if skipped else neg(term),), ReturnOutcome(lit(skipped))),
        ((neg(term) if skipped else term,), ERROR),
    }


def test_ternary_and_unary_operators():
    guard = UnaryExprNode(1, 0, UnaryOp.NOT, binary("==", AGE, constant(0)))
    negative = UnaryExprNode(1, 0, UnaryOp.NEGATE, AGE)
    normal, exceptional = paths(returning(ConditionalExprNode(1, 0, guard, negative, ZERO_DIV)))
    zero = comparison(BinaryOp.EQUAL, N, lit(0))
    assert normal.state.path_condition == (neg(zero),)
    assert normal.outcome == ReturnOutcome(SymbolicOperation(INT, ControlOp.NEGATE, (N,)))
    assert exceptional.state.path_condition == (zero,) and exceptional.outcome == ERROR


def test_checker_can_prune_or_retain_unknown_with_ssa_context():
    seen = []

    def checker(state):
        seen.append(state)
        return False if state.path_condition[-1] == BUMP else None

    result = paths(mock("pair3_nested_v1"), feasibility_checker=checker)
    assert len(result) == 2 and all(BUMP not in p.state.path_condition for p in result)
    assert len(seen) == 4 and all(s.bindings[0].value == N for s in seen)


def test_exception_in_shared_edge_guard_is_reported_once():
    cfg = mock("pair1_equiv_v1")
    cfg = replace(cfg, edges=tuple(replace(e, condition=BAD_BOOL) for e in reversed(cfg.edges)))
    p, = paths(cfg)
    assert (p.block_ids, p.outcome) == (("entry",), ERROR)


@pytest.mark.parametrize("reachable", [True, False])
def test_entire_graph_checked_for_cycles_before_exploration(reachable):
    cfg = mock("pair2_bug_v1")
    cfg = replace(cfg, blocks=(*cfg.blocks, BasicBlock("loop", ())),
                  edges=(CFGEdge("loop", "loop", EdgeType.UNCONDITIONAL),),
                  entry_block_id="loop" if reachable else "entry")
    report = explore_cfg(cfg, lambda _: pytest.fail("cycle check must run first"))
    assert report.status is ReportStatus.UNSUPPORTED
    assert "loop -> loop" in report.diagnostics[0]
    assert not report.original_paths and report.result is None
    assert AnalysisReport.from_json(report.to_json()) == report
