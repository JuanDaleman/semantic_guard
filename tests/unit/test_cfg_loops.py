"""Integración del AST resuelto, el contrato CFG v2 y el exportador DOT."""

from collections import Counter, deque
from pathlib import Path
import re

import pytest

from src.cfg import build_cfgs, cfg_to_dot
from src.contracts import ast_nodes as ast
from src.contracts.cfg_models import ControlFlowGraph, ControlFlowGraphV2, EdgeType
from src.parser import parse
from src.semantics import SemanticResult, analyze


MOCKS = Path(__file__).parents[1] / "mocks" / "loops"


def _outgoing(graph, block_id):
    return {e.edge_type: e for e in graph.edges if e.source_block_id == block_id}


def _topology(graph):
    """Numera por relaciones desde la entrada, independientemente de los IDs."""
    ids = {graph.entry_block_id: 0}
    pending = deque(ids)
    edges = []
    while pending:
        source = pending.popleft()
        for kind, edge in sorted(_outgoing(graph, source).items()):
            target = edge.target_block_id
            if target not in ids:
                ids[target] = len(ids)
                pending.append(target)
            edges.append((ids[source], kind, ids[target]))
    headers = {loop.loop_id: ids[loop.header_id] for loop in graph.loops}
    regions = {
        ids[loop.header_id]: (
            {ids[member] for member in loop.member_block_ids},
            headers.get(loop.parent_loop_id),
        )
        for loop in graph.loops
    }
    return (edges, regions, {ids[b] for b in graph.exit_block_ids},
            {ids[b] for b in graph.unreachable_block_ids})


def _check_dot(graph, dot):
    keys = {block.block_id: f"n{i}" for i, block in enumerate(graph.blocks)}
    members = {
        loop.header_id: set(loop.member_block_ids)
        for loop in getattr(graph, "loops", ())
    }
    expected = Counter(
        (keys[e.source_block_id], keys[e.target_block_id], e.edge_type.value,
         e.source_block_id in members.get(e.target_block_id, ()))
        for e in graph.edges
    )
    lines = [line for line in dot.splitlines() if " -> " in line]
    actual = Counter()
    for line in lines:
        match = re.fullmatch(r'\s*(n\d+) -> (n\d+) \[.*\blabel="?(\w+).*]', line)
        assert match is not None, line
        actual[(*match.groups(), " (regreso)" in line)] += 1
    assert actual == expected


def _compile(source):
    tree = parse(source)
    assert isinstance(tree, ast.ProgramNode), tree
    result = analyze(tree)
    assert isinstance(result, SemanticResult), result
    graphs = build_cfgs(result)
    dots = []
    for graph in graphs:
        restored = ControlFlowGraph.from_json(graph.to_json())
        assert type(restored) is type(graph)
        assert restored == graph
        dot = cfg_to_dot(restored)
        _check_dot(graph, dot)
        dots.append(dot)
    return result, graphs, dots


@pytest.mark.parametrize(("fixture", "source"), [
    ("zero", "int f(){while(false){} return 0;}"),
    ("guard_exception", "int f(){while(1 / 0 > 0){} return 0;}"),
    ("early_return", "int f(){while(true){return 7;} return 0;}"),
    ("forever", "int f(){while(true){}}"),
    ("count1", "int f(){int i=0; while(i<1){i=i+1;} return i;}"),
    ("count2", "int f(){int i=0; for(;i<2;i=i+1){} return i;}"),
    ("nested", """int f(){
        int i=0; int x=0;
        while(i<2){int j=0; for(;j<2;j=j+1){x=x+1;} i=i+1;}
        return x;
    }"""),
])
def test_loops_match_frozen_topology(fixture, source):
    _, (graph,), (dot,) = _compile(source)
    assert isinstance(graph, ControlFlowGraphV2)
    mock = ControlFlowGraph.from_json((MOCKS / f"{fixture}.json").read_text(encoding="utf-8"))
    assert _topology(graph) == _topology(mock)
    blocks = {block.block_id: block.instructions for block in graph.blocks}
    for loop in graph.loops:
        assert blocks[loop.header_id] == ()
        edges = _outgoing(graph, loop.header_id)
        assert set(edges) == {EdgeType.TRUE, EdgeType.FALSE}
        assert edges[EdgeType.TRUE].condition == edges[EdgeType.FALSE].condition
        assert f"cabecera {loop.loop_id}" in dot
    for sink in graph.unreachable_block_ids:
        assert blocks[sink] == ()
        assert not _outgoing(graph, sink)
        assert sink not in graph.exit_block_ids
        assert "inalcanzable" in dot


def test_for_update_follows_normal_body_and_early_return_is_terminal():
    result, (graph,), _ = _compile("""
        int f(int limit, boolean stop) {
            int x=0;
            for(int i=0; i<limit; i=i+1) {
                if(stop) {return i;}
                x=x+i;
            }
            return x;
        }""")
    function, = result.program.functions
    x_decl, lowered, final_return = function.body.statements
    i_decl, loop_stmt = lowered.statements
    source_body, update = loop_stmt.body.statements
    decision, assignment = source_body.statements
    loop, = graph.loops
    blocks = {b.block_id: b.instructions for b in graph.blocks}
    assert blocks[graph.entry_block_id] == (x_decl, i_decl)
    assert _outgoing(graph, graph.entry_block_id)[EdgeType.UNCONDITIONAL].target_block_id == loop.header_id
    guard = _outgoing(graph, loop.header_id)
    assert all(edge.condition == loop_stmt.condition for edge in guard.values())
    assert blocks[guard[EdgeType.FALSE].target_block_id] == (final_return,)
    branches = _outgoing(graph, guard[EdgeType.TRUE].target_block_id)
    assert all(edge.condition == decision.condition for edge in branches.values())
    early = branches[EdgeType.TRUE].target_block_id
    normal = branches[EdgeType.FALSE].target_block_id
    assert blocks[early] == decision.then_block.statements
    assert early in graph.exit_block_ids
    assert not _outgoing(graph, early)
    assert blocks[normal] == (assignment, update)
    assert _outgoing(graph, normal)[EdgeType.UNCONDITIONAL].target_block_id == loop.header_id
    assert graph.parameters == function.parameters
    assert [parameter.name for parameter in graph.parameters] == ["limit", "stop"]
    ids = {param.symbol_id for param in function.parameters} | {x_decl.symbol_id, i_decl.symbol_id}
    assert graph.symbol_table.symbols == tuple(
        symbol for symbol in result.symbol_table.symbols if symbol.symbol_id in ids
    )


