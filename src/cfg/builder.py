"""Construcción del CFG a partir del AST resuelto."""

from collections import defaultdict

from src.contracts import ast_nodes as ast
from src.contracts.cfg_models import (
    BasicBlock,
    CFGEdge,
    ControlFlowGraph,
    ControlFlowGraphV2,
    EdgeType,
    LoopRegion,
)
from src.contracts.symbol_table import SymbolTable
from src.semantics import SemanticResult


def build_cfgs(result: SemanticResult) -> tuple[ControlFlowGraph, ...]:
    """Construye un grafo por función, en orden de declaración.

    Requiere el resultado exitoso de analyze(program). Cada grafo es autónomo
    y se intercambia con Bloque B mediante to_json() y from_json().
    """
    return tuple(_Builder().build(fn, result.symbol_table) for fn in result.program.functions)


def _contains_loop(node):
    if isinstance(node, ast.WhileStmtNode):
        return True
    if isinstance(node, ast.BlockNode):
        return any(_contains_loop(stmt) for stmt in node.statements)
    if isinstance(node, ast.IfStmtNode):
        return _contains_loop(node.then_block) or _contains_loop(node.else_block)
    return False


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
        self.loops = []

    def block(self):
        block_id = f"b{len(self.instructions)}"
        self.instructions[block_id] = []
        return block_id

    def statements(self, nodes, current, loop_id=None):
        for node in nodes:
            if current is None:
                break
            if isinstance(node, ast.BlockNode):
                current = self.statements(node.statements, current, loop_id)
            elif isinstance(node, ast.IfStmtNode):
                current = self.branch(node, current, loop_id)
            elif isinstance(node, ast.WhileStmtNode):
                current = self.loop(node, current, loop_id)
            elif isinstance(node, (ast.VarDeclNode, ast.AssignStmtNode, ast.ReturnStmtNode)):
                self.instructions[current].append(node)
                if isinstance(node, ast.ReturnStmtNode):
                    self.exits.append(current)
                    current = None
            else:
                raise TypeError(f"Instrucción ajena al AST de MiniJava-SG: {type(node).__name__}")
        return current

    def branch(self, node, current, loop_id):
        tails = []
        for kind, body in ((EdgeType.TRUE, node.then_block), (EdgeType.FALSE, node.else_block)):
            start = self.block()
            self.edges.append(CFGEdge(current, start, kind, node.condition))
            tail = self.statements(body.statements, start, loop_id) if body is not None else start
            if tail is not None:
                tails.append(tail)
        if len(tails) < 2:
            return tails[0] if tails else None
        join = self.block()
        for tail in tails:
            self.edges.append(CFGEdge(tail, join, EdgeType.UNCONDITIONAL))
        return join

    def loop(self, node, current, parent_loop_id):
        header = current
        if self.instructions[current]:
            header = self.block()
            self.edges.append(CFGEdge(current, header, EdgeType.UNCONDITIONAL))
        loop_id = f"loop_{header}"

        first_body = len(self.instructions)
        body = self.block()
        tail = self.statements(node.body.statements, body, loop_id)
        if tail == body and not self.instructions[body]:
            del self.instructions[body]
            body = header
        elif tail is not None:
            self.edges.append(CFGEdge(tail, header, EdgeType.UNCONDITIONAL))

        # Los bloques creados por el cuerpo incluyen las regiones anidadas.
        # La continuación FALSE se crea después, fuera de esta región.
        members = (header, *tuple(self.instructions)[first_body:])
        self.loops.append(LoopRegion(loop_id, header, members, parent_loop_id))
        after = self.block()
        self.edges.append(CFGEdge(header, body, EdgeType.TRUE, node.condition))
        self.edges.append(CFGEdge(header, after, EdgeType.FALSE, node.condition))
        return after

    def build(self, function, table):
        entry = self.block()
        tail = self.statements(function.body.statements, entry)
        use_v2 = bool(self.loops) or _contains_loop(function.body)
        unreachable = ()
        if tail is not None:
            if use_v2:
                # Un analyze exitoso descarta la caída normal al final. V2
                # conserva las ramas estructurales y puede nombrar ese final.
                if self.instructions[tail]:
                    terminal = self.block()
                    self.edges.append(CFGEdge(tail, terminal, EdgeType.UNCONDITIONAL))
                    tail = terminal
                unreachable = (tail,)
            else:
                self.trim_fallthrough()

        blocks = tuple(BasicBlock(key, tuple(nodes)) for key, nodes in self.instructions.items())
        args = (function.name, function.return_type, function.parameters, entry,
                tuple(self.exits), blocks, tuple(self.edges), _symbols(function, blocks, table))
        if use_v2:
            return ControlFlowGraphV2(*args, loops=tuple(self.loops), unreachable_block_ids=unreachable)
        return ControlFlowGraph(*args)

    def trim_fallthrough(self):
        """Mantiene la representación de Fase 1 para grafos sin bucles.

        Conservamos los bloques con camino estructural a un retorno. Si una
        alternativa solo conducía al final imposible, dirigimos ambas aristas
        al sucesor retenido. Así B todavía evalúa la guarda (que puede lanzar)
        y usa su polaridad, sin inventar una instrucción de retorno.
        """
        predecessors = defaultdict(list)
        successors = defaultdict(list)
        for edge in self.edges:
            predecessors[edge.target_block_id].append(edge.source_block_id)
            successors[edge.source_block_id].append(edge.target_block_id)
        live = set(self.exits)
        pending = list(self.exits)
        while pending:
            for source in predecessors[pending.pop()]:
                if source not in live:
                    live.add(source)
                    pending.append(source)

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
