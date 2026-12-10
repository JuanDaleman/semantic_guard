"""Translation from contract symbolic expressions to Z3 terms.

All Z3 objects stay encapsulated inside ``src.solver``. Integer arithmetic uses
mathematical integers (Z3 ``Int``) with Java truncated-toward-zero division and
remainder semantics for Phase 1.
"""

from __future__ import annotations

import z3

from src.contracts.ast_nodes import BinaryOp, ValueType
from src.contracts.symbolic_models import (
    ControlOp,
    InputRef,
    SSARef,
    SymbolicExpr,
    SymbolicLiteral,
    SymbolicOperation,
    SymbolicState,
)


def java_div(left: z3.ArithRef, right: z3.ArithRef) -> z3.ArithRef:
    """Truncated-toward-zero integer division for ``right != 0``."""
    abs_left = z3.If(left < 0, -left, left)
    abs_right = z3.If(right < 0, -right, right)
    magnitude = abs_left / abs_right
    different_sign = z3.Xor(left < 0, right < 0)
    return z3.If(different_sign, -magnitude, magnitude)


def java_rem(left: z3.ArithRef, right: z3.ArithRef) -> z3.ArithRef:
    """Java remainder satisfying ``a == (a / b) * b + (a % b)``."""
    return left - right * java_div(left, right)


class Z3Translator:
    """Translates immutable symbolic terms into a single Z3 context."""

    def __init__(self, ctx: z3.Context | None = None) -> None:
        self.ctx = ctx if ctx is not None else z3.Context()
        self._inputs: dict[tuple[int, ValueType], z3.ExprRef] = {}
        self._ssa: dict[tuple[str, str, int, ValueType], z3.ExprRef] = {}

    def input_var(self, position: int, value_type: ValueType) -> z3.ExprRef:
        key = (position, value_type)
        existing = self._inputs.get(key)
        if existing is not None:
            return existing
        name = f"in_{position}_{value_type.value}"
        var = z3.Bool(name, ctx=self.ctx) if value_type is ValueType.BOOLEAN else z3.Int(name, ctx=self.ctx)
        self._inputs[key] = var
        return var

    def ssa_var(self, ref: SSARef) -> z3.ExprRef:
        key = (ref.namespace, ref.symbol_id, ref.version, ref.value_type)
        existing = self._ssa.get(key)
        if existing is not None:
            return existing
        idx = len(self._ssa)
        name = f"ssa_{idx}_{ref.namespace}_{ref.symbol_id}_v{ref.version}"
        var = z3.Bool(name, ctx=self.ctx) if ref.value_type is ValueType.BOOLEAN else z3.Int(name, ctx=self.ctx)
        self._ssa[key] = var
        return var

    def translate(self, expr: SymbolicExpr) -> z3.ExprRef:
        if isinstance(expr, SymbolicLiteral):
            if expr.value_type is ValueType.BOOLEAN:
                return z3.BoolVal(bool(expr.value), ctx=self.ctx)
            return z3.IntVal(int(expr.value), ctx=self.ctx)

        if isinstance(expr, InputRef):
            return self.input_var(expr.position, expr.value_type)

        if isinstance(expr, SSARef):
            return self.ssa_var(expr)

        if isinstance(expr, SymbolicOperation):
            return self._translate_operation(expr)

        raise TypeError(f"Unsupported symbolic expression: {type(expr).__name__}")

    def _translate_operation(self, expr: SymbolicOperation) -> z3.ExprRef:
        op = expr.operator
        args = tuple(self.translate(operand) for operand in expr.operands)

        if op is ControlOp.NEGATE:
            return -args[0]
        if op is ControlOp.NOT:
            return z3.Not(args[0])
        if op is ControlOp.SELECT:
            return z3.If(args[0], args[1], args[2])

        left, right = args
        if op is BinaryOp.ADD:
            return left + right
        if op is BinaryOp.SUBTRACT:
            return left - right
        if op is BinaryOp.MULTIPLY:
            return left * right
        if op is BinaryOp.DIVIDE:
            return java_div(left, right)
        if op is BinaryOp.REMAINDER:
            return java_rem(left, right)
        if op is BinaryOp.EQUAL:
            return left == right
        if op is BinaryOp.NOT_EQUAL:
            return left != right
        if op is BinaryOp.LESS:
            return left < right
        if op is BinaryOp.LESS_EQUAL:
            return left <= right
        if op is BinaryOp.GREATER:
            return left > right
        if op is BinaryOp.GREATER_EQUAL:
            return left >= right
        if op is BinaryOp.AND:
            return z3.And(left, right)
        if op is BinaryOp.OR:
            return z3.Or(left, right)

        raise ValueError(f"Unsupported symbolic operator: {op!r}")

    def assert_state(self, solver: z3.Solver, state: SymbolicState) -> None:
        """Add every SSA binding and path constraint from ``state``."""
        for binding in state.bindings:
            solver.add(self.ssa_var(binding.reference) == self.translate(binding.value))
        for constraint in state.path_condition:
            solver.add(self.translate(constraint))

    def eval_concrete(self, model: z3.ModelRef, expr: SymbolicExpr) -> int | bool:
        """Evaluate a symbolic expression under a Z3 model to a Python scalar."""
        z3_expr = self.translate(expr)
        evaluated = model.eval(z3_expr, model_completion=True)
        if expr.value_type is ValueType.BOOLEAN:
            if z3.is_true(evaluated):
                return True
            if z3.is_false(evaluated):
                return False
            raise ValueError(f"Non-concrete boolean value in model: {evaluated}")
        if z3.is_int_value(evaluated):
            return evaluated.as_long()
        raise ValueError(f"Non-concrete integer value in model: {evaluated}")
