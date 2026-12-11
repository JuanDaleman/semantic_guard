"""Unit tests for the Z3 semantic equivalence comparator (B1b)."""

from pathlib import Path

import pytest
import z3

from src.cfg import build_cfgs
from src.contracts import ast_nodes as ast
from src.contracts.cfg_models import BasicBlock, CFGEdge, ControlFlowGraph, EdgeType
from src.contracts.symbol_table import Scope, Symbol, SymbolKind, SymbolTable
from src.contracts.symbolic_models import (
    AnalysisReport,
    ConcreteException,
    ConcreteReturn,
    ReportStatus,
    Verdict,
)
from src.parser import parse
from src.semantics import SemanticResult, analyze
from src.solver import (
    JAVA_INT_MAX,
    JAVA_INT_MIN,
    InvalidComparisonError,
    UnsupportedComparisonError,
    compare,
    compare_report,
    execute_cfg,
    trace_cfg,
)

MOCKS = Path(__file__).resolve().parents[1] / "mocks"


def load_mock(name: str) -> ControlFlowGraph:
    return ControlFlowGraph.from_json((MOCKS / name).read_text(encoding="utf-8"))


def cfg_from_source(source: str) -> ControlFlowGraph:
    parsed = parse(source)
    assert isinstance(parsed, ast.ProgramNode), parsed
    checked = analyze(parsed)
    assert isinstance(checked, SemanticResult), checked
    cfgs = build_cfgs(checked)
    assert len(cfgs) == 1
    return cfgs[0]


def cyclic_cfg() -> ControlFlowGraph:
    param = ast.ParamNode(1, 6, "x", ast.ValueType.INT, "s_x")
    cond = ast.BinaryExprNode(
        2, 8, ast.BinaryOp.GREATER, ast.VarRefNode(2, 8, "x", "s_x"), ast.LiteralNode(2, 12, 0)
    )
    return ControlFlowGraph(
        function_name="loop",
        return_type=ast.ValueType.INT,
        parameters=(param,),
        entry_block_id="entry",
        exit_block_ids=("exit",),
        blocks=(
            BasicBlock("entry", ()),
            BasicBlock("body", ()),
            BasicBlock("exit", (ast.ReturnStmtNode(4, 2, ast.LiteralNode(4, 9, 0)),)),
        ),
        edges=(
            CFGEdge("entry", "body", EdgeType.TRUE, cond),
            CFGEdge("entry", "exit", EdgeType.FALSE, cond),
            CFGEdge("body", "entry", EdgeType.UNCONDITIONAL, None),
        ),
        symbol_table=SymbolTable(
            scopes=(Scope("fn", None),),
            symbols=(Symbol("s_x", "x", ast.ValueType.INT, SymbolKind.PARAMETER, "fn", 1, 6),),
        ),
    )


def test_mock_pair1_max_equivalent():
    v1 = load_mock("pair1_equiv_v1.json")
    v2 = load_mock("pair1_equiv_v2.json")
    report = compare_report(v1, v2)
    assert report.status is ReportStatus.COMPLETED
    assert report.result is not None
    assert report.result.verdict is Verdict.EQUIVALENT
    assert report.result.complete is True
    assert report.result.counterexample is None
    # Tie case check
    assert execute_cfg(v1, (5, 5)) == ConcreteReturn(5)
    assert execute_cfg(v2, (5, 5)) == ConcreteReturn(5)
    # Full report serializes cleanly to JSON without Z3 objects
    roundtrip = AnalysisReport.from_json(report.to_json())
    assert roundtrip == report


def test_mock_pair2_is_adult_bug_age_18():
    v1 = load_mock("pair2_bug_v1.json")
    v2 = load_mock("pair2_bug_v2.json")
    result = compare(v1, v2)
    assert result.verdict is Verdict.NON_EQUIVALENT
    assert result.counterexample is not None
    assert result.counterexample.inputs == (18,)
    assert result.counterexample.original == ConcreteReturn(True)
    assert result.counterexample.modified == ConcreteReturn(False)


