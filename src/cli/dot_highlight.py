"""CFG Graphviz DOT rendering with optional execution path highlighting."""

from __future__ import annotations

from graphviz import Digraph, escape

from src.contracts import ast_nodes as ast
from src.contracts.cfg_models import ControlFlowGraph


def _scalar(value: object) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    return str(value)


def _format_expr(node: ast.ExprNode) -> str:
    if isinstance(node, ast.LiteralNode):
        return _scalar(node.value)
    if isinstance(node, ast.VarRefNode):
        return node.name
    if isinstance(node, ast.UnaryExprNode):
        return f"({node.operator.value}{_format_expr(node.operand)})"
    if isinstance(node, ast.BinaryExprNode):
        return f"({_format_expr(node.left)} {node.operator.value} {_format_expr(node.right)})"
    if isinstance(node, ast.ConditionalExprNode):
        return (
            f"({_format_expr(node.condition)} ? "
            f"{_format_expr(node.when_true)} : {_format_expr(node.when_false)})"
        )
    return type(node).__name__


def _format_instruction(node: ast.ASTNode) -> str:
    if isinstance(node, ast.VarDeclNode):
        init = f" = {_format_expr(node.initializer)}" if node.initializer is not None else ""
        return f"{node.value_type.value} {node.name}{init};"
    if isinstance(node, ast.AssignStmtNode):
        return f"{node.target.name} = {_format_expr(node.value)};"
    if isinstance(node, ast.ReturnStmtNode):
        return f"return {_format_expr(node.value)};"
    return type(node).__name__


def render_highlighted_cfg_dot(
    graph: ControlFlowGraph,
    highlighted_blocks: tuple[str, ...],
    *,
    accent_fill: str = "#FDE2E1",
    accent_border: str = "#D93025",
    accent_font: str = "#A50E0E",
) -> str:
    """Render a CFG in DOT format highlighting ``highlighted_blocks`` and their edges."""
    dot = Digraph("CFG")
    dot.attr(label=escape(graph.function_name))
    keys = {block.block_id: f"n{i}" for i, block in enumerate(graph.blocks)}
    exits = set(graph.exit_block_ids)
    visited = set(highlighted_blocks)
    traversed_edges = set(zip(highlighted_blocks, highlighted_blocks[1:]))

    for block in graph.blocks:
        label = [block.block_id]
        if block.block_id == graph.entry_block_id:
            label.append("entrada")
        if block.block_id in exits:
            label.append("salida")
        label.extend(_format_instruction(node) for node in block.instructions)
        if block.block_id in visited:
            dot.node(
                keys[block.block_id],
                escape("\n".join(label)),
                shape="box",
                style="filled",
                fillcolor=accent_fill,
                color=accent_border,
                fontcolor=accent_font,
                penwidth="2.2",
            )
        else:
            dot.node(
                keys[block.block_id],
                escape("\n".join(label)),
                shape="box",
                style="filled",
                fillcolor="#F8F9FA",
                color="#9AA0A6",
            )

    for edge in graph.edges:
        label = edge.edge_type.value
        if edge.condition is not None:
            label += " " + _format_expr(edge.condition)
        pair = (edge.source_block_id, edge.target_block_id)
        if pair in traversed_edges:
            dot.edge(
                keys[edge.source_block_id],
                keys[edge.target_block_id],
                label=escape(label),
                color=accent_border,
                fontcolor=accent_font,
                penwidth="2.2",
            )
        else:
            dot.edge(
                keys[edge.source_block_id],
                keys[edge.target_block_id],
                label=escape(label),
                color="#9AA0A6",
                fontcolor="#5F6368",
            )

    return dot.source
