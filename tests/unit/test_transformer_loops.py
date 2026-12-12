"""Regeneración y propuestas sobre bucles a través de las APIs públicas de A."""

import shutil
import subprocess

import pytest

from src.cfg import build_cfgs
from src.contracts import ast_nodes as ast
from src.contracts.cfg_models import ControlFlowGraph, ControlFlowGraphV2, EdgeType
from src.contracts.symbolic_models import ConcreteReturn, Counterexample, EquivalenceResult, Verdict
from src.parser import parse
from src.semantics import SemanticResult, analyze
from src.transformer import generate_source, propose


def checked(source):
    parsed = parse(source)
    assert isinstance(parsed, ast.ProgramNode), parsed
    result = analyze(parsed)
    assert isinstance(result, SemanticResult), result
    return result


def without_positions(value):
    """En la misma unidad se conservan también los symbol_id y los ámbitos."""
    if isinstance(value, dict):
        return {k: without_positions(v) for k, v in value.items() if k not in ("line", "column")}
    if isinstance(value, list):
        return [without_positions(v) for v in value]
    return value


def round_trip(source):
    original = checked(source)
    printed = generate_source(original.program)
    restored = checked(printed)
    assert generate_source(restored.program) == printed
    assert without_positions(restored.program.to_dict()) == without_positions(original.program.to_dict())
    assert without_positions(restored.symbol_table.to_dict()) == without_positions(
        original.symbol_table.to_dict()
    )
    graphs = build_cfgs(restored)
    for graph in graphs:
        assert ControlFlowGraph.from_json(graph.to_json()) == graph
    return restored, graphs


@pytest.mark.parametrize("source, guard", [
    ("int f(boolean p){while(p){} return 1;}", "p"),
    ("int f(){for(;;){}}", "true"),
    ("int f(int i){for(;i<3;){i=i+1;} return i;}", "i < 3"),
    ("int f(int i){for(i=0;;i=i+1){if(i>2){return i;}}}", "true"),
])
def test_empty_body_and_optional_clauses(source, guard):
    unit, (graph,) = round_trip(source)
    printed = generate_source(unit.program.functions[0])
    assert "for" not in printed
    assert f"while ({guard}) {{" in printed
    assert isinstance(graph, ControlFlowGraphV2)
    assert len(graph.loops) == 1
    assert propose(unit) == ()


EARLY = """int f(int stop, boolean skip, int d) {
    for (int i=0; i<3 && (skip || 8/d>i); i=i+1) {
        int current=i;
        if (current==stop) {return i;}
    }
    int i=9;
    return i;
}"""


def outgoing(graph, block_id):
    return {e.edge_type: e for e in graph.edges if e.source_block_id == block_id}


def test_for_scope_short_circuit_and_early_return():
    unit, (graph,) = round_trip(EARLY)
    outer, after, final = unit.program.functions[0].body.statements
    index, loop = outer.statements
    body, update = loop.body.statements
    local, decision = body.statements
    assert index.symbol_id != after.symbol_id == final.value.symbol_id
    assert local.symbol_id == decision.condition.left.symbol_id
    assert index.symbol_id == local.initializer.symbol_id == loop.condition.left.left.symbol_id
    assert update.target.symbol_id == update.value.left.symbol_id == index.symbol_id
    assert "while (i < 3 && (skip || 8 / d > i))" in generate_source(unit.program)

    region, = graph.loops
    header = outgoing(graph, region.header_id)
    assert {edge.condition for edge in header.values()} == {loop.condition}
    blocks = {b.block_id: b.instructions for b in graph.blocks}
    branches = outgoing(graph, header[EdgeType.TRUE].target_block_id)
    early = branches[EdgeType.TRUE].target_block_id
    normal = branches[EdgeType.FALSE].target_block_id
    assert blocks[early] == decision.then_block.statements
    assert early in graph.exit_block_ids and not outgoing(graph, early)
    assert blocks[normal] == (update,)
    assert outgoing(graph, normal)[EdgeType.UNCONDITIONAL].target_block_id == region.header_id


def test_unreachable_update_is_valid_minijava():
    # javac rechaza la actualización explícita tras un retorno incondicional.
    unit, (graph,) = round_trip("int f(int n){for(int i=0;i<n;i=i+1){return i;} return 0;}")
    assert "i = i + 1;" in generate_source(unit.program)
    assert not any(isinstance(stmt, ast.AssignStmtNode) for b in graph.blocks for stmt in b.instructions)


