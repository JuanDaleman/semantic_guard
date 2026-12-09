"""Versioned, self-contained CFG exchange format from Block A to Block B."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, fields
from enum import Enum

from ._json import JsonModel
from .ast_nodes import (
    AssignStmtNode,
    ASTNode,
    ExprNode,
    ParamNode,
    ReturnStmtNode,
    ValueType,
    VarDeclNode,
    VarRefNode,
)
from .symbol_table import SymbolKind, SymbolTable


class EdgeType(str, Enum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNCONDITIONAL = "UNCONDITIONAL"


@dataclass(frozen=True)
class BasicBlock(JsonModel):
    block_id: str
    instructions: tuple[VarDeclNode | AssignStmtNode | ReturnStmtNode, ...]

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.block_id:
            raise ValueError("Block identity must be nonempty")
        if any(isinstance(node, ReturnStmtNode) for node in self.instructions[:-1]):
            raise ValueError("A return must be the final instruction in its block")


@dataclass(frozen=True)
class CFGEdge(JsonModel):
    source_block_id: str
    target_block_id: str
    edge_type: EdgeType
    condition: ExprNode | None = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if (self.edge_type is EdgeType.UNCONDITIONAL) != (self.condition is None):
            raise ValueError("Only conditional edges carry a condition")


@dataclass(frozen=True)
class ControlFlowGraph(JsonModel):
    function_name: str
    return_type: ValueType
    parameters: tuple[ParamNode, ...]
    entry_block_id: str
    exit_block_ids: tuple[str, ...]
    blocks: tuple[BasicBlock, ...]
    edges: tuple[CFGEdge, ...]
    symbol_table: SymbolTable
    schema_version: int = 1

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.schema_version != 1:
            raise ValueError(f"Unsupported CFG schema version: {self.schema_version}")
        if not self.function_name:
            raise ValueError("Function name must be nonempty")
        block_ids = {block.block_id for block in self.blocks}
        if len(block_ids) != len(self.blocks) or self.entry_block_id not in block_ids:
            raise ValueError("Block IDs must be unique and the entry block must exist")
        exits = set(self.exit_block_ids)
        if len(exits) != len(self.exit_block_ids) or not exits <= block_ids:
            raise ValueError("Exit IDs must be unique and name existing blocks")

        outgoing: dict[str, list[CFGEdge]] = defaultdict(list)
        for edge in self.edges:
            if {edge.source_block_id, edge.target_block_id} - block_ids:
                raise ValueError("Edges must connect existing blocks")
            outgoing[edge.source_block_id].append(edge)
        for block in self.blocks:
            last = block.instructions[-1] if block.instructions else None
            branches = outgoing[block.block_id]
            is_exit = block.block_id in exits
            if is_exit != isinstance(last, ReturnStmtNode):
                raise ValueError("Exit IDs must match the blocks ending with returns")
            if is_exit:
                if branches:
                    raise ValueError("An exit block cannot have outgoing edges")
            elif len(branches) == 1 and branches[0].edge_type is EdgeType.UNCONDITIONAL:
                continue
            elif (
                len(branches) != 2
                or {edge.edge_type for edge in branches} != {EdgeType.TRUE, EdgeType.FALSE}
                or _condition_json(branches[0]) != _condition_json(branches[1])
            ):
                raise ValueError("A non-exit needs one jump or a TRUE/FALSE pair with a shared condition")

        self._validate_symbols()

    def _validate_symbols(self) -> None:
        symbols = {symbol.symbol_id: symbol for symbol in self.symbol_table.symbols}
        parameters = {symbol.symbol_id for symbol in symbols.values() if symbol.kind is SymbolKind.PARAMETER}
        parameter_ids = {param.symbol_id for param in self.parameters}
        if parameters != parameter_ids or len(parameter_ids) != len(self.parameters):
            raise ValueError("CFG parameters must match distinct parameter symbols")

        declarations: set[str] = set()
        roots = (
            *self.parameters,
            *(node for block in self.blocks for node in block.instructions),
            *(edge.condition for edge in self.edges if edge.condition is not None),
        )
        for root in roots:
            for node in _bindings(root):
                symbol = symbols.get(node.symbol_id)
                if symbol is None or symbol.name != node.name:
                    raise ValueError(f"Unresolved CFG symbol for {node.name!r}")
                if isinstance(node, (ParamNode, VarDeclNode)) and symbol.value_type is not node.value_type:
                    raise ValueError(f"CFG declaration type mismatch for {node.name!r}")
                if isinstance(node, VarDeclNode):
                    if symbol.kind is not SymbolKind.LOCAL or symbol.symbol_id in declarations:
                        raise ValueError("Each local symbol needs a distinct declaration")
                    declarations.add(symbol.symbol_id)
                if isinstance(node, VarRefNode) and symbol.kind is SymbolKind.FUNCTION:
                    raise ValueError("A variable reference cannot name a function")
        if declarations != {symbol.symbol_id for symbol in symbols.values() if symbol.kind is SymbolKind.LOCAL}:
            raise ValueError("CFG local symbols must match its declarations")


def _bindings(node: ASTNode) -> Iterator[ParamNode | VarDeclNode | VarRefNode]:
    if isinstance(node, (ParamNode, VarDeclNode, VarRefNode)):
        yield node
    for field in fields(node):
        child = getattr(node, field.name)
        if isinstance(child, ASTNode):
            yield from _bindings(child)



def _condition_json(edge: CFGEdge) -> str | None:
    return edge.condition.to_json() if edge.condition is not None else None
