import pytest

from src.contracts.ast_nodes import ProgramNode
from src.contracts.symbol_table import SymbolKind, SymbolTable
from src.parser import parse
from src.semantics import SemanticResult, analyze


def parsed(source):
    tree = parse(source)
    assert isinstance(tree, ProgramNode), tree
    return tree


def test_resolved_unit_round_trip_and_sibling_identity():
    source = """int f(boolean b, int a) {
  int x;
  if (b) { int y = a; x = y; }
  else { int y = 2; x = y; }
  return x;
}
int g(int x) { return x; }"""
    original = parsed(source)
    before = original.to_json()
    result = analyze(original)
    assert isinstance(result, SemanticResult), result
    assert result.program is not original
    assert original.to_json() == before

    program = ProgramNode.from_json(result.program.to_json())
    table = SymbolTable.from_json(result.symbol_table.to_json())
    assert (program, table) == (result.program, result.symbol_table)
    repeated = analyze(parsed(source))
    assert repeated.program.to_json() == program.to_json()
    assert repeated.symbol_table.to_json() == table.to_json()

    f, g = program.functions
    b, a = f.parameters
    x, branch, returned = f.body.statements
    assert [s.name for s in table.symbols] == ["f", "b", "a", "x", "y", "y", "g", "x"]
    assert [s.kind for s in table.symbols] == [
        SymbolKind.FUNCTION, SymbolKind.PARAMETER, SymbolKind.PARAMETER, SymbolKind.LOCAL,
        SymbolKind.LOCAL, SymbolKind.LOCAL, SymbolKind.FUNCTION, SymbolKind.PARAMETER,
    ]
    symbols = {s.symbol_id: s for s in table.symbols}
    assert branch.condition.symbol_id == b.symbol_id
    assert branch.then_block.statements[0].initializer.symbol_id == a.symbol_id
    assert returned.value.symbol_id == x.symbol_id != g.parameters[0].symbol_id
    assert g.body.statements[0].value.symbol_id == g.parameters[0].symbol_id
    parents = {s.scope_id: s.parent_scope_id for s in table.scopes}
    sibling_scopes = []
    for lineno, block in enumerate((branch.then_block, branch.else_block), 3):
        y, assign = block.statements
        assert assign.value.symbol_id == y.symbol_id
        assert assign.target.symbol_id == x.symbol_id
        symbol = symbols[y.symbol_id]
        assert (symbol.line, symbol.column) == (lineno, y.column) == (y.line, y.column)
        sibling_scopes.append(symbol.scope_id)
        assert parents[symbol.scope_id] == symbols[x.symbol_id].scope_id
    assert sibling_scopes[0] != sibling_scopes[1]
    assert branch.then_block.statements[0].symbol_id != branch.else_block.statements[0].symbol_id


@pytest.mark.parametrize("body", [
    "{ x = 1; } return x;",
    "if (b) { return 1; } else { x = 2; } return x;",
    "if (b) { x = 2; } else { return 1; } return x;",
    "if (b) { return 1; } else if (!b) { return 2; } else { return 3; }",
    "return b ? 1 / 0 : 3 % 0;",
])
def test_normal_paths(body):
    assert isinstance(analyze(parsed("int f(boolean b) { int x; " + body + "}")), SemanticResult)


@pytest.mark.parametrize("source", [
    "int f(){int x; if(true){x=1;} return x;}",
    "boolean f(){boolean x; return false && x;}",
    "boolean f(){boolean x; return true || x;}",
    "int f(){int x; if(false){return x;} else {x=1;} return x;}",
    "int f(){if(!false){return 1;}}",
    "boolean f(boolean b){boolean x; return (b && false) ? x : true;}",
    "boolean f(){boolean x; return (true ? false : x) && x;}",
    "int f(){int x; if(-7 / 3 == -2 && -7 % 3 == -1){x=1;} return x;}",
])
def test_constant_paths(source):
    result = analyze(parsed(source))
    assert isinstance(result, SemanticResult), result


def test_skipped_read_keeps_declaration_identity():
    result = analyze(parsed("boolean f(){boolean x; return false && x;}"))
    declaration, returned = result.program.functions[0].body.statements
    assert returned.value.right.symbol_id == declaration.symbol_id is not None


@pytest.mark.parametrize(("source", "cause"), [
    ("int f(){return 1;} boolean f(){return true;}", "duplicada"),
    ("int f(int a, int a){return a;}", "Redeclaración"),
    ("int f(int a){{ int a; } return a;}", "Redeclaración"),
    ("int f(){int a; { int a; } return 0;}", "Redeclaración"),
    ("int f(){return a; int a = 1;}", "sin declarar"),
    ("int f(){a = 1; int a; return 0;}", "sin declarar"),
    ("int f(){{int a = 1;} return a;}", "fuera de alcance"),
    ("int f(){return f;}", "sin declarar"),
    ("int f(){int a = a; return a;}", "sin inicialización"),
    ("int f(){int a; a = a; return a;}", "sin inicialización"),
    ("int f(boolean b){int a; if(b){a = 1;} return a;}", "sin inicialización"),
    ("int f(){int x; if(false){x=1;} return x;}", "sin inicialización"),
    ("boolean f(){return false && 1;}", "Operador && requiere boolean"),
    ("boolean f(){return false && nombreInexistente;}", "sin declarar: nombreInexistente"),
    ("int f(){if(false){return true;} return 1;}", "Retorno requiere int"),
    ("int f(boolean b){if(b){return 1;}}", "Falta un retorno"),
    ("int f(){}", "Falta un retorno"),
    ("int f(){boolean b = 1; return 0;}", "Inicializador"),
    ("int f(){int a; a = true; return 1;}", "Asignación"),
    ("int f(){return true;}", "Retorno"),
    ("int f(){if(1){return 1;} return 2;}", "Condición de if"),
    ("int f(){return 1 ? 1 : 0;}", "Condición del ternario"),
    ("boolean f(){return true ? true : 1;}", "Alternativa"),
    ("boolean f(){return true == 1;}", "Operador =="),
    ("int f(){return -false;}", "Operador -"),
    ("boolean f(){return !1;}", "Operador !"),
    ("boolean f(){return true || 1;}", "Operador ||"),
    ("boolean f(){return 0 && false;}", "Operador &&"),
    ("boolean f(){return true < 1;}", "Operador <"),
    ("int f(){return 2 * true;}", "Operador *"),
])
def test_invalid_program(source, cause):
    errors = analyze(parsed(source))
    assert isinstance(errors, tuple)
    assert any(cause in error.message for error in errors)
    assert all(e.phase == "semantic" and e.line >= 1 and e.column >= 0 for e in errors)


@pytest.mark.parametrize(("expression", "columns"), [
    ("x && y", [9, 14]), ("true ? x : y", [16]), ("false ? x : y", [21]),
    ("b ? x : y", [13, 17]), ("true && x", [17]), ("false || x", [18]),
])
def test_checks_each_read_at_its_source_position(expression, columns):
    errors = analyze(parsed("boolean f(boolean b){ boolean x; boolean y;\n  return " + expression + ";}"))
    assert [(e.line, e.column) for e in errors] == [(2, c) for c in columns]
    assert all("sin inicialización" in e.message for e in errors)
