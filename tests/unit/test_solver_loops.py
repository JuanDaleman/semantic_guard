"""Unit tests for B2.2: bounded loop comparison and cyclic concrete replay."""

from pathlib import Path

import pytest

from src.cfg import build_cfgs
from src.contracts import ast_nodes as ast
from src.contracts.cfg_models import ControlFlowGraph
from src.contracts.symbolic_models import (
    ConcreteException,
    ConcreteReturn,
    ReportStatus,
    Verdict,
)
from src.parser import parse
from src.semantics import SemanticResult, analyze
from src.solver import (
    UnsupportedComparisonError,
    compare,
    compare_report,
    execute_cfg,
)
from src.transformer import propose

LOOPS = Path(__file__).resolve().parents[1] / "mocks" / "loops"


def load_loop_mock(name: str) -> ControlFlowGraph:
    return ControlFlowGraph.from_json((LOOPS / f"{name}.json").read_text(encoding="utf-8"))


def cfg_from_source(source: str) -> ControlFlowGraph:
    parsed = parse(source)
    assert isinstance(parsed, ast.ProgramNode), parsed
    checked = analyze(parsed)
    assert isinstance(checked, SemanticResult), checked
    cfgs = build_cfgs(checked)
    assert len(cfgs) == 1
    return cfgs[0]


def test_mock_count1_vs_count2_and_self_equivalence():
    c1 = load_loop_mock("count1")
    c2 = load_loop_mock("count2")

    res_k1 = compare(c1, c2, max_loop_iterations=1)
    assert res_k1.verdict is Verdict.UNKNOWN
    assert res_k1.complete is False
    assert any("LOOP_LIMIT" in r for r in res_k1.reasons)

    res_k2 = compare(c1, c2, max_loop_iterations=2)
    assert res_k2.verdict is Verdict.NON_EQUIVALENT
    assert res_k2.counterexample is not None
    assert res_k2.counterexample.inputs == ()
    assert res_k2.counterexample.original == ConcreteReturn(1)
    assert res_k2.counterexample.modified == ConcreteReturn(2)

    res_eq = compare(c2, c2, max_loop_iterations=2)
    assert res_eq.verdict is Verdict.EQUIVALENT
    assert res_eq.complete is True


def test_plan_acceptance_exact_bound_and_k0_cases():
    loop_fn = cfg_from_source("int f() { int i = 0; while (i < 2) { i = i + 1; } return i; }")
    const_fn = cfg_from_source("int f() { return 2; }")

    assert compare(loop_fn, const_fn, max_loop_iterations=1).verdict is Verdict.UNKNOWN
    assert compare(loop_fn, const_fn, max_loop_iterations=2).verdict is Verdict.EQUIVALENT

    # k=0 with initially false guard -> immediate return 0 == 0 (EQUIVALENT)
    zero_loop = cfg_from_source("int f() { while (false) { } return 0; }")
    zero_const = cfg_from_source("int f() { return 0; }")
    assert compare(zero_loop, zero_const, max_loop_iterations=0).verdict is Verdict.EQUIVALENT

    # k=0 with initially true guard -> truncated (UNKNOWN)
    true_loop = load_loop_mock("forever")
    assert compare(true_loop, zero_const, max_loop_iterations=0).verdict is Verdict.UNKNOWN

    # k=0 with guard dividing by zero -> observable ArithmeticException vs 0 (NON_EQUIVALENT)
    div_guard = load_loop_mock("guard_exception")
    res_exc = compare(div_guard, zero_const, max_loop_iterations=0)
    assert res_exc.verdict is Verdict.NON_EQUIVALENT
    assert res_exc.counterexample is not None
    assert res_exc.counterexample.inputs == ()
    assert res_exc.counterexample.original == ConcreteException("java.lang.ArithmeticException")
    assert res_exc.counterexample.modified == ConcreteReturn(0)