def test_mock_pair3_nested_adjust_equivalent():
    v1 = load_mock("pair3_nested_v1.json")
    v2 = load_mock("pair3_nested_v2.json")
    result = compare(v1, v2)
    assert result.verdict is Verdict.EQUIVALENT
    assert result.complete is True
    assert execute_cfg(v1, (4, True)) == ConcreteReturn(5)
    assert execute_cfg(v2, (4, True)) == ConcreteReturn(5)
    assert execute_cfg(v1, (4, False)) == ConcreteReturn(3)
    assert execute_cfg(v2, (4, False)) == ConcreteReturn(3)
    assert execute_cfg(v1, (0, True)) == ConcreteReturn(0)
    assert execute_cfg(v2, (0, True)) == ConcreteReturn(0)


def test_renamed_parameters_aligned_by_position():
    v1 = cfg_from_source(
        """
        int calc(int amount, boolean premium) {
            if (amount >= 100) {
                return premium ? 20 : 10;
            }
            return 0;
        }
        """
    )
    v2 = cfg_from_source(
        """
        int discount(int total, boolean vip) {
            if (total < 100) {
                return 0;
            }
            if (vip) {
                return 20;
            }
            return 10;
        }
        """
    )
    result = compare(v1, v2)
    assert result.verdict is Verdict.EQUIVALENT
    assert result.complete is True


def test_java_truncated_division_and_remainder_with_negatives():
    v1 = cfg_from_source(
        """
        int divRem(int a, int b) {
            if (b == 0) {
                return 0;
            }
            int q = a / b;
            int r = a % b;
            return q * b + r;
        }
        """
    )
    v2 = cfg_from_source(
        """
        int identity(int a, int b) {
            if (b == 0) {
                return 0;
            }
            return a;
        }
        """
    )
    # Check concrete truncated semantics explicitly
    div_cfg = cfg_from_source("int f(int a, int b) { return a / b; }")
    rem_cfg = cfg_from_source("int f(int a, int b) { return a % b; }")
    assert execute_cfg(div_cfg, (-7, 3)) == ConcreteReturn(-2)
    assert execute_cfg(div_cfg, (7, -3)) == ConcreteReturn(-2)
    assert execute_cfg(div_cfg, (-7, -3)) == ConcreteReturn(2)
    assert execute_cfg(rem_cfg, (-7, 3)) == ConcreteReturn(-1)
    assert execute_cfg(rem_cfg, (7, -3)) == ConcreteReturn(1)
    assert execute_cfg(rem_cfg, (-7, -3)) == ConcreteReturn(-1)
    assert execute_cfg(div_cfg, (-2147483648, -1)) == ConcreteReturn(2147483648)

    # Constant divisor equivalence with negative inputs
    c1 = cfg_from_source("int f(int x) { return (x / -3) * -3 + (x % -3); }")
    c2 = cfg_from_source("int f(int x) { return x; }")
    assert compare(c1, c2).verdict is Verdict.EQUIVALENT

    # Verify Z3 translator disagrees with Euclidean division on -7 / 3
    wrong = cfg_from_source("int f(int x) { if (x == -7) { return -3; } return x / 3; }")
    right = cfg_from_source("int f(int x) { return x / 3; }")
    res = compare(right, wrong)
    assert res.verdict is Verdict.NON_EQUIVALENT
    assert res.counterexample is not None
    assert res.counterexample.inputs == (-7,)
    assert res.counterexample.original == ConcreteReturn(-2)
    assert res.counterexample.modified == ConcreteReturn(-3)

    # Verify v1 vs v2 never yields a spurious counterexample
    v1_v2 = compare(v1, v2)
    assert v1_v2.verdict in (Verdict.EQUIVALENT, Verdict.UNKNOWN)


def test_exception_versus_normal_return_and_div_by_zero():
    v1 = cfg_from_source("int f(int x) { return 10 / x; }")
    v2 = cfg_from_source("int f(int x) { if (x == 0) { return 0; } return 10 / x; }")
    result = compare(v1, v2)
    assert result.verdict is Verdict.NON_EQUIVALENT
    assert result.counterexample is not None
    assert result.counterexample.inputs == (0,)
    assert result.counterexample.original == ConcreteException("java.lang.ArithmeticException")
    assert result.counterexample.modified == ConcreteReturn(0)


