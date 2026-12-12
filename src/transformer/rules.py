"""Cada variante reemplaza una sola ocurrencia y comparte los subárboles intactos."""

from dataclasses import replace

from src.contracts import ast_nodes as ast


def _returned_bool(block):
    match block:
        case ast.BlockNode(statements=(ast.ReturnStmtNode(value=ast.LiteralNode(value=value)),)):
            if type(value) is bool:
                return value
    return None


def variants(node):
    """Produce (regla, if original, instrucción modificada) en preorden."""
    if isinstance(node, ast.BlockNode):
        for index, stmt in enumerate(node.statements):
            for rule, site, replacement in variants(stmt):
                stmts = node.statements[:index] + (replacement,) + node.statements[index + 1:]
                yield rule, site, replace(node, statements=stmts)
    elif isinstance(node, ast.WhileStmtNode):
        for rule, site, body in variants(node.body):
            yield rule, site, replace(node, body=body)
    elif isinstance(node, ast.IfStmtNode):
        direct = _returned_bool(node.then_block)
        inverse = _returned_bool(node.else_block)
        if direct is not None and inverse is not None and direct != inverse:
            value = node.condition
            if not direct:
                value = ast.UnaryExprNode(node.line, node.column, ast.UnaryOp.NOT, value)
            yield "boolean-return", node, ast.ReturnStmtNode(node.line, node.column, value)

        match node:
            case ast.IfStmtNode(else_block=None, then_block=ast.BlockNode(
                statements=(ast.IfStmtNode(else_block=None) as inner,)
            )):
                guard = ast.BinaryExprNode(node.line, node.column, ast.BinaryOp.AND,
                                           node.condition, inner.condition)
                yield "merge-nested-if", node, replace(node, condition=guard, then_block=inner.then_block)

        for rule, site, block in variants(node.then_block):
            yield rule, site, replace(node, then_block=block)
        if node.else_block is not None:
            for rule, site, block in variants(node.else_block):
                yield rule, site, replace(node, else_block=block)
