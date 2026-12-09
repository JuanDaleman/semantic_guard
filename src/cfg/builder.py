"""Construcción del CFG acíclico de Fase 1 a partir del AST resuelto."""

from src.contracts import ast_nodes as ast
from src.contracts.cfg_models import BasicBlock, CFGEdge, ControlFlowGraph, EdgeType
from src.contracts.symbol_table import SymbolTable
from src.semantics import SemanticResult


def build_cfgs(result: SemanticResult) -> tuple[ControlFlowGraph, ...]:
    """Construye un grafo por función, en orden de declaración.

    Requiere el resultado exitoso de analyze(program). Cada grafo es autónomo
    y se intercambia con Bloque B mediante to_json() y from_json().
    """
    return tuple(_Builder().build(fn, result.symbol_table) for fn in result.program.functions)


def _symbols(function, blocks, table):
    ids = {param.symbol_id for param in function.parameters}
    ids.update(node.symbol_id for block in blocks for node in block.instructions
               if isinstance(node, ast.VarDeclNode))
    symbols = tuple(sym for sym in table.symbols if sym.symbol_id in ids)
    parents = {scope.scope_id: scope.parent_scope_id for scope in table.scopes}
    needed = set()
    for symbol in symbols:
        scope = symbol.scope_id
        while scope is not None and scope not in needed:
            needed.add(scope)
            scope = parents[scope]
    return SymbolTable(tuple(s for s in table.scopes if s.scope_id in needed), symbols)


class _Builder:
    def __init__(self):
        self.instructions = {}
        self.edges = []
        self.exits = []

    def block(self):
        block_id = f"b{len(self.instructions)}"
        self.instructions[block_id] = []
        return block_id

    def statements(self, nodes, current):
        for node in nodes:
            if current is None:
                break
            if isinstance(node, ast.BlockNode):
                current = self.statements(node.statements, current)
            elif isinstance(node, ast.IfStmtNode):
                current = self.branch(node, current)
            elif isinstance(node, (ast.VarDeclNode, ast.AssignStmtNode, ast.ReturnStmtNode)):
                self.instructions[current].append(node)
                if isinstance(node, ast.ReturnStmtNode):
                    self.exits.append(current)
                    current = None
            else:
                raise TypeError(f"Instrucción ajena a Fase 1: {type(node).__name__}")
        return current

    def branch(self, node, current):
        tails = []
        for kind, body in ((EdgeType.TRUE, node.then_block), (EdgeType.FALSE, node.else_block)):
            start = self.block()
            self.edges.append(CFGEdge(current, start, kind, node.condition))
            tail = self.statements(body.statements, start) if body is not None else start
            if tail is not None:
                tails.append(tail)
        if len(tails) < 2:
            return tails[0] if tails else None
        join = self.block()
        for tail in tails:
            self.edges.append(CFGEdge(tail, join, EdgeType.UNCONDITIONAL))
        return join

    def build(self, function, table):
        entry = self.block()
        tail = self.statements(function.body.statements, entry)
        if tail is not None:
            self.trim_fallthrough()
        blocks = tuple(BasicBlock(key, tuple(nodes)) for key, nodes in self.instructions.items())
        return ControlFlowGraph(function.name, function.return_type, function.parameters,
                                entry, tuple(self.exits), blocks, tuple(self.edges),
                                _symbols(function, blocks, table))

    def trim_fallthrough(self):
        """A2 prueba que ningún camino normal puede caer por el final.

        Conservamos los bloques con camino estructural a un retorno. Si una
        alternativa solo conducía al final imposible, dirigimos ambas aristas
        al sucesor retenido. Así B todavía evalúa la guarda (que puede lanzar)
        y usa su polaridad, sin inventar una instrucción de retorno.
        """
        successors = {}
        for edge in self.edges:
            successors.setdefault(edge.source_block_id, []).append(edge.target_block_id)
        live = set(self.exits)
        # Los bloques se crean en orden topológico, incluidos los de reunión.
        for block in reversed(self.instructions):
            if any(target in live for target in successors.get(block, ())):
                live.add(block)
        edges = []
        for edge in self.edges:
            if edge.source_block_id not in live:
                continue
            if edge.target_block_id not in live:
                sibling = next(t for t in successors[edge.source_block_id] if t in live)
                edge = CFGEdge(edge.source_block_id, sibling, edge.edge_type, edge.condition)
            edges.append(edge)
        self.edges = edges
        self.instructions = {k: v for k, v in self.instructions.items() if k in live}
