"""MiniJava-SG AST independent of the ANTLR parse tree."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from ._json import JsonModel


class ValueType(str, Enum):
    INT = "int"
    BOOLEAN = "boolean"


class BinaryOp(str, Enum):
    ADD = "+"
    SUBTRACT = "-"
    MULTIPLY = "*"
    DIVIDE = "/"
    REMAINDER = "%"
    EQUAL = "=="
    NOT_EQUAL = "!="
    LESS = "<"
    LESS_EQUAL = "<="
    GREATER = ">"
    GREATER_EQUAL = ">="
    AND = "&&"
    OR = "||"


class UnaryOp(str, Enum):
    NEGATE = "-"
    NOT = "!"


@dataclass(frozen=True)
class ASTNode(JsonModel):
    _tagged = True
    _abstract = True
    line: int
    column: int

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.line < 1 or self.column < 0:
            raise ValueError("AST coordinates require line >= 1 and column >= 0")


class ExprNode(ASTNode):
    """Base type for expressions."""

    _abstract = True


class StmtNode(ASTNode):
    """Base type for statements."""

    _abstract = True


@dataclass(frozen=True)
class ProgramNode(ASTNode):
    functions: tuple[FunctionDeclNode, ...]


@dataclass(frozen=True)
class FunctionDeclNode(ASTNode):
    name: str
    return_type: ValueType
    parameters: tuple[ParamNode, ...]
    body: BlockNode


@dataclass(frozen=True)
class ParamNode(ASTNode):
    name: str
    value_type: ValueType
    symbol_id: str | None = None


@dataclass(frozen=True)
class BlockNode(StmtNode):
    statements: tuple[StmtNode, ...]


@dataclass(frozen=True)
class VarDeclNode(StmtNode):
    name: str
    value_type: ValueType
    initializer: ExprNode | None = None
    symbol_id: str | None = None


@dataclass(frozen=True)
class AssignStmtNode(StmtNode):
    target: VarRefNode
    value: ExprNode


@dataclass(frozen=True)
class IfStmtNode(StmtNode):
    condition: ExprNode
    then_block: BlockNode
    else_block: BlockNode | None = None


@dataclass(frozen=True)
class WhileStmtNode(StmtNode):
    condition: ExprNode
    body: BlockNode


@dataclass(frozen=True)
class ReturnStmtNode(StmtNode):
    value: ExprNode


@dataclass(frozen=True)
class BinaryExprNode(ExprNode):
    operator: BinaryOp
    left: ExprNode
    right: ExprNode


@dataclass(frozen=True)
class UnaryExprNode(ExprNode):
    operator: UnaryOp
    operand: ExprNode


@dataclass(frozen=True)
class ConditionalExprNode(ExprNode):
    condition: ExprNode
    when_true: ExprNode
    when_false: ExprNode


@dataclass(frozen=True)
class LiteralNode(ExprNode):
    value: int | bool


@dataclass(frozen=True)
class VarRefNode(ExprNode):
    name: str
    symbol_id: str | None = None

