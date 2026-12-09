"""Entrada pública del frontend MiniJava-SG."""

from dataclasses import dataclass
from antlr4 import CommonTokenStream, InputStream
from antlr4.error.ErrorListener import ErrorListener

from src.contracts.ast_nodes import ProgramNode
from .builder import ASTBuilder
from .generated.MiniJavaLexer import MiniJavaLexer
from .generated.MiniJavaParser import MiniJavaParser


@dataclass(frozen=True)
class Diagnostic:
    phase: str
    line: int
    column: int
    message: str


class _Listener(ErrorListener):
    def __init__(self, phase, diagnostics):
        self.phase = phase
        self.diagnostics = diagnostics

    def syntaxError(self, recognizer, offendingSymbol, line, column, msg, e):
        self.diagnostics.append(Diagnostic(self.phase, line, column, msg))


def parse(source: str) -> ProgramNode | tuple[Diagnostic, ...]:
    """Analiza el archivo completo y devuelve el AST o los errores con ubicación."""
    diagnostics = []
    # ANTLR incrementa la línea al consumir LF.
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    lexer = MiniJavaLexer(InputStream(source))
    lexer.removeErrorListeners()
    lexer.addErrorListener(_Listener("lexical", diagnostics))
    stream = CommonTokenStream(lexer)
    stream.fill()
    for token in stream.tokens:
        if token.type == lexer.BLOCK_COMMENT:
            diagnostics.append(Diagnostic("lexical", token.line, token.column, "Comentario sin cerrar"))
        elif token.type == lexer.DECIMAL:
            digits = token.text
            if len(digits) > 10 or (len(digits) == 10 and digits > "2147483647"):
                diagnostics.append(Diagnostic("syntax", token.line, token.column, "Entero fuera de rango"))
    if diagnostics:
        return tuple(sorted(diagnostics, key=lambda d: (d.line, d.column)))
    parser = MiniJavaParser(stream)
    parser.removeErrorListeners()
    parser.addErrorListener(_Listener("syntax", diagnostics))
    tree = parser.program()
    return tuple(diagnostics) if diagnostics else ASTBuilder().visit(tree)
