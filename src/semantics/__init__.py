"""Análisis semántico de MiniJava-SG.

analyze(program: ProgramNode) -> SemanticResult | tuple[Diagnostic, ...]
recibe el AST de parse. Los errores llevan phase="semantic", línea base 1,
columna base 0 y causa en message.

El constructor de CFG debe continuar solo con SemanticResult. Por cada función
de result.program, debe conservar el orden de parameters y copiar los symbol_id
resueltos a instrucciones y guardas. Para la tabla del grafo, seleccionar en
result.symbol_table los IDs de los parámetros y de los VarDeclNode retenidos
en sus bloques, con sus ámbitos y ancestros. El símbolo FUNCTION se identifica
por el nombre único en el ámbito global. Los IDs son opacos y locales a la unidad.
"""

from .analyzer import SemanticResult, analyze

__all__ = ["SemanticResult", "analyze"]
