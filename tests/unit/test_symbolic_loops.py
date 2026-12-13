"""Unit tests for B2.1: bounded symbolic exploration over CFG v2 loops."""

import ast as py_ast
from pathlib import Path

import pytest

from src.cfg import build_cfgs
from src.contracts import ast_nodes as ast
from src.contracts.cfg_models import (
    BasicBlock,
    CFGEdge,
    ControlFlowGraph,
    ControlFlowGraphV2,
    EdgeType,
    LoopRegion,
)
from src.contracts.symbol_table import Scope, Symbol, SymbolKind, SymbolTable
from src.contracts.symbolic_models import (
    AnalysisReport,
    ExceptionOutcome,
    ReportStatus,
    ReturnOutcome,
    SSARef,
    SymbolicLiteral,
    SymbolicOperation,
    TruncatedOutcome,
)
from src.parser import parse
from src.semantics import SemanticResult, analyze
from src.symbolic import explore_cfg
from src.symbolic.terms import operation

LOOPS = Path(__file__).resolve().parents[1] / "mocks" / "loops"
SYMBOLIC_DIR = Path(__file__).resolve().parents[2] / "src" / "symbolic"


def load_loop_mock(name: str) -> ControlFlowGraphV2:
    cfg = ControlFlowGraph.from_json((LOOPS / f"{name}.json").read_text(encoding="utf-8"))
    assert isinstance(cfg, ControlFlowGraphV2)
    return cfg


def build_cfg(source: str) -> ControlFlowGraph:
    parsed = parse(source)
    assert isinstance(parsed, ast.ProgramNode), parsed
    checked = analyze(parsed)
    assert isinstance(checked, SemanticResult), checked
    cfgs = build_cfgs(checked)
    assert len(cfgs) == 1
    return cfgs[0]


def fold_return_value(path) -> int | bool:
    assert isinstance(path.outcome, ReturnOutcome)
    binding_map = {b.reference: b.value for b in path.state.bindings}

    def fold(term):
        if isinstance(term, SymbolicLiteral):
            return term.value
        if isinstance(term, SSARef):
            return fold(binding_map[term])
        if isinstance(term, SymbolicOperation):
            args = [SymbolicLiteral(op.value_type, fold(op)) for op in term.operands]
            folded = operation(term.operator, *args)
            assert isinstance(folded, SymbolicLiteral)
            return folded.value
        raise AssertionError(f"Non-constant term: {term}")

    return fold(path.outcome.value)


def test_symbolic_package_remains_independent_of_z3():
    for py_file in SYMBOLIC_DIR.glob("*.py"):
        tree = py_ast.parse(py_file.read_text(encoding="utf-8"))
        for node in py_ast.walk(tree):
            if isinstance(node, py_ast.Import):
                for alias in node.names:
                    assert alias.name != "z3" and not alias.name.startswith("z3.")
            elif isinstance(node, py_ast.ImportFrom) and node.module:
                assert node.module != "z3" and not node.module.startswith("z3.")


def test_oracle_zero_k0():
    rep = explore_cfg(load_loop_mock("zero"), max_loop_iterations=0)
    assert rep.status is ReportStatus.COMPLETED
    assert len(rep.original_paths) == 1
    assert fold_return_value(rep.original_paths[0]) == 0
    assert AnalysisReport.from_json(rep.to_json()) == rep


def test_oracle_guard_exception_k0():
    rep = explore_cfg(load_loop_mock("guard_exception"), max_loop_iterations=0)
    assert rep.status is ReportStatus.COMPLETED
    assert len(rep.original_paths) == 1
    assert rep.original_paths[0].outcome == ExceptionOutcome("java.lang.ArithmeticException")
    assert AnalysisReport.from_json(rep.to_json()) == rep


def test_oracle_early_return_k0_and_k1():
    cfg = load_loop_mock("early_return")

    rep0 = explore_cfg(cfg, max_loop_iterations=0)
    assert rep0.status is ReportStatus.COMPLETED
    assert len(rep0.original_paths) == 1
    assert rep0.original_paths[0].outcome == TruncatedOutcome("LOOP_LIMIT:L:0")
    assert rep0.original_paths[0].block_ids == ("H",)

    rep1 = explore_cfg(cfg, max_loop_iterations=1)
    assert rep1.status is ReportStatus.COMPLETED
    assert len(rep1.original_paths) == 1
    assert fold_return_value(rep1.original_paths[0]) == 7
    assert rep1.original_paths[0].block_ids == ("H", "R")


