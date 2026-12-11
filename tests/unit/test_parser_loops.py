import pytest

from src.contracts import ast_nodes as ast
from src.parser import Diagnostic, parse


def program(source):
    tree = parse(source)
    assert isinstance(tree, ast.ProgramNode), tree
    return tree


def test_while_true_with_empty_body():
    tree = program("int f(){ while(true) {} }")
    loop, = tree.functions[0].body.statements
    assert isinstance(loop, ast.WhileStmtNode)
    assert isinstance(loop.condition, ast.LiteralNode)
    assert loop.condition.value is True
    assert isinstance(loop.body, ast.BlockNode)
    assert loop.body.statements == ()


def test_for_without_clauses_with_empty_body():
    tree = program("int f(){for(;;){} }")
    outer, = tree.functions[0].body.statements
    assert isinstance(outer, ast.BlockNode)
    loop, = outer.statements
    assert isinstance(loop, ast.WhileStmtNode)
    assert isinstance(loop.condition, ast.LiteralNode)
    assert loop.condition.value is True
    assert isinstance(loop.body, ast.BlockNode)
    original_body, = loop.body.statements
    assert isinstance(original_body, ast.BlockNode)
    assert original_body.statements == ()


def test_for_declaration_keeps_body_and_update_in_separate_scopes():
    tree = program("""int f() {
  for (int i = 0;
       i < 3;
       i = i + 1) {
    int local = i;
    return local;
  }
  return 0;
}""")
    outer, after_loop = tree.functions[0].body.statements
    assert isinstance(outer, ast.BlockNode)
    assert (outer.line, outer.column) == (2, 2)
    assert after_loop == ast.ReturnStmtNode(8, 2, ast.LiteralNode(8, 9, 0))

    initializer, loop = outer.statements
    assert initializer == ast.VarDeclNode(2, 7, "i", ast.ValueType.INT, ast.LiteralNode(2, 15, 0))
    assert isinstance(loop, ast.WhileStmtNode)
    assert (loop.line, loop.column) == (2, 2)
    assert loop.condition == ast.BinaryExprNode(
        3, 7, ast.BinaryOp.LESS, ast.VarRefNode(3, 7, "i"), ast.LiteralNode(3, 11, 3)
    )

    body, update = loop.body.statements
    assert (loop.body.line, loop.body.column) == (4, 18)
    assert isinstance(body, ast.BlockNode)
    assert (body.line, body.column) == (4, 18)
    assert body.statements == (
        ast.VarDeclNode(5, 4, "local", ast.ValueType.INT, ast.VarRefNode(5, 16, "i")),
        ast.ReturnStmtNode(6, 4, ast.VarRefNode(6, 11, "local")),
    )
    assert update == ast.AssignStmtNode(
        4, 7, ast.VarRefNode(4, 7, "i"),
        ast.BinaryExprNode(4, 11, ast.BinaryOp.ADD, ast.VarRefNode(4, 11, "i"), ast.LiteralNode(4, 15, 1)),
    )
    assert ast.ProgramNode.from_json(tree.to_json()) == tree


@pytest.mark.parametrize("init", ["", "i = 0"])
@pytest.mark.parametrize("guard", ["", "false"])
@pytest.mark.parametrize("update", ["", "i = 1"])
def test_optional_for_clauses_and_empty_body(init, guard, update):
    tree = program(f"int f(int i) {{ for ({init};{guard};{update}) {{}} return i; }}")
    outer, _ = tree.functions[0].body.statements
    assert isinstance(outer, ast.BlockNode)
    if init:
        initializer, loop = outer.statements
        assert isinstance(initializer, ast.AssignStmtNode)
        assert (initializer.target.name, initializer.value.value) == ("i", 0)
    else:
        loop, = outer.statements

    assert isinstance(loop, ast.WhileStmtNode)
    assert isinstance(loop.condition, ast.LiteralNode)
    assert loop.condition.value is (not guard)
    if update:
        body, assignment = loop.body.statements
        assert isinstance(assignment, ast.AssignStmtNode)
        assert (assignment.target.name, assignment.value.value) == ("i", 1)
    else:
        body, = loop.body.statements
    assert isinstance(body, ast.BlockNode)
    assert body.statements == ()


def test_omitted_guard_is_located_at_second_semicolon():
    tree = program("""int f() {
  for (;
       ;
      ) {}
}""")
    outer, = tree.functions[0].body.statements
    loop, = outer.statements
    assert loop.condition == ast.LiteralNode(3, 7, True)


def test_while_and_for_can_nest_in_both_directions():
    tree = program("""int f(boolean keepGoing) {
  while (keepGoing) {
    for (;;) {
      while (false) {}
    }
  }
  return 0;
}""")
    loop, _ = tree.functions[0].body.statements
    assert isinstance(loop, ast.WhileStmtNode)
    assert (loop.line, loop.column) == (2, 2)
    assert loop.condition == ast.VarRefNode(2, 9, "keepGoing")
    assert (loop.body.line, loop.body.column) == (2, 20)

    outer, = loop.body.statements
    assert isinstance(outer, ast.BlockNode)
    normalized, = outer.statements
    assert isinstance(normalized, ast.WhileStmtNode)
    body, = normalized.body.statements
    assert isinstance(body, ast.BlockNode)
    inner, = body.statements
    assert isinstance(inner, ast.WhileStmtNode)
    assert inner.condition == ast.LiteralNode(4, 13, False)
    assert inner.body == ast.BlockNode(4, 20, ())


@pytest.mark.parametrize("statement", [
    "while (true) { break; }",
    "for (;;) { continue; }",
    "for (i = 0; i < 2; i++) {}",
    "for (i = 0; i < 2; --i) {}",
    "while (true) { i = ++i; }",
    "while (true) { i = i--; }",
    "while (true) i = 0;",
    "for (;;) return i;",
    "while () {}",
    "for (;; int j = 0) {}",
])
def test_rejects_unsupported_loop_syntax(statement):
    diagnostics = parse(f"int f(int i) {{ {statement} return i; }}")
    assert isinstance(diagnostics, tuple) and diagnostics
    assert all(isinstance(error, Diagnostic) and error.phase == "syntax" for error in diagnostics)
