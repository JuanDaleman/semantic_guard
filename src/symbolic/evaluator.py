"""Path-sensitive expression evaluation over immutable contract states."""

from dataclasses import replace

from src.contracts.ast_nodes import (
    BinaryOp, ConditionalExprNode, LiteralNode, UnaryExprNode, UnaryOp, VarRefNode,
)
from src.contracts.symbolic_models import (
    ControlOp, ExceptionOutcome, SSARef, SymbolicLiteral, SymbolicOperation,
)

from .terms import literal, operation


class Evaluator:
    def __init__(self, inputs, checker):
        self.inputs = inputs
        self.checker = checker

    def choices(self, state, guard):
        """Yield each possible truth value with its extended path condition."""
        known = self._known_guard(state, guard)
        if isinstance(known, SymbolicLiteral):
            yield known.value, state
            return
        negated = operation(ControlOp.NOT, guard)
        for truth, term, opposite in ((True, guard, negated), (False, negated, guard)):
            if opposite in state.path_condition:
                continue
            if term in state.path_condition:
                yield truth, state
                continue
            candidate = replace(state, path_condition=state.path_condition + (term,))
            if self.checker is None or self.checker(candidate) is not False:
                yield truth, candidate

    @staticmethod
    def _known_guard(state, guard):
        """Fold known SSA values for control decisions, preserving stored terms."""
        constants = {}

        def fold(term):
            if isinstance(term, SSARef):
                return constants.get(term, term)
            if isinstance(term, SymbolicOperation):
                args = tuple(fold(arg) for arg in term.operands)
                if all(isinstance(arg, SymbolicLiteral) for arg in args):
                    return operation(term.operator, *args)
            return term

        for binding in state.bindings:
            value = fold(binding.value)
            if isinstance(value, SymbolicLiteral):
                constants[binding.reference] = value
        return fold(guard)

    def evaluate(self, node, state):
        """Yield (state, symbolic value or terminal exception) in evaluation order."""
        if isinstance(node, LiteralNode):
            yield state, literal(node.value)
        elif isinstance(node, VarRefNode):
            for binding in reversed(state.bindings):
                if binding.reference.symbol_id == node.symbol_id:
                    yield state, binding.reference
                    return
            yield state, self.inputs[node.symbol_id]
        elif isinstance(node, UnaryExprNode):
            op = ControlOp.NOT if node.operator is UnaryOp.NOT else ControlOp.NEGATE
            for branch, value in self.evaluate(node.operand, state):
                yield branch, value if isinstance(value, ExceptionOutcome) else operation(op, value)
        elif isinstance(node, ConditionalExprNode):
            for branch, guard in self.evaluate(node.condition, state):
                if isinstance(guard, ExceptionOutcome):
                    yield branch, guard
                    continue
                for truth, chosen in self.choices(branch, guard):
                    yield from self.evaluate(node.when_true if truth else node.when_false, chosen)
        else:
            yield from self._binary(node, state)

    def _binary(self, node, state):
        op = node.operator
        for branch, left in self.evaluate(node.left, state):
            if isinstance(left, ExceptionOutcome):
                yield branch, left
                continue
            if op in (BinaryOp.AND, BinaryOp.OR):
                for truth, chosen in self.choices(branch, left):
                    if truth == (op is BinaryOp.OR):
                        yield chosen, literal(truth)
                    else:
                        yield from self.evaluate(node.right, chosen)
                continue
            for final, right in self.evaluate(node.right, branch):
                if isinstance(right, ExceptionOutcome):
                    yield final, right
                elif op in (BinaryOp.DIVIDE, BinaryOp.REMAINDER):
                    zero = operation(BinaryOp.EQUAL, right, literal(0))
                    for is_zero, chosen in self.choices(final, zero):
                        if is_zero:
                            yield chosen, ExceptionOutcome("java.lang.ArithmeticException")
                        else:
                            yield chosen, operation(op, left, right)
                else:
                    yield final, operation(op, left, right)
