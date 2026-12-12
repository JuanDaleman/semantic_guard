"""Generación de métodos MiniJava-SG a partir del AST normalizado."""

from src.contracts import ast_nodes as ast


_PRECEDENCE = {
    "||": 2, "&&": 3, "==": 4, "!=": 4,
    "<": 5, "<=": 5, ">": 5, ">=": 5,
    "+": 6, "-": 6, "*": 7, "/": 7, "%": 7,
}


def _expr(node, minimum=1):
    if isinstance(node, ast.VarRefNode):
        return node.name
    if isinstance(node, ast.LiteralNode):
        return str(node.value).lower()
    if isinstance(node, ast.BinaryExprNode):
        op = node.operator.value
        level = _PRECEDENCE[op]
        text = f"{_expr(node.left, level)} {op} {_expr(node.right, level + 1)}"
    elif isinstance(node, ast.ConditionalExprNode):
        level = 1
        text = f"{_expr(node.condition, 2)} ? {_expr(node.when_true)} : {_expr(node.when_false)}"
    elif isinstance(node, ast.UnaryExprNode):
        level = 8
        operand = _expr(node.operand, level)
        if node.operator is ast.UnaryOp.NEGATE and operand.startswith("-"):
            operand = f"({operand})"
        text = node.operator.value + operand
    else:
        raise TypeError(f"Expresión fuera de Fase 1: {type(node).__name__}")
    return f"({text})" if level < minimum else text


def _block(block, depth):
    indent = "    " * depth
    lines = ["{"]
    for statement in block.statements:
        lines.append(indent + "    " + _statement(statement, depth + 1))
    lines.append(indent + "}")
    return "\n".join(lines)


def _statement(node, depth):
    if isinstance(node, ast.BlockNode):
        return _block(node, depth)
    if isinstance(node, ast.VarDeclNode):
        init = "" if node.initializer is None else " = " + _expr(node.initializer)
        return f"{node.value_type.value} {node.name}{init};"
    if isinstance(node, ast.AssignStmtNode):
        return f"{node.target.name} = {_expr(node.value)};"
    if isinstance(node, ast.ReturnStmtNode):
        return f"return {_expr(node.value)};"
    if isinstance(node, ast.WhileStmtNode):
        return f"while ({_expr(node.condition)}) {_block(node.body, depth)}"
    if isinstance(node, ast.IfStmtNode):
        text = f"if ({_expr(node.condition)}) {_block(node.then_block, depth)}"
        if node.else_block is not None:
            text += " else " + _block(node.else_block, depth)
        return text
    raise TypeError(f"Instrucción no admitida: {type(node).__name__}")


def generate_source(node: ast.ProgramNode | ast.FunctionDeclNode) -> str:
    """Regenera una unidad o un método completo producido por el frontend."""
    if isinstance(node, ast.ProgramNode):
        return "\n\n".join(generate_source(fn) for fn in node.functions)
    params = ", ".join(f"{p.value_type.value} {p.name}" for p in node.parameters)
    return f"{node.return_type.value} {node.name}({params}) {_block(node.body, 0)}"
