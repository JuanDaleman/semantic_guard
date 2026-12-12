"""Resolución léxica, tipos y asignación definida sobre el AST del parser."""

from collections import ChainMap
from contextlib import contextmanager
from dataclasses import dataclass, replace
import operator

from src.contracts import ast_nodes as ast
from src.contracts.ast_nodes import BinaryOp, ValueType
from src.contracts.symbol_table import Scope, Symbol, SymbolKind, SymbolTable
from src.parser import Diagnostic


@dataclass(frozen=True)
class SemanticResult:
    program: ast.ProgramNode
    symbol_table: SymbolTable


# None indica que ningún camino normal alcanza el siguiente punto.
Flow = set[str] | None


@dataclass(frozen=True)
class _Expression:
    node: ast.ExprNode
    value_type: ValueType | None
    constant: int | bool | None = None

    def branch_flows(self, flow: Flow) -> tuple[Flow, Flow]:
        """Flujos si la expresión es verdadera o falsa, respectivamente."""
        return (None if self.constant is False else flow,
                None if self.constant is True else flow)


_BINARY_CONSTANTS = {
    BinaryOp.ADD: operator.add, BinaryOp.SUBTRACT: operator.sub,
    BinaryOp.MULTIPLY: operator.mul, BinaryOp.EQUAL: operator.eq,
    BinaryOp.NOT_EQUAL: operator.ne, BinaryOp.LESS: operator.lt,
    BinaryOp.LESS_EQUAL: operator.le, BinaryOp.GREATER: operator.gt,
    BinaryOp.GREATER_EQUAL: operator.ge,
}


def _binary_constant(op, left, right):
    if op is BinaryOp.AND:
        if left is False or right is False:
            return False
        return right if left is True else None
    if op is BinaryOp.OR:
        if left is True or right is True:
            return True
        return right if left is False else None
    if left is None or right is None or type(left) is not type(right):
        return None
    if op in (BinaryOp.DIVIDE, BinaryOp.REMAINDER):
        if right == 0:
            return None
        quotient = abs(left) // abs(right)
        if (left < 0) != (right < 0):
            quotient = -quotient
        return quotient if op is BinaryOp.DIVIDE else left - quotient * right
    return _BINARY_CONSTANTS[op](left, right)


def analyze(program: ast.ProgramNode) -> SemanticResult | tuple[Diagnostic, ...]:
    """Resuelve una unidad completa y devuelve el AST con tabla o sus diagnósticos."""
    analyzer = _Analyzer()
    names = set()
    functions = []
    for function in program.functions:
        if function.name in names:
            analyzer.error(function, f"Función duplicada: {function.name}")
        names.add(function.name)
        functions.append(analyzer.function(function))
    if analyzer.errors:
        return tuple(analyzer.errors)
    return SemanticResult(replace(program, functions=tuple(functions)),
                          SymbolTable(tuple(analyzer.scopes), tuple(analyzer.symbols)))


