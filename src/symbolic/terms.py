"""Typed operations in the Phase 1 mathematical-integer model."""

import operator

from src.contracts.ast_nodes import BinaryOp, ValueType
from src.contracts.symbolic_models import ControlOp, SymbolicLiteral, SymbolicOperation


def literal(value):
    kind = ValueType.BOOLEAN if type(value) is bool else ValueType.INT
    return SymbolicLiteral(kind, value)


def _quotient(a, b):
    magnitude = abs(a) // abs(b)
    return -magnitude if (a < 0) != (b < 0) else magnitude


_ARITHMETIC = {
    BinaryOp.ADD: operator.add,
    BinaryOp.SUBTRACT: operator.sub,
    BinaryOp.MULTIPLY: operator.mul,
    BinaryOp.DIVIDE: _quotient,
    BinaryOp.REMAINDER: lambda a, b: a - b * _quotient(a, b),
    ControlOp.NEGATE: operator.neg,
}
_BOOLEAN = {
    BinaryOp.EQUAL: operator.eq,
    BinaryOp.NOT_EQUAL: operator.ne,
    BinaryOp.LESS: operator.lt,
    BinaryOp.LESS_EQUAL: operator.le,
    BinaryOp.GREATER: operator.gt,
    BinaryOp.GREATER_EQUAL: operator.ge,
    ControlOp.NOT: operator.not_,
}


def operation(op, *args):
    """Keep symbolic / and % as Java operators for the solver adapter."""
    if op in _ARITHMETIC:
        fn, kind = _ARITHMETIC[op], ValueType.INT
    else:
        fn, kind = _BOOLEAN[op], ValueType.BOOLEAN
    if all(isinstance(arg, SymbolicLiteral) for arg in args):
        return literal(fn(*(arg.value for arg in args)))
    if op is ControlOp.NOT and isinstance(args[0], SymbolicOperation):
        if args[0].operator is ControlOp.NOT:
            return args[0].operands[0]
    return SymbolicOperation(kind, op, args)
