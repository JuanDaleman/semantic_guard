"""Propuestas independientes de Fase 1 sobre el resultado exitoso de A2.

boolean-return sustituye dos retornos literales complementarios por la guarda
booleana o su negación. merge-nested-if conserva las dos guardas en orden y
el cuerpo interior mediante &&, si ambos if carecen de else y el exterior
contiene únicamente el interior. A2 ya ha comprobado los tipos de las guardas.

Los nodos sintetizados toman la línea (base 1) y columna (base 0) del if
exterior reemplazado. Los ancestros copiados y subárboles reutilizados
conservan sus coordenadas. El CFG modificado usa las de la fuente regenerada.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace

from src.cfg import build_cfgs
from src.contracts.ast_nodes import FunctionDeclNode, ProgramNode
from src.contracts.cfg_models import ControlFlowGraph
from src.contracts.symbolic_models import EquivalenceResult, Verdict
from src.parser import parse
from src.semantics import SemanticResult, analyze

from .rules import variants
from .source import generate_source

Comparator = Callable[[ControlFlowGraph, ControlFlowGraph], EquivalenceResult]


@dataclass(frozen=True)
class Proposal:
    rule: str
    function_name: str
    line: int
    column: int
    transformed: FunctionDeclNode
    source: str
    original_cfg: ControlFlowGraph
    transformed_cfg: ControlFlowGraph
    comparison: EquivalenceResult | None

    @property
    def status(self) -> str:
        return self.comparison.verdict.value if self.comparison is not None else "PENDING_B1"

    @property
    def recommended(self) -> bool:
        return self.comparison is not None and self.comparison.verdict is Verdict.EQUIVALENT


def propose(validated: SemanticResult, compare: Comparator | None = None) -> tuple[Proposal, ...]:
    """Genera, reanaliza y compara cada edición contra el mismo original.

    Requiere el SemanticResult de analyze. El comparador recibe el CFG
    original y el regenerado del método. Sin comparador, la equivalencia
    queda pendiente. comparison conserva el testigo o las razones de B1.
    """
    if not isinstance(validated, SemanticResult):
        raise TypeError("propose requiere el SemanticResult exitoso de analyze")
    proposals = []
    for fn, original in zip(validated.program.functions, build_cfgs(validated)):
        for rule, site, body in variants(fn.body):
            changed = replace(fn, body=body)
            source = generate_source(changed)
            parsed = parse(source)
            if not isinstance(parsed, ProgramNode):
                raise ValueError(f"Error sintáctico al regenerar {fn.name}: {parsed}")
            checked = analyze(parsed)
            if not isinstance(checked, SemanticResult):
                raise ValueError(f"Error semántico al regenerar {fn.name}: {checked}")
            modified, = build_cfgs(checked)
            result = compare(original, modified) if compare is not None else None
            proposals.append(Proposal(rule, fn.name, site.line, site.column, changed,
                                      source, original, modified, result))
    return tuple(proposals)


__all__ = ["Comparator", "Proposal", "generate_source", "propose"]
