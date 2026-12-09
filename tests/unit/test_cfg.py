from dataclasses import replace
from pathlib import Path

import pytest

from src.cfg import ast_to_dot, build_cfgs, cfg_to_dot
from src.contracts import ast_nodes as ast
from src.contracts.cfg_models import ControlFlowGraph, EdgeType
from src.parser import parse
from src.semantics import SemanticResult, analyze


def compile_graphs(source):
    tree = parse(source)
    assert isinstance(tree, ast.ProgramNode), tree
    result = analyze(tree)
    assert isinstance(result, SemanticResult), result
    graphs = build_cfgs(result)
    restored = tuple(ControlFlowGraph.from_json(g.to_json()) for g in graphs)
    assert restored == graphs
    assert [g.to_json() for g in build_cfgs(result)] == [g.to_json() for g in graphs]
    return result, restored


def successors(graph, block):
    return {e.edge_type: e.target_block_id for e in graph.edges if e.source_block_id == block}


def test_blocks_join_nested_else_if_and_early_returns():
    result, (g,) = compile_graphs("""
        int f(boolean b, int x) {
          int y = x; y = y + 1;
          if (b) { return y; int ignored; }
          else if (x > 0) { y = 2; } else { y = 3; }
          return y;
        }""")
    body = result.program.functions[0].body.statements
    blocks = {b.block_id: b.instructions for b in g.blocks}
    assert blocks[g.entry_block_id] == body[:2]
    outer = successors(g, g.entry_block_id)
    assert blocks[outer[EdgeType.TRUE]] == (body[2].then_block.statements[0],)
    inner = successors(g, outer[EdgeType.FALSE])
    join, = set(e.target_block_id for e in g.edges if e.edge_type == EdgeType.UNCONDITIONAL)
    assert all(successors(g, branch) == {EdgeType.UNCONDITIONAL: join} for branch in inner.values())
    assert [blocks[inner[k]][0].value.value for k in (EdgeType.TRUE, EdgeType.FALSE)] == [2, 3]
    assert blocks[join] == (body[-1],)
    assert set(g.exit_block_ids) == {outer[EdgeType.TRUE], join}
    assert all(not successors(g, end) for end in g.exit_block_ids)
    assert all(e.condition is None for e in g.edges if e.edge_type == EdgeType.UNCONDITIONAL)
    assert {s.name for s in g.symbol_table.symbols} == {"b", "x", "y"}


def test_both_return_and_empty_branches():
    _, (both, empty) = compile_graphs("""
        int f(boolean b){if(b){return 1;}else{return 2;} int dead; return 3;}
        int g(boolean b){if(b){}else{} return 4;}""")
    assert {block.instructions[-1].value.value for block in both.blocks if block.instructions} == {1, 2}
    assert len(both.blocks) == 3
    assert [s.name for s in both.symbol_table.symbols] == ["b"]
    join, = empty.exit_block_ids
    arms = successors(empty, empty.entry_block_id)
    assert set(arms) == {EdgeType.TRUE, EdgeType.FALSE}
    assert all(successors(empty, arm) == {EdgeType.UNCONDITIONAL: join} for arm in arms.values())


@pytest.mark.parametrize("guard", ["true", "!(2 < 1)", "(1 / x > 0 || true)"])
def test_impossible_fallthrough_preserves_guard_evaluation(guard):
    params = "int x" if "x" in guard else ""
    result, (g,) = compile_graphs(f"int f({params}){{if({guard}){{return 1;}}}}")
    exit_id, = g.exit_block_ids
    assert successors(g, g.entry_block_id) == {EdgeType.TRUE: exit_id, EdgeType.FALSE: exit_id}
    assert all(e.condition == result.program.functions[0].body.statements[0].condition for e in g.edges)
    assert [n.value.value for b in g.blocks for n in b.instructions] == [1]


def test_symbol_projection_and_sibling_bindings():
    result, graphs = compile_graphs("""
        int f(boolean p) { { if(p) { int x=1; return x; } else { int x=2; return x; } } }
        boolean g(boolean p) { boolean x=p; return x; }
    """)
    assert [g.function_name for g in graphs] == ["f", "g"]
    symbol_sets = []
    for graph, fn in zip(graphs, result.program.functions):
        assert (graph.parameters, graph.return_type) == (fn.parameters, fn.return_type)
        syms = {s.symbol_id: s for s in graph.symbol_table.symbols}
        symbol_sets.append(set(syms))
        assert all(s in result.symbol_table.symbols for s in syms.values())
        needed = {s.scope_id for s in syms.values()}
        for scope in reversed(result.symbol_table.scopes):
            if scope.scope_id in needed and scope.parent_scope_id is not None:
                needed.add(scope.parent_scope_id)
        assert graph.symbol_table.scopes == tuple(s for s in result.symbol_table.scopes if s.scope_id in needed)
        for block in graph.blocks:
            if block.instructions:
                decl, ret = block.instructions
                assert decl.symbol_id == ret.value.symbol_id
                symbol = syms[decl.symbol_id]
                assert (decl.line, decl.column) == (symbol.line, symbol.column)
    assert symbol_sets[0].isdisjoint(symbol_sets[1])
    left, right = [s for s in graphs[0].symbol_table.symbols if s.name == "x"]
    assert left.scope_id != right.scope_id
    parents = {s.scope_id: s.parent_scope_id for s in graphs[0].symbol_table.scopes}
    assert parents[left.scope_id] == parents[right.scope_id]


