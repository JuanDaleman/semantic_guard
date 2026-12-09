"""Portable symbolic terms, paths and reports, independent of Z3."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from ._json import JsonModel
from .ast_nodes import BinaryOp, ValueType


class Verdict(str, Enum):
    EQUIVALENT = "EQUIVALENT"
    NON_EQUIVALENT = "NON_EQUIVALENT"
    UNKNOWN = "UNKNOWN"


class ReportStatus(str, Enum):
    COMPLETED = "COMPLETED"
    INVALID_INPUT = "INVALID_INPUT"
    UNSUPPORTED = "UNSUPPORTED"
    ANALYSIS_ERROR = "ANALYSIS_ERROR"


@dataclass(frozen=True)
class SymbolicExpr(JsonModel):
    _tagged = True
    _abstract = True
    value_type: ValueType


@dataclass(frozen=True)
class SymbolicLiteral(SymbolicExpr):
    value: int | bool

    def __post_init__(self) -> None:
        super().__post_init__()
        if (self.value_type is ValueType.BOOLEAN) != (type(self.value) is bool):
            raise ValueError("Symbolic literal does not match its type")


@dataclass(frozen=True)
class InputRef(SymbolicExpr):
    position: int

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.position < 0:
            raise ValueError("Input position must be nonnegative")


@dataclass(frozen=True)
class SSARef(SymbolicExpr):
    namespace: str
    symbol_id: str
    version: int

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.namespace or not self.symbol_id or self.version < 0:
            raise ValueError("SSA references require namespace, symbol ID and nonnegative version")


class ControlOp(str, Enum):
    NEGATE = "NEGATE"
    NOT = "!"
    SELECT = "?:"


@dataclass(frozen=True)
class SymbolicOperation(SymbolicExpr):
    operator: BinaryOp | ControlOp
    operands: tuple[SymbolicExpr, ...]

    def __post_init__(self) -> None:
        super().__post_init__()
        operator = self.operator
        integer, boolean = ValueType.INT, ValueType.BOOLEAN
        operand_types = tuple(operand.value_type for operand in self.operands)
        if operator is ControlOp.SELECT:
            expected = (boolean, self.value_type, self.value_type), self.value_type
        elif operator is ControlOp.NEGATE:
            expected = (integer,), integer
        elif operator is ControlOp.NOT:
            expected = (boolean,), boolean
        elif operator in (BinaryOp.AND, BinaryOp.OR):
            expected = (boolean, boolean), boolean
        elif operator in (BinaryOp.EQUAL, BinaryOp.NOT_EQUAL):
            operand_type = operand_types[0] if operand_types else integer
            expected = (operand_type, operand_type), boolean
        elif operator in (BinaryOp.LESS, BinaryOp.LESS_EQUAL, BinaryOp.GREATER, BinaryOp.GREATER_EQUAL):
            expected = (integer, integer), boolean
        else:
            expected = (integer, integer), integer
        if (operand_types, self.value_type) != expected:
            raise ValueError("Incorrect symbolic operator signature")

@dataclass(frozen=True)
class SSABinding(JsonModel):
    reference: SSARef
    value: SymbolicExpr

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.reference.value_type is not self.value.value_type:
            raise ValueError("SSA binding type mismatch")


@dataclass(frozen=True)
class SymbolicState(JsonModel):
    block_id: str
    bindings: tuple[SSABinding, ...] = ()
    path_condition: tuple[SymbolicExpr, ...] = ()

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.block_id:
            raise ValueError("State requires a block ID")
        ids = {(ref.namespace, ref.symbol_id, ref.version)
               for ref in (binding.reference for binding in self.bindings)}
        if len(ids) != len(self.bindings):
            raise ValueError("Duplicate SSA definition")
        if any(term.value_type is not ValueType.BOOLEAN for term in self.path_condition):
            raise ValueError("Path constraints must be boolean")


@dataclass(frozen=True)
class SymbolicOutcome(JsonModel):
    _tagged = True
    _abstract = True


@dataclass(frozen=True)
class ReturnOutcome(SymbolicOutcome):
    value: SymbolicExpr


@dataclass(frozen=True)
class ExceptionOutcome(SymbolicOutcome):
    exception_type: str


@dataclass(frozen=True)
class TruncatedOutcome(SymbolicOutcome):
    reason: str


@dataclass(frozen=True)
class ExecutionPath(JsonModel):
    block_ids: tuple[str, ...]
    state: SymbolicState
    outcome: SymbolicOutcome

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.block_ids or self.block_ids[-1] != self.state.block_id:
            raise ValueError("A path must end at the state block")


@dataclass(frozen=True)
class ConcreteOutcome(JsonModel):
    _tagged = True
    _abstract = True


@dataclass(frozen=True)
class ConcreteReturn(ConcreteOutcome):
    value: int | bool


@dataclass(frozen=True)
class ConcreteException(ConcreteOutcome):
    exception_type: str


@dataclass(frozen=True)
class Counterexample(JsonModel):
    inputs: tuple[int | bool, ...]
    original: ConcreteOutcome
    modified: ConcreteOutcome

    def __post_init__(self) -> None:
        super().__post_init__()
        if isinstance(self.original, ConcreteReturn) and isinstance(self.modified, ConcreteReturn):
            if type(self.original.value) is not type(self.modified.value):
                raise ValueError("Counterexample return types must match")
        if self.original == self.modified:
            raise ValueError("Counterexample outcomes must differ")


@dataclass(frozen=True)
class EquivalenceResult(JsonModel):
    verdict: Verdict
    complete: bool
    counterexample: Counterexample | None = None
    reasons: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        super().__post_init__()
        if (self.verdict is Verdict.NON_EQUIVALENT) != (self.counterexample is not None):
            raise ValueError("Only NON_EQUIVALENT requires a counterexample")
        if self.verdict is Verdict.EQUIVALENT and not self.complete:
            raise ValueError("Equivalence requires complete analysis")
        if self.verdict is Verdict.UNKNOWN and (self.complete or not self.reasons):
            raise ValueError("UNKNOWN requires incomplete analysis and a reason")


@dataclass(frozen=True)
class AnalysisReport(JsonModel):
    function_name: str | None
    status: ReportStatus
    result: EquivalenceResult | None = None
    original_paths: tuple[ExecutionPath, ...] = ()
    modified_paths: tuple[ExecutionPath, ...] = ()
    diagnostics: tuple[str, ...] = ()

