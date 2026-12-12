import pytest

from src.contracts.ast_nodes import ProgramNode, WhileStmtNode
from src.contracts.symbol_table import SymbolKind
from src.parser import parse
from src.semantics import SemanticResult, analyze


def analyze_source(source):
    program = parse(source)
    assert isinstance(program, ProgramNode), program
    return analyze(program)


def test_nested_loops_resolve_index_body_and_update_in_their_scopes():
    result = analyze_source("""int f(int limit) {
  int total = 0;
  for (int i = 0; i < limit; i = i + 1) {
    int j = i;
    while (j < limit) {
      total = total + i;
      j = j + 1;
    }
  }
  int i = total;
  return i;
}""")
    assert isinstance(result, SemanticResult), result
    function, = result.program.functions
    limit, = function.parameters
    total, normalized_for, later_index, returned = function.body.statements
    index, loop = normalized_for.statements
    original_body, update = loop.body.statements
    local, inner_loop = original_body.statements
    assert isinstance(loop, WhileStmtNode)
    assert isinstance(inner_loop, WhileStmtNode)
    assert loop.condition.left.symbol_id == index.symbol_id
    assert loop.condition.right.symbol_id == inner_loop.condition.right.symbol_id == limit.symbol_id
    assert update.target.symbol_id == update.value.left.symbol_id == index.symbol_id
    assert local.initializer.symbol_id == index.symbol_id
    assert inner_loop.condition.left.symbol_id == local.symbol_id
    add_to_total, increment = inner_loop.body.statements
    assert add_to_total.target.symbol_id == add_to_total.value.left.symbol_id == total.symbol_id
    assert add_to_total.value.right.symbol_id == index.symbol_id
    assert increment.target.symbol_id == increment.value.left.symbol_id == local.symbol_id
    assert later_index.initializer.symbol_id == total.symbol_id
    assert returned.value.symbol_id == later_index.symbol_id != index.symbol_id

    symbols = {symbol.symbol_id: symbol for symbol in result.symbol_table.symbols}
    parents = {scope.scope_id: scope.parent_scope_id for scope in result.symbol_table.scopes}
    index_symbol = symbols[index.symbol_id]
    local_symbol = symbols[local.symbol_id]
    assert (index_symbol.name, index_symbol.kind, index_symbol.line, index_symbol.column) == (
        "i", SymbolKind.LOCAL, 3, 7,
    )
    assert (local_symbol.name, local_symbol.kind, local_symbol.line, local_symbol.column) == (
        "j", SymbolKind.LOCAL, 4, 4,
    )
    assert parents[parents[local_symbol.scope_id]] == index_symbol.scope_id
    assert parents[index_symbol.scope_id] == symbols[total.symbol_id].scope_id
    assert symbols[later_index.symbol_id].scope_id == symbols[total.symbol_id].scope_id


@pytest.mark.parametrize("terminal", ["return 7;", "while (true) {}"])
def test_update_uses_only_paths_that_continue_after_the_body(terminal):
    result = analyze_source("""int f(boolean b) {
  int x;
  for (int i = 0; i < 1; i = x) {
    if (b) { x = 1; } else { """ + terminal + """ }
  }
  return 0;
}""")
    assert isinstance(result, SemanticResult), result
    local, normalized_for, _ = result.program.functions[0].body.statements
    index, loop = normalized_for.statements
    original_body, update = loop.body.statements
    branch, = original_body.statements
    assignment, = branch.then_block.statements
    assert assignment.target.symbol_id == update.value.symbol_id == local.symbol_id
    assert update.target.symbol_id == index.symbol_id


def test_return_in_body_skips_update_and_keeps_return_reference():
    result = analyze_source("""int f() {
  int x;
  for (int i = 0; ; i = x) { return i; }
}""")
    assert isinstance(result, SemanticResult), result
    local, normalized_for = result.program.functions[0].body.statements
    index, loop = normalized_for.statements
    original_body, update = loop.body.statements
    returned, = original_body.statements
    assert returned.value.symbol_id == update.target.symbol_id == index.symbol_id
    assert update.value.symbol_id == local.symbol_id


@pytest.mark.parametrize("source", [
    "int f(){while(true){}}",
    "int f(){for(;;){}}",
])
def test_constant_true_loop_can_end_function_without_return(source):
    result = analyze_source(source)
    assert isinstance(result, SemanticResult), result
    loop, = result.program.functions[0].body.statements
    if not isinstance(loop, WhileStmtNode):
        loop, = loop.statements
    assert loop.condition.value is True


def test_constant_false_guard_preserves_short_circuit_and_normal_exit():
    result = analyze_source("""int f(int a) {
  boolean b;
  int x;
  while (false && b) { return x; }
  return a;
}""")
    assert isinstance(result, SemanticResult), result
    function, = result.program.functions
    parameter, = function.parameters
    flag, local, loop, returned = function.body.statements
    body_return, = loop.body.statements
    assert loop.condition.right.symbol_id == flag.symbol_id
    assert body_return.value.symbol_id == local.symbol_id
    assert returned.value.symbol_id == parameter.symbol_id


@pytest.mark.parametrize(("source", "line", "column", "message"), [
    ("int f(){\n  while (1) {}\n  return 0;\n}", 2, 9, "Condición de while requiere boolean"),
    ("int f(){\n  for (int i = 0; i; i = 1) {}\n  return 0;\n}",
     2, 18, "Condición de while requiere boolean"),
    ("int f(){\n  for (int i = 0; i < 1; i = 1) {}\n  return i;\n}",
     3, 9, "Variable fuera de alcance o sin declarar: i"),
    ("int f(){\n  for (int i = 0; i < 1; i = x) { int x = 1; }\n  return 0;\n}",
     2, 29, "Variable fuera de alcance o sin declarar: x"),
    ("int f(boolean b){\n  int x;\n  while (b) { x = 1; }\n  return x;\n}",
     4, 9, "Lectura de x sin inicialización definida"),
    ("int f(){\n  int x;\n  while (true) { int y = x; x = 1; }\n}",
     3, 25, "Lectura de x sin inicialización definida"),
    ("int f(){\n  boolean b;\n  while (b) { b = true; }\n  return 0;\n}",
     3, 9, "Lectura de b sin inicialización definida"),
    ("int f(boolean b){\n  int x;\n  for (int i = 0; i < 1; i = x) { if (b) { x = 1; } }\n"
     "  return 0;\n}", 3, 29, "Lectura de x sin inicialización definida"),
    ("int f(){while(false){}}", 1, 0, "Falta un retorno"),
    ("int f(boolean b){while(b){return 1;}}", 1, 0, "Falta un retorno"),
    ("int f(){\n  while (false) { return true; }\n  return 0;\n}",
     2, 25, "Retorno requiere int"),
    ("int f(){\n  for (int i = 0; ; i = true) { return 0; }\n}",
     2, 24, "Asignación a i requiere int"),
    ("int f(){\n  while (false && missing) {}\n  return 0;\n}",
     2, 18, "Variable fuera de alcance o sin declarar: missing"),
])
def test_invalid_loops_keep_semantic_diagnostic_positions(source, line, column, message):
    errors = analyze_source(source)
    assert isinstance(errors, tuple)
    error, = errors
    assert (error.phase, error.line, error.column) == ("semantic", line, column)
    assert message in error.message
