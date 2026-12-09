"""Wire compatibility tests for the shared SemanticGuard contracts."""

import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from src.contracts.ast_nodes import (
    ASTNode,
    BinaryOp,
    BlockNode,
    ConditionalExprNode,
    FunctionDeclNode,
    IfStmtNode,
    LiteralNode,
    ProgramNode,
    ReturnStmtNode,
    ValueType,
    WhileStmtNode,
)
from src.contracts.cfg_models import ControlFlowGraph
from src.contracts.symbol_table import Scope, Symbol, SymbolKind, SymbolTable
from src.contracts.symbolic_models import (
    AnalysisReport,
    ConcreteException,
    ConcreteReturn,
    ControlOp,
    Counterexample,
    EquivalenceResult,
    ExceptionOutcome,
    ExecutionPath,
    InputRef,
    ReportStatus,
    ReturnOutcome,
    SSABinding,
    SSARef,
    SymbolicLiteral,
    SymbolicOperation,
    SymbolicState,
    TruncatedOutcome,
    Verdict,
)

MOCKS = Path(__file__).resolve().parents[1] / "mocks"
MOCK_NAMES = (
    "pair1_equiv_v1.json",
    "pair1_equiv_v2.json",
    "pair2_bug_v1.json",
    "pair2_bug_v2.json",
    "pair3_nested_v1.json",
    "pair3_nested_v2.json",
)