MIXED = """int plain(){return 7;}
boolean nested(boolean run, int d) {
    while (run) {
        for (int i=0; i<3; i=i+1) {
            if (d!=0) {if (8/d>i) {return true;}}
            if (i==1) {
                if (run) {return false;} else {return true;}
            }
        }
        run=false;
    }
    return false;
}"""


def test_nested_proposals_keep_original_sites_and_share_untouched_nodes():
    unit = checked(MIXED)
    before = unit.program.to_json()
    outer, fallback = unit.program.functions[1].body.statements
    lowered, stop = outer.body.statements
    index, inner = lowered.statements
    body, update = inner.body.statements
    first, second = body.statements
    inverse, = second.then_block.statements

    merged, boolean = propose(unit)
    assert [(p.rule, p.line, p.column) for p in (merged, boolean)] == [
        ("merge-nested-if", 5, 12), ("boolean-return", 7, 16),
    ]
    assert propose(unit) == (merged, boolean)
    assert unit.program.to_json() == before
    for proposal in (merged, boolean):
        assert proposal.status == "PENDING_B1" and not proposal.recommended
        changed, tail = proposal.transformed.body.statements
        assert changed.condition is outer.condition and tail is fallback
        wrapper, sibling = changed.body.statements
        assert sibling is stop and wrapper.statements[0] is index
        loop = wrapper.statements[1]
        assert loop.condition is inner.condition and loop.body.statements[1] is update
        left, right = loop.body.statements[0].statements
        if proposal is merged:
            assert right is second
            assert left.condition.operator is ast.BinaryOp.AND
            assert left.condition.left is first.condition
            assert left.condition.right is first.then_block.statements[0].condition
        else:
            assert left is first
            ret, = right.then_block.statements
            assert ret.value.operator is ast.UnaryOp.NOT and ret.value.operand is inverse.condition


@pytest.mark.parametrize("result, recommended", [
    (EquivalenceResult(Verdict.UNKNOWN, False, reasons=("Cota agotada",)), False),
    (EquivalenceResult(Verdict.NON_EQUIVALENT, False, Counterexample(
        (True, 2), ConcreteReturn(True), ConcreteReturn(False))), False),
    (EquivalenceResult(Verdict.EQUIVALENT, True), True),
])
def test_comparator_receives_each_regenerated_graph(result, recommended):
    unit, (plain, nested) = round_trip(MIXED)
    assert type(plain) is ControlFlowGraph and plain.schema_version == 1
    assert isinstance(nested, ControlFlowGraphV2) and len(nested.loops) == 2
    calls = []

    def compare(original, modified):
        calls.append((original, modified))
        return result

    proposals = propose(unit, compare)
    assert len(calls) == len(proposals) == 2
    for proposal, (original, modified) in zip(proposals, calls):
        assert proposal.function_name == "nested"
        assert original is proposal.original_cfg and original == nested
        assert proposal.source == generate_source(proposal.transformed)
        regenerated, = build_cfgs(checked(proposal.source))
        assert modified is proposal.transformed_cfg and modified == regenerated
        assert original != modified
        assert proposal.comparison is result and proposal.status == result.verdict.value
        assert proposal.recommended is recommended


@pytest.mark.skipif(not (shutil.which("javac") and shutil.which("java")), reason="Requiere JDK")
def test_java_short_circuit_exception_and_early_return(tmp_path):
    regenerated = generate_source(checked(EARLY).program)
    java = tmp_path / "Check.java"
    java.write_text(f"""
class Check {{
    static class Original {{ {EARLY} }}
    static class Restored {{ {regenerated} }}

    public static void main(String[] args) {{
        Original a = new Original();
        Restored b = new Restored();
        System.out.println(a.f(2, true, 0) + " " + b.f(2, true, 0));
        System.out.println(a.f(2, false, 4) + " " + b.f(2, false, 4));
        try {{ a.f(0, false, 0); }} catch (ArithmeticException e) {{ System.out.println("a"); }}
        try {{ b.f(0, false, 0); }} catch (ArithmeticException e) {{ System.out.println("b"); }}
    }}
}}
""", encoding="utf-8")
    subprocess.run(["javac", java.name], cwd=tmp_path, check=True, timeout=20)
    run = subprocess.run(["java", "-cp", ".", "Check"], cwd=tmp_path, check=True,
                         timeout=10, capture_output=True, text=True)
    assert run.stdout.splitlines() == ["2 2", "9 9", "a", "b"]
