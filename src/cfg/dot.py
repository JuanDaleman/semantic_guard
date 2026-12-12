"""Exportación a texto DOT. Solo el renderizado requiere el ejecutable dot."""

from dataclasses import fields
from enum import Enum
from itertools import count

from graphviz import Digraph, escape

from src.contracts import ast_nodes as ast
from src.contracts.cfg_models import ControlFlowGraph, ControlFlowGraphV2


def _scalar(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


def ast_to_dot(root: ast.ASTNode) -> str:
    """Devuelve DOT con un nodo por aparición y el campo de cada relación."""
    dot = Digraph("AST")
    ids = count()

    def visit(node):
        key = f"n{next(ids)}"
        label = [type(node).__name__, f"({node.line}, {node.column})"]
        children = []
        for field in fields(node):
            value = getattr(node, field.name)
            if isinstance(value, ast.ASTNode):
                children.append((field.name, value))
            elif isinstance(value, tuple):
                children.extend((f"{field.name}[{i}]", child) for i, child in enumerate(value))
            elif value is not None and field.name not in ("line", "column"):
                label.append(f"{field.name} = {_scalar(value)}")
        dot.node(key, escape("\n".join(label)))
        for role, child in children:
            dot.edge(key, visit(child), label=escape(role))
        return key

    visit(root)
    return dot.source


def _expr(node):
    if isinstance(node, ast.LiteralNode):
        return _scalar(node.value)
    if isinstance(node, ast.VarRefNode):
        return node.name
    if isinstance(node, ast.UnaryExprNode):
        return f"({node.operator.value}{_expr(node.operand)})"
    if isinstance(node, ast.BinaryExprNode):
        return f"({_expr(node.left)} {node.operator.value} {_expr(node.right)})"
    if isinstance(node, ast.ConditionalExprNode):
        return f"({_expr(node.condition)} ? {_expr(node.when_true)} : {_expr(node.when_false)})"
    raise TypeError(type(node).__name__)


def _instruction(node):
    if isinstance(node, ast.VarDeclNode):
        init = f" = {_expr(node.initializer)}" if node.initializer is not None else ""
        return f"{node.value_type.value} {node.name}{init};"
    if isinstance(node, ast.AssignStmtNode):
        return f"{node.target.name} = {_expr(node.value)};"
    return f"return {_expr(node.value)};"


def cfg_to_dot(graph: ControlFlowGraph) -> str:
    """Devuelve DOT con instrucciones, decisiones, salidas y ciclos estructurados."""
    dot = Digraph("CFG")
    dot.attr(label=escape(graph.function_name))
    # Los IDs del contrato son opacos. Un ':' en un ID DOT denotaría un puerto.
    keys = {block.block_id: f"n{i}" for i, block in enumerate(graph.blocks)}
    exits = set(graph.exit_block_ids)
    headers = {}
    unreachable = set()
    if isinstance(graph, ControlFlowGraphV2):
        headers = {loop.header_id: loop for loop in graph.loops}
        unreachable = set(graph.unreachable_block_ids)
    members = {header: set(loop.member_block_ids) for header, loop in headers.items()}
    for block in graph.blocks:
        label = [block.block_id]
        if block.block_id == graph.entry_block_id:
            label.append("entrada")
        if block.block_id in exits:
            label.append("salida")
        loop = headers.get(block.block_id)
        attrs = {"shape": "box"}
        if loop is not None:
            label.append(f"cabecera {loop.loop_id}")
            attrs["shape"] = "diamond"
        if block.block_id in unreachable:
            label.append("inalcanzable")
            attrs["style"] = "dashed"
        label.extend(_instruction(node) for node in block.instructions)
        dot.node(keys[block.block_id], escape("\n".join(label)), **attrs)
    for edge in graph.edges:
        label = edge.edge_type.value
        if edge.condition is not None:
            label += " " + _expr(edge.condition)
        attrs = {}
        if edge.source_block_id in members.get(edge.target_block_id, ()):
            label += " (regreso)"
            attrs = {"style": "dashed", "constraint": "false"}
        dot.edge(keys[edge.source_block_id], keys[edge.target_block_id], label=escape(label), **attrs)
    return dot.source