def test_oracle_forever_k0_and_k2_never_returns():
    cfg = load_loop_mock("forever")
    for k, expected_trace in ((0, ("H",)), (2, ("H", "H", "H"))):
        rep = explore_cfg(cfg, max_loop_iterations=k)
        assert rep.status is ReportStatus.COMPLETED
        assert len(rep.original_paths) == 1
        path = rep.original_paths[0]
        assert path.outcome == TruncatedOutcome(f"LOOP_LIMIT:L:{k}")
        assert path.block_ids == expected_trace
        assert not isinstance(path.outcome, ReturnOutcome)


def test_oracle_count1_k0_and_k1():
    cfg = load_loop_mock("count1")

    rep0 = explore_cfg(cfg, max_loop_iterations=0)
    assert len(rep0.original_paths) == 1
    assert rep0.original_paths[0].outcome == TruncatedOutcome("LOOP_LIMIT:L:0")
    assert rep0.original_paths[0].state.block_id == "H"

    rep1 = explore_cfg(cfg, max_loop_iterations=1)
    assert len(rep1.original_paths) == 1
    assert fold_return_value(rep1.original_paths[0]) == 1
    assert rep1.original_paths[0].block_ids == ("I", "H", "B", "H", "F")


def test_oracle_count2_k1_and_k2():
    cfg = load_loop_mock("count2")

    rep1 = explore_cfg(cfg, max_loop_iterations=1)
    assert len(rep1.original_paths) == 1
    assert rep1.original_paths[0].outcome == TruncatedOutcome("LOOP_LIMIT:L:1")
    assert rep1.original_paths[0].block_ids == ("I", "H", "B", "H")

    rep2 = explore_cfg(cfg, max_loop_iterations=2)
    assert len(rep2.original_paths) == 1
    assert fold_return_value(rep2.original_paths[0]) == 2
    assert rep2.original_paths[0].block_ids == ("I", "H", "B", "H", "B", "H", "F")
    assert AnalysisReport.from_json(rep2.to_json()) == rep2


def test_oracle_nested_k1_and_k2_independent_inner_activations():
    cfg = load_loop_mock("nested")

    rep1 = explore_cfg(cfg, max_loop_iterations=1)
    assert rep1.status is ReportStatus.COMPLETED
    assert len(rep1.original_paths) == 1
    assert rep1.original_paths[0].outcome == TruncatedOutcome("LOOP_LIMIT:inner:1")

    rep2 = explore_cfg(cfg, max_loop_iterations=2)
    assert rep2.status is ReportStatus.COMPLETED
    assert len(rep2.original_paths) == 1
    path = rep2.original_paths[0]
    assert fold_return_value(path) == 4
    # Inner body B must have been executed 4 times across two outer iterations
    assert path.block_ids.count("B") == 4
    # SSA versions of x increment independently across activations (0..4)
    x_versions = [b.reference.version for b in path.state.bindings if b.reference.symbol_id == "x"]
    assert x_versions == [0, 1, 2, 3, 4]
    assert AnalysisReport.from_json(rep2.to_json()) == rep2


def test_undeclared_cycle_rejected_before_exploring():
    with pytest.raises(ValueError, match="Cycle"):
        ControlFlowGraph.from_json((LOOPS / "invalid/undeclared_cycle.json").read_text(encoding="utf-8"))


def test_missing_bound_returns_unsupported_and_invalid_bound_raises():
    cfg = load_loop_mock("count1")
    rep = explore_cfg(cfg)
    assert rep.status is ReportStatus.UNSUPPORTED
    assert rep.diagnostics

    for bad in (-1, True, False, 1.5, "2"):
        with pytest.raises(ValueError):
            explore_cfg(cfg, max_loop_iterations=bad)  # type: ignore[arg-type]