def test_for_retains_no_update_when_body_always_returns():
    _, (graph,), _ = _compile("""
        int f(int limit){
            for(int i=0;i<limit;i=i+1){return i;}
            return 0;
        }""")
    loop, = graph.loops
    arms = _outgoing(graph, loop.header_id)
    assert set(graph.exit_block_ids) == {edge.target_block_id for edge in arms.values()}
    assert all(not _outgoing(graph, target) for target in graph.exit_block_ids)
    assert not any(
        isinstance(node, ast.AssignStmtNode)
        for block in graph.blocks for node in block.instructions
    )


def test_normal_for_branches_join_before_update():
    _, (graph,), _ = _compile("""
        int f(boolean choose){
            int x=0;
            for(int i=0;i<2;i=i+1){if(choose){x=1;}else{x=2;}}
            return x;
        }""")
    loop, = graph.loops
    body = _outgoing(graph, loop.header_id)[EdgeType.TRUE].target_block_id
    arms = _outgoing(graph, body)
    join, = {
        _outgoing(graph, edge.target_block_id)[EdgeType.UNCONDITIONAL].target_block_id
        for edge in arms.values()
    }
    update, = next(b.instructions for b in graph.blocks if b.block_id == join)
    assert isinstance(update, ast.AssignStmtNode)
    assert update.target.name == "i"
    assert _outgoing(graph, join)[EdgeType.UNCONDITIONAL].target_block_id == loop.header_id


def test_constant_normal_guard_preserves_potential_division_exception():
    result, (graph,), (dot,) = _compile("int f(int d){while(1 / d > 0 || true){}}")
    loop, = graph.loops
    guard, = result.program.functions[0].body.statements
    arms = _outgoing(graph, loop.header_id)
    assert {edge.condition for edge in arms.values()} == {guard.condition}
    assert arms[EdgeType.TRUE].target_block_id == loop.header_id
    assert graph.unreachable_block_ids == (arms[EdgeType.FALSE].target_block_id,)
    assert graph.exit_block_ids == ()
    assert "TRUE (((1 / d) > 0) || true) (regreso)" in dot
    assert "FALSE (((1 / d) > 0) || true)" in dot


def test_nested_regions_use_immediate_parents_and_disjoint_siblings():
    _, (graph,), _ = _compile("""
        int f(boolean run, boolean stop) {
            while(run) {
                if(stop) {} else {return 1;}
                while(run) {while(run) {}}
                for(;run;) {}
            }
            return 0;
        }""")
    outer, = (loop for loop in graph.loops if loop.parent_loop_id is None)
    children = {loop.loop_id: loop for loop in graph.loops if loop.parent_loop_id == outer.loop_id}
    grandchild, = (loop for loop in graph.loops if loop.parent_loop_id in children)
    left = children.pop(grandchild.parent_loop_id)
    right, = children.values()
    assert set(grandchild.member_block_ids) < set(left.member_block_ids) < set(outer.member_block_ids)
    assert set(right.member_block_ids) < set(outer.member_block_ids)
    assert set(left.member_block_ids).isdisjoint(right.member_block_ids)
    for loop in graph.loops:
        members = set(loop.member_block_ids)
        assert all(
            e.target_block_id == loop.header_id
            for e in graph.edges
            if e.source_block_id not in members and e.target_block_id in members
        )


def test_final_unreachable_terminal_is_empty_after_structural_instructions():
    _, (graph,), _ = _compile("int f(){while(true){} int x=1;}")
    loop, = graph.loops
    after = _outgoing(graph, loop.header_id)[EdgeType.FALSE].target_block_id
    terminal, = graph.unreachable_block_ids
    assert _outgoing(graph, after)[EdgeType.UNCONDITIONAL].target_block_id == terminal
    assert not _outgoing(graph, terminal)
    assert next(b for b in graph.blocks if b.block_id == terminal).instructions == ()
    assert graph.exit_block_ids == ()


def test_cfg_version_is_selected_per_method():
    _, (plain, cyclic), _ = _compile("""
        int plain(int n){return n;}
        int cyclic(int n){while(n>0){n=n-1;} return n;}
    """)
    assert type(plain) is ControlFlowGraph
    assert plain.schema_version == 1
    assert "loops" not in plain.to_dict()
    assert type(cyclic) is ControlFlowGraphV2
    assert cyclic.schema_version == 2
    assert len(cyclic.loops) == 1


def test_loop_after_unconditional_return_has_no_structural_region():
    _, (graph,), _ = _compile("int f(){return 1; while(true){}}")
    assert isinstance(graph, ControlFlowGraphV2)
    assert graph.loops == ()
    assert graph.entry_block_id in graph.exit_block_ids
    assert graph.edges == ()
