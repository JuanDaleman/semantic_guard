"""Versioned, self-contained CFG exchange format from Block A to Block B."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, fields
from enum import Enum
from graphlib import CycleError, TopologicalSorter
from typing import ClassVar

from ._json import JsonModel, JsonValue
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
    _wire_version: ClassVar[int] = 1
    function_name: str
    return_type: ValueType
    parameters: tuple[ParamNode, ...]
    entry_block_id: str
    exit_block_ids: tuple[str, ...]
    blocks: tuple[BasicBlock, ...]
    edges: tuple[CFGEdge, ...]
    symbol_table: SymbolTable
    schema_version: int = 1

    @classmethod
    def from_dict(cls, data: dict[str, JsonValue]) -> ControlFlowGraph:
        version = data.get("schema_version") if isinstance(data, dict) else None
        if type(version) is int and version not in (1, 2):
            raise ValueError(f"Unsupported CFG schema version: {version}")
        if cls is ControlFlowGraph and type(version) is int and version == 2:
            if "loops" not in data or "unreachable_block_ids" not in data:
                raise ValueError("CFG schema version 2 requires loops and unreachable_block_ids")
            return ControlFlowGraphV2.from_dict(data)
        return super().from_dict(data)

    def _is_unreachable_terminal(self, block_id: str) -> bool:
        return False

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.schema_version != self._wire_version:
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
            if self._is_unreachable_terminal(block.block_id):
                if block.instructions or branches:
                    raise ValueError("An unreachable terminal must be empty with no outgoing edges")
                continue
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


@dataclass(frozen=True)
class LoopRegion(JsonModel):
    loop_id: str
    header_id: str
    member_block_ids: tuple[str, ...]
    parent_loop_id: str | None


@dataclass(frozen=True)
class LoopBound(JsonModel):
    max_loop_iterations: int | None = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.max_loop_iterations is not None and self.max_loop_iterations < 0:
            raise ValueError("Loop bound must be nonnegative")


@dataclass(frozen=True)
class ControlFlowGraphV2(ControlFlowGraph):
    _wire_version: ClassVar[int] = 2
    schema_version: int = 2
    loops: tuple[LoopRegion, ...] = ()
    unreachable_block_ids: tuple[str, ...] = ()

    def _is_unreachable_terminal(self, block_id: str) -> bool:
        return block_id in self.unreachable_block_ids

    def __post_init__(self) -> None:
        super().__post_init__()
        blocks = {b.block_id: b for b in self.blocks}
        sinks = set(self.unreachable_block_ids)
        if not sinks <= blocks.keys() or len(sinks) != len(self.unreachable_block_ids):
            raise ValueError("Invalid unreachable terminal IDs")
        if self.entry_block_id in sinks:
            raise ValueError("An unreachable terminal cannot be the entry")
        regions = {loop.loop_id: set(loop.member_block_ids) for loop in self.loops}
        headers = {loop.header_id: loop for loop in self.loops}
        if len(regions) != len(self.loops) or len(headers) != len(self.loops):
            raise ValueError("Loop IDs and headers must be unique")
        outgoing = defaultdict(list)
        for edge in self.edges:
            outgoing[edge.source_block_id].append(edge)
        reachable = {self.entry_block_id}
        pending = [self.entry_block_id]
        while pending:
            for edge in outgoing[pending.pop()]:
                if edge.target_block_id not in reachable:
                    reachable.add(edge.target_block_id)
                    pending.append(edge.target_block_id)
        if reachable != blocks.keys():
            raise ValueError("All v2 blocks must be structurally reachable")

        for loop in self.loops:
            members = regions[loop.loop_id]
            if (not loop.loop_id or loop.header_id not in members or not members <= blocks.keys()
                    or len(members) != len(loop.member_block_ids)):
                raise ValueError("Invalid loop region membership")
            if blocks[loop.header_id].instructions:
                raise ValueError("Loop header must contain only its guard")
            if self.entry_block_id in members and self.entry_block_id != loop.header_id:
                raise ValueError("Entry into a loop must use its header")
            containers = []
            for other, group in regions.items():
                if other == loop.loop_id or members.isdisjoint(group):
                    continue
                if members < group:
                    containers.append(other)
                elif not group < members:
                    raise ValueError("Loop regions must be disjoint or strictly nested")
            parent = min(containers, key=lambda key: len(regions[key]), default=None)
            if loop.parent_loop_id != parent:
                raise ValueError("Parent must be the immediate containing loop")
            arms = {e.edge_type: e.target_block_id for e in outgoing[loop.header_id]}
            if (set(arms) != {EdgeType.TRUE, EdgeType.FALSE}
                    or arms[EdgeType.TRUE] not in members or arms[EdgeType.FALSE] in members):
                raise ValueError("Loop TRUE must enter the body and FALSE must exit")
            for edge in self.edges:
                if edge.source_block_id not in members and edge.target_block_id in members:
                    if edge.target_block_id != loop.header_id:
                        raise ValueError("Loop has an entry bypassing its header")
                if edge.source_block_id in members and edge.target_block_id not in members:
                    if edge.source_block_id != loop.header_id or edge.edge_type is not EdgeType.FALSE:
                        raise ValueError("Only the FALSE header edge may leave a loop")

        # Removing declared iteration edges must leave an acyclic graph.
        order = TopologicalSorter()
        for edge in self.edges:
            loop = headers.get(edge.target_block_id)
            if loop and edge.source_block_id in regions[loop.loop_id]:
                continue
            order.add(edge.target_block_id, edge.source_block_id)
        try:
            order.prepare()
        except CycleError as exc:
            raise ValueError("Cycle without a declared loop header") from exc