def test_plan_acceptance_reproducible_for_loop_difference_and_nested():
    v1 = cfg_from_source(
        "int f() { int x = 0; for (int i = 0; i < 2; i = i + 1) { x = x + 1; } return x; }"
    )
    v2 = cfg_from_source(
        "int f() { int x = 0; for (int i = 0; i < 1; i = i + 1) { x = x + 1; } return x; }"
    )
    res = compare(v1, v2, max_loop_iterations=2)
    assert res.verdict is Verdict.NON_EQUIVALENT
    assert res.counterexample is not None
    assert res.counterexample.inputs == ()
    assert res.counterexample.original == ConcreteReturn(2)
    assert res.counterexample.modified == ConcreteReturn(1)

    nested_cfg = load_loop_mock("nested")
    const4 = cfg_from_source("int nested() { return 4; }")
    assert compare(nested_cfg, const4, max_loop_iterations=1).verdict is Verdict.UNKNOWN
    assert compare(nested_cfg, const4, max_loop_iterations=2).verdict is Verdict.EQUIVALENT
    assert execute_cfg(nested_cfg, ()) == ConcreteReturn(4)


def test_two_truncated_loops_never_declared_equivalent():
    f1 = load_loop_mock("forever")
    f2 = load_loop_mock("forever")
    res = compare(f1, f2, max_loop_iterations=2)
    assert res.verdict is Verdict.UNKNOWN
    assert res.complete is False
    assert any("LOOP_LIMIT" in r for r in res.reasons)


def test_reproduced_witness_takes_precedence_over_pending_truncations():
    v1 = cfg_from_source(
        """
        int count(int n) {
            int i = 0;
            while (i < n) {
                i = i + 1;
            }
            return i;
        }
        """
    )
    v2 = cfg_from_source(
        """
        int count(int n) {
            if (n == 0) {
                return 99;
            }
            int i = 0;
            while (i < n) {
                i = i + 1;
            }
            return i;
        }
        """
    )
    # With k=1, n>=2 paths are truncated, yet n=0 reproduces 0 vs 99!
    res = compare(v1, v2, max_loop_iterations=1)
    assert res.verdict is Verdict.NON_EQUIVALENT
    assert res.counterexample is not None
    assert res.counterexample.inputs == (0,)
    assert res.counterexample.original == ConcreteReturn(0)
    assert res.counterexample.modified == ConcreteReturn(99)


def test_replay_step_limit_does_not_confirm_witness():
    c1 = load_loop_mock("count1")
    c2 = load_loop_mock("count2")
    # count2 requires 7 blocks (I, H, B, H, B, H, F); max_steps=2 cannot finish replay.
    res = compare(c1, c2, max_loop_iterations=2, replay_max_steps=2)
    assert res.verdict is Verdict.UNKNOWN
    assert res.complete is False
    assert any("Concrete validation failed" in r for r in res.reasons)


def test_loops_without_bound_report_unsupported():
    c1 = load_loop_mock("count1")
    c2 = load_loop_mock("count2")
    rep = compare_report(c1, c2)
    assert rep.status is ReportStatus.UNSUPPORTED
    assert rep.result is None
    with pytest.raises(UnsupportedComparisonError):
        compare(c1, c2)


def test_transformer_proposal_inside_loop_with_bound():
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
    parsed = parse(src)
    assert isinstance(parsed, ast.ProgramNode)
    checked = analyze(parsed)
    assert isinstance(checked, SemanticResult)

    # With k=1, loop is truncated -> UNKNOWN -> proposal NOT recommended
    props_k1 = propose(checked, lambda a, b: compare(a, b, max_loop_iterations=1))
    assert len(props_k1) == 1
    assert props_k1[0].status == "UNKNOWN"
    assert props_k1[0].recommended is False

    # With k=2, loop is completely covered -> EQUIVALENT -> proposal recommended!
    props_k2 = propose(checked, lambda a, b: compare(a, b, max_loop_iterations=2))
    assert len(props_k2) == 1
    assert props_k2[0].status == "EQUIVALENT"
    assert props_k2[0].recommended is True