def test_integers_outside_32bit_range_supported_in_math_model():
    # x + 1 > 2147483647 is only true for x >= 2147483647; difference at x >= 2147483648
    v1 = cfg_from_source("boolean f(int x) { return x - 1 > 2147483647; }")
    v2 = cfg_from_source("boolean f(int x) { return false; }")
    result = compare(v1, v2)
    assert result.verdict is Verdict.NON_EQUIVALENT
    assert result.counterexample is not None
    witness_x = result.counterexample.inputs[0]
    assert isinstance(witness_x, int)
    assert witness_x > JAVA_INT_MAX
    assert result.counterexample.original == ConcreteReturn(True)
    assert result.counterexample.modified == ConcreteReturn(False)


def test_prefer_java_32bit_small_witness_when_available():
    v1 = cfg_from_source("boolean f(int x) { return x > 1000000; }")
    v2 = cfg_from_source("boolean f(int x) { return false; }")
    result = compare(v1, v2, prefer_java_int=True)
    assert result.verdict is Verdict.NON_EQUIVALENT
    assert result.counterexample is not None
    witness_x = result.counterexample.inputs[0]
    assert isinstance(witness_x, int)
    assert JAVA_INT_MIN <= witness_x <= JAVA_INT_MAX
    assert witness_x > 1_000_000


def test_unknown_reproducible_without_clock():
    v1 = load_mock("pair2_bug_v1.json")
    v2 = load_mock("pair2_bug_v2.json")

    by_budget = compare(v1, v2, max_queries=0)
    assert by_budget.verdict is Verdict.UNKNOWN
    assert by_budget.complete is False
    assert by_budget.reasons

    by_solver = compare(v1, v2, prune_infeasible=False, _query_runner=lambda _: z3.unknown)
    assert by_solver.verdict is Verdict.UNKNOWN
    assert by_solver.complete is False
    assert any("unknown" in reason.lower() for reason in by_solver.reasons)


def test_incompatible_signatures_and_cycles_report_diagnostics():
    int_fn = cfg_from_source("int f(int x) { return x; }")
    bool_fn = cfg_from_source("boolean f(int x) { return x > 0; }")
    two_arg = cfg_from_source("int f(int x, int y) { return x + y; }")
    wrong_param = cfg_from_source("int f(boolean x) { return x ? 1 : 0; }")

    for bad in (bool_fn, two_arg, wrong_param):
        rep = compare_report(int_fn, bad)
        assert rep.status is ReportStatus.INVALID_INPUT
        assert rep.result is None
        assert rep.diagnostics
        with pytest.raises(InvalidComparisonError) as exc_info:
            compare(int_fn, bad)
        assert exc_info.value.report.status is ReportStatus.INVALID_INPUT

    loop = cyclic_cfg()
    rep_cycle = compare_report(loop, int_fn)
    assert rep_cycle.status is ReportStatus.UNSUPPORTED
    assert rep_cycle.result is None
    assert rep_cycle.diagnostics
    with pytest.raises(UnsupportedComparisonError) as exc_info:
        compare(loop, int_fn)
    assert exc_info.value.report.status is ReportStatus.UNSUPPORTED


def test_feasibility_pruning_eliminates_dead_paths():
    dead_branch = cfg_from_source(
        """
        int f(int x) {
            if (x > 10) {
                if (x < 5) {
                    return 999;
                }
                return 1;
            }
            return 0;
        }
        """
    )
    clean = cfg_from_source("int f(int x) { if (x > 10) { return 1; } return 0; }")
    pruned = compare_report(dead_branch, clean, prune_infeasible=True)
    unpruned = compare_report(dead_branch, clean, prune_infeasible=False)
    assert pruned.result is not None and pruned.result.verdict is Verdict.EQUIVALENT
    assert unpruned.result is not None and unpruned.result.verdict is Verdict.EQUIVALENT
    assert len(pruned.original_paths) < len(unpruned.original_paths)

    outcome, trace = trace_cfg(dead_branch, (20,))
    assert outcome == ConcreteReturn(1)
    assert trace[0] == dead_branch.entry_block_id