def test_short_circuit_ternary_and_implicit_else():
    result, (g,) = compile_graphs("""
        int f(boolean b, int x) {
          if (b || (x != 0 && 8 / x > 1)) {return b ? x : 8 % x;}
          return 0;
        }""")
    stmt, fallback = result.program.functions[0].body.statements
    assert all(e.condition == stmt.condition for e in g.edges)
    assert [stmt.condition.operator.value, stmt.condition.right.operator.value] == ["||", "&&"]
    assert stmt.condition.right.right.left.operator.value == "/"
    blocks = {b.block_id: b.instructions for b in g.blocks}
    targets = successors(g, g.entry_block_id)
    assert blocks[targets[EdgeType.TRUE]] == stmt.then_block.statements
    assert blocks[targets[EdgeType.FALSE]] == (fallback,)
    expr = blocks[targets[EdgeType.TRUE]][0].value
    assert (expr.condition.name, expr.when_true.name, expr.when_false.operator.value) == ("b", "x", "%")


def path_events(graph):
    """Compare instructions and signed guards independently of block boundaries."""
    blocks = {b.block_id: b for b in graph.blocks}

    def shape(value):
        if isinstance(value, dict):
            return tuple((k, shape(v)) for k, v in value.items() if k not in ("line", "column", "symbol_id"))
        return value

    def walk(key, prefix):
        events = prefix + tuple(shape(n.to_dict()) for n in blocks[key].instructions)
        if key in graph.exit_block_ids:
            yield events
        for edge in graph.edges:
            if edge.source_block_id == key:
                guard = ((edge.edge_type.value, shape(edge.condition.to_dict())),) if edge.condition else ()
                yield from walk(edge.target_block_id, events + guard)

    return set(walk(graph.entry_block_id, ()))


@pytest.mark.parametrize(("fixture", "source"), [
    ("pair1_equiv_v1", "int max(int a,int b){if(a>b){return a;}else{return b;}}"),
    ("pair1_equiv_v2", "int max(int a,int b){if(b>=a){return b;}else{return a;}}"),
    ("pair2_bug_v1", "boolean isAdult(int age){return age>=18;}"),
    ("pair2_bug_v2", "boolean isAdult(int age){return age>18;}"),
    ("pair3_nested_v1", """int adjust(int n,boolean bump){int x=n; if(n>0){
        if(bump){x=n+1;}else{x=n-1;}}else{x=0;}return x;}"""),
    ("pair3_nested_v2", """int adjust(int n,boolean bump){int x=0; if(n>0){
        x=n; if(bump){x=x+1;}else{x=x-1;}}return x;}"""),
])
def test_mock_paths(fixture, source):
    _, (graph,) = compile_graphs(source)
    payload = (Path(__file__).parents[1] / "mocks" / f"{fixture}.json").read_text()
    mock = ControlFlowGraph.from_json(payload)
    assert (graph.function_name, graph.return_type) == (mock.function_name, mock.return_type)
    assert path_events(graph) == path_events(mock)


def test_dot_connections_labels_and_escaping(monkeypatch):
    result, (graph,) = compile_graphs("int f(int x){if(x<0){return -x;}else{return x;}}")
    monkeypatch.setenv("PATH", "")
    source = cfg_to_dot(graph)
    assert "n0 -> n1 [label=\"TRUE (x < 0)\"]" in source
    assert "n0 -> n2 [label=\"FALSE (x < 0)\"]" in source
    assert "b0\nentrada" in source
    assert "b1\nsalida\nreturn (-x);" in source and "b2\nsalida\nreturn x;" in source
    tree = ast_to_dot(result.program)
    assert 'n0 -> n1 [label="functions[0]"]' in tree
    assert "ProgramNode" in tree and "operator = <" in tree and "label=then_block" in tree
    assert "label=else_block" in tree and "label=condition" in tree
    hostile = replace(result.program.functions[0], name='a"b\\N')
    assert r'a\"b\\N' in ast_to_dot(hostile)
    assert r'a\"b\\N' in cfg_to_dot(replace(graph, function_name=hostile.name))