class _Analyzer:
    def __init__(self):
        self.errors = []
        self.scopes = [Scope("global")]
        self.symbols = []
        self.scope_id = "global"
        self.variables = ChainMap()

    def error(self, node, cause):
        self.errors.append(Diagnostic("semantic", node.line, node.column, cause))

    @contextmanager
    def scope(self):
        parent = self.scope_id
        self.scope_id = f"scope{len(self.scopes)}"
        self.scopes.append(Scope(self.scope_id, parent))
        self.variables = self.variables.new_child()
        try:
            yield
        finally:
            self.variables = self.variables.parents
            self.scope_id = parent

    def symbol(self, node, kind, value_type):
        symbol = Symbol(f"s{len(self.symbols)}", node.name, value_type, kind,
                        self.scope_id, node.line, node.column)
        self.symbols.append(symbol)
        return symbol

    def declare(self, node, kind):
        symbol = self.symbol(node, kind, node.value_type)
        if node.name in self.variables:
            self.error(node, f"Redeclaración de {node.name} en un ámbito activo")
        else:
            self.variables[node.name] = symbol
        return symbol.symbol_id

    def function(self, node):
        self.symbol(node, SymbolKind.FUNCTION, node.return_type)
        with self.scope():
            parameters = tuple(replace(p, symbol_id=self.declare(p, SymbolKind.PARAMETER))
                               for p in node.parameters)
            assigned = {p.symbol_id for p in parameters}
            body, flow = self.statements(node.body, assigned, node.return_type)
            if flow is not None:
                self.error(node, f"Falta un retorno en un camino de {node.name}")
        return replace(node, parameters=parameters, body=body)

    def statements(self, block, flow, return_type):
        statements = []
        for node in block.statements:
            resolved, flow = self.statement(node, flow, return_type)
            statements.append(resolved)
        return replace(block, statements=tuple(statements)), flow

    def block(self, node, flow, return_type):
        with self.scope():
            assigned = None if flow is None else flow.copy()
            block, assigned = self.statements(node, assigned, return_type)
            if assigned is not None:
                assigned.difference_update(s.symbol_id for s in self.variables.maps[0].values())
            return block, assigned

    def statement(self, node, flow: Flow, return_type):
        if isinstance(node, ast.BlockNode):
            return self.block(node, flow, return_type)
        if isinstance(node, ast.VarDeclNode):
            symbol_id = self.declare(node, SymbolKind.LOCAL)
            value = node.initializer
            if value is not None:
                value = self.checked(value, flow, node.value_type, f"Inicializador de {node.name}").node
                if flow is not None:
                    flow.add(symbol_id)
            return replace(node, symbol_id=symbol_id, initializer=value), flow
        if isinstance(node, ast.AssignStmtNode):
            target, value_type = self.reference(node.target)
            value = self.checked(node.value, flow, value_type, f"Asignación a {target.name}")
            if flow is not None and target.symbol_id is not None:
                flow.add(target.symbol_id)
            return replace(node, target=target, value=value.node), flow
        if isinstance(node, ast.ReturnStmtNode):
            value = self.checked(node.value, flow, return_type, "Retorno")
            return replace(node, value=value.node), None
        if isinstance(node, ast.IfStmtNode):
            condition = self.checked(node.condition, flow, ValueType.BOOLEAN, "Condición de if")
            then_flow, else_flow = condition.branch_flows(flow)
            then_block, left = self.block(node.then_block, then_flow, return_type)
            else_block, right = None, else_flow
            if node.else_block is not None:
                else_block, right = self.block(node.else_block, else_flow, return_type)
            if left is None:
                continuation = right
            elif right is None:
                continuation = left
            else:
                continuation = left & right
            return replace(node, condition=condition.node, then_block=then_block,
                           else_block=else_block), continuation
        if isinstance(node, ast.WhileStmtNode):
            condition = self.checked(node.condition, flow, ValueType.BOOLEAN, "Condición de while")
            body_flow, exit_flow = condition.branch_flows(flow)
            body, _ = self.block(node.body, body_flow, return_type)
            # Toda asignación previa al bucle se conserva. Si la guarda puede ser
            # falsa, la salida inicial impide garantizar asignaciones del cuerpo.
            return replace(node, condition=condition.node, body=body), exit_flow
        raise TypeError(f"Instrucción ajena al AST de MiniJava-SG: {type(node).__name__}")

    def reference(self, node):
        symbol = self.variables.get(node.name)
        if symbol is None:
            self.error(node, f"Variable fuera de alcance o sin declarar: {node.name}")
            return node, None
        return replace(node, symbol_id=symbol.symbol_id), symbol.value_type

    def checked(self, node, flow, expected, context):
        resolved = self.expression(node, flow)
        actual = resolved.value_type
        if expected is not None and actual is not None and actual is not expected:
            self.error(node, f"{context} requiere {expected.value}, se obtuvo {actual.value}")
            return replace(resolved, constant=None)
        return resolved

    def expression(self, node, flow):
        if isinstance(node, ast.LiteralNode):
            value_type = ValueType.BOOLEAN if type(node.value) is bool else ValueType.INT
            return _Expression(node, value_type, node.value)
        if isinstance(node, ast.VarRefNode):
            ref, value_type = self.reference(node)
            if ref.symbol_id is not None and flow is not None and ref.symbol_id not in flow:
                self.error(ref, f"Lectura de {ref.name} sin inicialización definida")
            return _Expression(ref, value_type)
        if isinstance(node, ast.UnaryExprNode):
            expected = ValueType.BOOLEAN if node.operator is ast.UnaryOp.NOT else ValueType.INT
            operand = self.checked(node.operand, flow, expected, f"Operador {node.operator.value}")
            constant = operand.constant
            if constant is not None:
                constant = not constant if expected is ValueType.BOOLEAN else -constant
            return _Expression(replace(node, operand=operand.node), expected, constant)
        if isinstance(node, ast.ConditionalExprNode):
            cond = self.checked(node.condition, flow, ValueType.BOOLEAN, "Condición del ternario")
            then_flow, else_flow = cond.branch_flows(flow)
            left = self.expression(node.when_true, then_flow)
            right = self.checked(node.when_false, else_flow, left.value_type, "Alternativa del ternario")
            if cond.constant is True:
                constant = left.constant
            elif cond.constant is False or left.constant == right.constant:
                constant = right.constant
            else:
                constant = None
            resolved = replace(node, condition=cond.node, when_true=left.node, when_false=right.node)
            return _Expression(resolved, left.value_type, constant)
        if isinstance(node, ast.BinaryExprNode):
            op = node.operator
            context = f"Operador {op.value}"
            if op in (BinaryOp.EQUAL, BinaryOp.NOT_EQUAL):
                left = self.expression(node.left, flow)
                expected = left.value_type
                result_type = ValueType.BOOLEAN
            else:
                logical = op in (BinaryOp.AND, BinaryOp.OR)
                expected = ValueType.BOOLEAN if logical else ValueType.INT
                left = self.checked(node.left, flow, expected, context)
                comparison = op in (BinaryOp.LESS, BinaryOp.LESS_EQUAL,
                                    BinaryOp.GREATER, BinaryOp.GREATER_EQUAL)
                result_type = ValueType.BOOLEAN if comparison else expected
            right_flow = flow
            if op is BinaryOp.AND:
                right_flow, _ = left.branch_flows(flow)
            elif op is BinaryOp.OR:
                _, right_flow = left.branch_flows(flow)
            right = self.checked(node.right, right_flow, expected, context)
            resolved = replace(node, left=left.node, right=right.node)
            return _Expression(resolved, result_type, _binary_constant(op, left.constant, right.constant))
        raise TypeError(f"Expresión ajena al AST de MiniJava-SG: {type(node).__name__}")