def test_symbolic_guard_at_k_yields_exit_and_truncation():
    cfg = build_cfg(
        """
        int countUp(int n) {
            int i = 0;
            while (i < n) {
                i = i + 1;
            }
            return i;
        }
        """
    )
    assert isinstance(cfg, ControlFlowGraphV2)
    loop_id = cfg.loops[0].loop_id

    rep = explore_cfg(cfg, max_loop_iterations=1)
    assert rep.status is ReportStatus.COMPLETED
    returns = [p for p in rep.original_paths if isinstance(p.outcome, ReturnOutcome)]
    truncated = [p for p in rep.original_paths if isinstance(p.outcome, TruncatedOutcome)]

    # Path 1: i=0 >= n -> return 0; Path 2: i=0 < n, i=1 >= n -> return 1
    assert len(returns) == 2
    # Path 3: i=0 < n, i=1 < n -> truncated at k=1 without executing second body!
    assert len(truncated) == 1
    assert truncated[0].outcome == TruncatedOutcome(f"LOOP_LIMIT:{loop_id}:1")
    # Only two SSA writes to i occurred (i@0 = 0 and i@1 = i@0 + 1); limit did not write i@2
    i_writes = [b for b in truncated[0].state.bindings if b.reference.symbol_id == "s_1" or b.reference.version >= 0]
    assert len(i_writes) == 2
    assert len(truncated[0].state.path_condition) == 2
    assert AnalysisReport.from_json(rep.to_json()) == rep


def test_early_return_and_exception_skip_for_update():
    cfg = build_cfg(
        """
        int skipUpdate(boolean stop, int d) {
            int x = 0;
            for (int i = 0; i < 2; i = i + (10 / d)) {
                x = x + 1;
                if (stop) {
                    return x;
                }
            }
            return x;
        }
        """
    )
    rep = explore_cfg(cfg, max_loop_iterations=2)
    assert rep.status is ReportStatus.COMPLETED
    # Path where stop=true returns 1 immediately without ever evaluating 10 / d (no divisor constraint)
    early_returns = [
        p for p in rep.original_paths
        if isinstance(p.outcome, ReturnOutcome)
        and fold_return_value(p) == 1
        and len(p.state.path_condition) == 1
    ]
    exceptions = [
        p for p in rep.original_paths
        if isinstance(p.outcome, ExceptionOutcome)
        and p.outcome.exception_type == "java.lang.ArithmeticException"
    ]
    assert len(early_returns) == 1
    assert exceptions


def test_feasibility_checker_prunes_only_false_not_none():
    cfg = build_cfg(
        """
        int f(int n) {
            int i = 0;
            while (i < n) {
                i = i + 1;
            }
            return i;
        }
        """
    )
    rep_unknown = explore_cfg(cfg, feasibility_checker=lambda _: None, max_loop_iterations=1)
    rep_none = explore_cfg(cfg, feasibility_checker=None, max_loop_iterations=1)
    assert len(rep_unknown.original_paths) == len(rep_none.original_paths) == 3

    # Prune all FALSE guard branches (those containing a negated constraint)
    def reject_negated(state):
        for c in state.path_condition:
            if isinstance(c, SymbolicOperation) and c.operator.value == "!":
                return False
        return True

    rep_pruned = explore_cfg(cfg, feasibility_checker=reject_negated, max_loop_iterations=1)
    assert len(rep_pruned.original_paths) == 1
    assert isinstance(rep_pruned.original_paths[0].outcome, TruncatedOutcome)


def test_unreachable_terminal_under_symbolic_guard_becomes_truncated():
    param = ast.ParamNode(1, 10, "flag", ast.ValueType.BOOLEAN, "s_flag")
    cond = ast.VarRefNode(2, 7, "flag", "s_flag")
    cfg = ControlFlowGraphV2(
        function_name="unreach",
        return_type=ast.ValueType.INT,
        parameters=(param,),
        entry_block_id="H",
        exit_block_ids=(),
        blocks=(BasicBlock("H", ()), BasicBlock("U", ())),
        edges=(
            CFGEdge("H", "H", EdgeType.TRUE, cond),
            CFGEdge("H", "U", EdgeType.FALSE, cond),
        ),
        loops=(LoopRegion("L", "H", ("H",), None),),
        unreachable_block_ids=("U",),
        symbol_table=SymbolTable(
            scopes=(Scope("fn", None),),
            symbols=(Symbol("s_flag", "flag", ast.ValueType.BOOLEAN, SymbolKind.PARAMETER, "fn", 1, 10),),
        ),
    )
    rep = explore_cfg(cfg, max_loop_iterations=0)
    outcomes = {p.outcome for p in rep.original_paths}
    assert TruncatedOutcome("LOOP_LIMIT:L:0") in outcomes
    assert TruncatedOutcome("UNREACHABLE_TERMINAL:U") in outcomes
    assert not any(isinstance(o, ReturnOutcome) for o in outcomes)