def mock_data(name):
    return json.loads((MOCKS / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", MOCK_NAMES)
def test_cfg_round_trip_preserves_all_fields(name):
    payload = (MOCKS / name).read_text(encoding="utf-8")
    cfg = ControlFlowGraph.from_json(payload)
    expected = json.loads(payload)
    assert cfg.to_dict() == expected
    assert json.loads(cfg.to_json()) == expected
    assert ControlFlowGraph.from_dict(expected) == cfg
    assert ControlFlowGraph.from_json(cfg.to_json()) == cfg
    assert cfg.to_json() == ControlFlowGraph.from_json(cfg.to_json()).to_json()


def test_ast_round_trip_with_recursive_variants_and_source_coordinates():
    truth = LiteralNode(3, 6, True)
    result = ConditionalExprNode(4, 11, truth, LiteralNode(4, 18, 2), LiteralNode(4, 22, 3))
    returned = ReturnStmtNode(4, 4, result)
    branch = IfStmtNode(3, 2, truth, BlockNode(3, 12, (returned,)))
    loop = WhileStmtNode(2, 2, truth, BlockNode(2, 15, (branch,)))
    body = BlockNode(1, 9, (loop, returned))
    program = ProgramNode(1, 0, (FunctionDeclNode(1, 0, "f", ValueType.INT, (), body),))

    restored = ASTNode.from_json(program.to_json())
    assert restored == program
    assert ProgramNode.from_dict(program.to_dict()) == program
    restored_loop = restored.functions[0].body.statements[0]
    assert restored_loop.body.statements[0].then_block.statements[0].value.line == 4
    assert type(LiteralNode.from_json(truth.to_json()).value) is bool


def test_frozen_models_reject_mutable_inputs_and_copy_json_data():
    data = mock_data("pair1_equiv_v1.json")
    cfg = ControlFlowGraph.from_dict(data)

    with pytest.raises(FrozenInstanceError):
        cfg.blocks[0].block_id = "changed"
    with pytest.raises(ValueError, match="immutable tuple"):
        BlockNode(1, 0, [])
    data["parameters"][0]["name"] = "changed"
    assert cfg.parameters[0].name == "a"
    encoded = cfg.to_dict()
    encoded["parameters"][0]["name"] = "changed"
    assert cfg.parameters[0].name == "a"


def test_nested_symbol_table_preserves_distinct_homonyms():
    scopes = (Scope("root"), Scope("left", "root"), Scope("right", "root"))
    symbols = (
        Symbol("a1", "x", ValueType.INT, SymbolKind.LOCAL, "left", 4, 2),
        Symbol("a2", "x", ValueType.BOOLEAN, SymbolKind.LOCAL, "right", 7, 2),
    )
    table = SymbolTable(scopes, symbols)
    assert SymbolTable.from_dict(table.to_dict()) == table
    assert SymbolTable.from_json(table.to_json()).symbols == symbols


@pytest.mark.parametrize(
    "scopes",
    [
        (Scope("x"), Scope("x")),
        (Scope("x", "missing"),),
        (Scope("x", "y"), Scope("y", "x")),
    ],
)
def test_symbol_table_rejects_invalid_hierarchy(scopes):
    with pytest.raises(ValueError):
        SymbolTable(scopes, ())


def test_symbolic_paths_and_counterexample_are_json_only():
    shared = InputRef(ValueType.INT, 0)
    first = SSARef(ValueType.INT, "original.entry", "age", 0)
    negated = SymbolicOperation(ValueType.INT, ControlOp.NEGATE, (first,))
    condition = SymbolicOperation(
        ValueType.BOOLEAN, BinaryOp.GREATER_EQUAL, (first, SymbolicLiteral(ValueType.INT, 18))
    )
    state = SymbolicState("exit", (SSABinding(first, shared),), (condition,))
    path = ExecutionPath(("entry", "exit"), state, ReturnOutcome(negated))
    exceptional = ExecutionPath(("entry", "exit"), state, ExceptionOutcome("java.lang.ArithmeticException"))
    witness = Counterexample((18,), ConcreteReturn(-18), ConcreteException("java.lang.ArithmeticException"))
    analysis = AnalysisReport(
        "f", ReportStatus.COMPLETED, EquivalenceResult(Verdict.NON_EQUIVALENT, True, witness),
        (path,), (exceptional,),
    )

    restored = AnalysisReport.from_json(analysis.to_json())
    assert restored == analysis
    assert AnalysisReport.from_dict(analysis.to_dict()) == analysis
    assert json.loads(analysis.to_json()) == analysis.to_dict()
    assert restored.original_paths[0].outcome.value.operator is ControlOp.NEGATE


def test_incomplete_path_keeps_cutoff_reason():
    cutoff = ExecutionPath(("head", "head"), SymbolicState("head"), TruncatedOutcome("LOOP_LIMIT"))
    report = AnalysisReport(
        "loop", ReportStatus.COMPLETED,
        EquivalenceResult(Verdict.UNKNOWN, False, reasons=("LOOP_LIMIT",)),
        (cutoff,),
    )
    assert AnalysisReport.from_json(report.to_json()) == report
    with pytest.raises(ValueError, match="complete analysis"):
        EquivalenceResult(Verdict.EQUIVALENT, False)
    with pytest.raises(ValueError, match="counterexample"):
        EquivalenceResult(Verdict.NON_EQUIVALENT, True)
    with pytest.raises(ValueError, match="reason"):
        EquivalenceResult(Verdict.UNKNOWN, False)


def test_mathematical_integer_survives_round_trip():
    large_integer = 2**65
    restored = SymbolicLiteral.from_json(SymbolicLiteral(ValueType.INT, large_integer).to_json())
    assert restored.value == large_integer
    with pytest.raises(ValueError, match="does not match"):
        SymbolicLiteral(ValueType.INT, True)


@pytest.mark.parametrize(
    ("field", "replacement", "message"),
    [
        ("schema_version", 2, "schema version"),
        ("schema_version", True, "Expected"),
        ("entry_block_id", "missing", "entry block"),
        ("exit_block_ids", [], "Exit IDs"),
    ],
)
def test_cfg_rejects_incompatible_schema_or_invalid_block_ids(field, replacement, message):
    data = mock_data("pair1_equiv_v1.json")
    data[field] = replacement
    with pytest.raises(ValueError, match=message):
        ControlFlowGraph.from_dict(data)


def test_cfg_rejects_incomplete_branch_and_unresolved_symbols():
    data = mock_data("pair1_equiv_v1.json")
    data["edges"].pop()
    with pytest.raises(ValueError, match="TRUE/FALSE pair"):
        ControlFlowGraph.from_dict(data)

    data = mock_data("pair1_equiv_v1.json")
    data["blocks"][1]["instructions"][0]["value"]["symbol_id"] = "missing"
    with pytest.raises(ValueError, match="Unresolved CFG symbol"):
        ControlFlowGraph.from_dict(data)


def test_cfg_rejects_duplicate_keys_and_unknown_fields():
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        ControlFlowGraph.from_json('{"schema_version": 1, "schema_version": 2}')

    data = mock_data("pair1_equiv_v1.json")
    data["extra"] = None
    with pytest.raises(ValueError, match="unexpected"):
        ControlFlowGraph.from_dict(data)



def test_cfg_distinguishes_boolean_from_integer_in_branch_conditions():
    data = mock_data("pair1_equiv_v1.json")
    data["edges"][0]["condition"] = LiteralNode(2, 6, True).to_dict()
    data["edges"][1]["condition"] = LiteralNode(2, 6, 1).to_dict()
    with pytest.raises(ValueError, match="TRUE/FALSE pair"):
        ControlFlowGraph.from_dict(data)
