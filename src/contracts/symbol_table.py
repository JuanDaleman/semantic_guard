"""Stable declaration and scope identities for a compilation unit."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from ._json import JsonModel
from .ast_nodes import ValueType


class SymbolKind(str, Enum):
    FUNCTION = "FUNCTION"
    PARAMETER = "PARAMETER"
    LOCAL = "LOCAL"


@dataclass(frozen=True)
class Symbol(JsonModel):
    symbol_id: str
    name: str
    value_type: ValueType
    kind: SymbolKind
    scope_id: str
    line: int
    column: int

    def __post_init__(self) -> None:
        super().__post_init__()
        if not all((self.symbol_id, self.name, self.scope_id)):
            raise ValueError("Symbol identity, name and scope must be nonempty")
        if self.line < 1 or self.column < 0:
            raise ValueError("Symbol coordinates require line >= 1 and column >= 0")


@dataclass(frozen=True)
class Scope(JsonModel):
    scope_id: str
    parent_scope_id: str | None = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.scope_id:
            raise ValueError("Scope identity must be nonempty")


@dataclass(frozen=True)
class SymbolTable(JsonModel):
    scopes: tuple[Scope, ...]
    symbols: tuple[Symbol, ...]

    def __post_init__(self) -> None:
        super().__post_init__()
        scopes = {scope.scope_id: scope.parent_scope_id for scope in self.scopes}
        if len(scopes) != len(self.scopes):
            raise ValueError("Duplicate scope identity")

        checked: set[str] = set()
        for scope_id in scopes:
            chain: set[str] = set()
            current = scope_id
            while current is not None and current not in checked:
                if current not in scopes or current in chain:
                    raise ValueError("Scope parents must exist and form an acyclic hierarchy")
                chain.add(current)
                current = scopes[current]
            checked.update(chain)

        symbol_ids = {symbol.symbol_id for symbol in self.symbols}
        if len(symbol_ids) != len(self.symbols):
            raise ValueError("Duplicate symbol identity")
        names = {(symbol.scope_id, symbol.name) for symbol in self.symbols}
        if len(names) != len(self.symbols):
            raise ValueError("Duplicate symbol name in the same scope")
        if any(symbol.scope_id not in scopes for symbol in self.symbols):
            raise ValueError("Every symbol must reference an existing scope")

