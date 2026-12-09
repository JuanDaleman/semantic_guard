import pytest

from src.contracts import ast_nodes as ast
from src.parser import Diagnostic, parse


def program(source):
    tree = parse(source)
    assert isinstance(tree, ast.ProgramNode), tree
    return tree


def expression(source):
    return program(f"int f() {{ return {source}; }}").functions[0].body.statements[0].value


def shape(node):
    if isinstance(node, ast.BinaryExprNode):
        return node.operator.value, shape(node.left), shape(node.right)
    if isinstance(node, ast.ConditionalExprNode):
        return "?:", shape(node.condition), shape(node.when_true), shape(node.when_false)
    if isinstance(node, ast.UnaryExprNode):
        return node.operator.value, shape(node.operand)
    if isinstance(node, ast.VarRefNode):
        assert node.symbol_id is None
        return node.name
    return node.value


@pytest.mark.parametrize(("source", "expected"), [
    ("a + b * 2", ("+", "a", ("*", "b", 2))),
    ("(a + b) * 2", ("*", ("+", "a", "b"), 2)),
    ("a - b - c", ("-", ("-", "a", "b"), "c")),
    ("a ? b ? c : d : e ? f : g", ("?:", "a", ("?:", "b", "c", "d"), ("?:", "e", "f", "g"))),
    ("a || b && c", ("||", "a", ("&&", "b", "c"))),
    ("a && b / c != 0", ("&&", "a", ("!=", ("/", "b", "c"), 0))),
    ("- -x", ("-", ("-", "x"))),
    ("-2147483648", ("-", 2147483648)),
    ("2147483647", 2147483647),
])
def test_expression_structure(source, expected):
    assert shape(expression(source)) == expected


def test_methods_statements_coordinates_and_round_trip():
    tree = program("""/* header
*/int empty() {}
boolean f(int a, boolean b) {
  int x;
  { int y = a; x = y; }
  if (b) { if (true) { return false; } }
  else if (!b) { return true; } else { return false; }
  return b;
} // eof""")
    empty, f = tree.functions
    assert (empty.name, empty.line, empty.column, empty.parameters) == ("empty", 2, 2, ())
    assert empty.body.statements == ()
    assert f.return_type is ast.ValueType.BOOLEAN
    assert f.parameters == (ast.ParamNode(3, 10, "a", ast.ValueType.INT),
                            ast.ParamNode(3, 17, "b", ast.ValueType.BOOLEAN))
    x, block, branch, ret = f.body.statements
    assert x == ast.VarDeclNode(4, 2, "x", ast.ValueType.INT)
    decl, assign = block.statements
    assert decl.initializer == ast.VarRefNode(5, 12, "a")
    assert assign.target == ast.VarRefNode(5, 15, "x")
    assert assign.value == ast.VarRefNode(5, 19, "y")
    assert isinstance(branch.then_block.statements[0], ast.IfStmtNode)
    nested, = branch.else_block.statements
    assert isinstance(nested, ast.IfStmtNode)
    assert nested.else_block.statements[0].value.value is False
    assert ret == ast.ReturnStmtNode(8, 2, ast.VarRefNode(8, 9, "b"))
    assert ast.ProgramNode.from_json(tree.to_json()) == tree


@pytest.mark.parametrize("source", [
    "", "int f() {} extra", "int while() {}", "int f(int[] a) {}",
    "int f(){ while(true) {} }", "int f(){for(;;){} }", "int f(){return a[0];}",
    "int f(){return g();}", "int f(){if(true) return 1;}",
    "int f(){if(true) {} else return 0;}",
    *[f"int f(){{return {e};}}" for e in (
        "2147483648", "-(2147483648)", "2147483649", "-2147483649",
        "9" * 5000, "--x", "a--b", "01",
    )],
])
def test_rejected_syntax(source):
    errors = parse(source)
    assert isinstance(errors, tuple) and errors
    assert all(isinstance(e, Diagnostic) and e.line >= 1 and e.column >= 0 for e in errors)


@pytest.mark.parametrize(("tail", "phase", "column"), [
    ("  @", "lexical", 2), (" /* unfinished**", "lexical", 1),
    ("  return", "syntax", 2),
])
@pytest.mark.parametrize("newline", ["\r", "\n", "\r\n"])
def test_diagnostic_location(tail, phase, column, newline):
    first = parse("int f() {}" + newline + tail)[0]
    assert (first.phase, first.line, first.column) == (phase, 2, column)


@pytest.mark.parametrize("newline", ["\r", "\n", "\r\n"])
def test_ast_location_after_newline(newline):
    tree = program("int f() { // comentario" + newline + "  return 1; }")
    statement, = tree.functions[0].body.statements
    assert statement == ast.ReturnStmtNode(2, 2, ast.LiteralNode(2, 9, 1))
