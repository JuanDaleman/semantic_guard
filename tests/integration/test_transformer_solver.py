"""Integration tests connecting A4 (src.transformer) with B1b (src.solver)."""

from src.contracts import ast_nodes as ast
from src.contracts.symbolic_models import ConcreteException, ConcreteReturn, Verdict
from src.parser import parse
from src.semantics import SemanticResult, analyze
from src.solver import compare, execute_cfg
from src.transformer import propose


def checked(source: str) -> SemanticResult:
    parsed = parse(source)
    assert isinstance(parsed, ast.ProgramNode), parsed
    result = analyze(parsed)
    assert isinstance(result, SemanticResult), result
    return result


def test_transformer_boolean_return_validated_by_real_solver():
    unit = checked(
        """
        boolean isEligible(int age, boolean member) {
            if (age >= 18 && member) {
                return true;
            } else {
                return false;
            }
        }
        """
    )
    proposals = propose(unit, compare)
    assert len(proposals) == 1
    proposal = proposals[0]
    assert proposal.rule == "boolean-return"
    assert proposal.comparison is not None
    assert proposal.comparison.verdict is Verdict.EQUIVALENT
    assert proposal.status == "EQUIVALENT"
    assert proposal.recommended is True


def test_transformer_merge_nested_if_preserves_short_circuit_division():
    unit = checked(
        """
        int guardedRatio(boolean enabled, int divisor) {
            if (enabled) {
                if (8 / divisor > 1) {
                    return 1;
                }
            }
            return 0;
        }
        """
    )
    proposals = propose(unit, compare)
    assert len(proposals) == 1
    proposal = proposals[0]
    assert proposal.rule == "merge-nested-if"
    assert proposal.comparison is not None
    assert proposal.comparison.verdict is Verdict.EQUIVALENT
    assert proposal.status == "EQUIVALENT"
    assert proposal.recommended is True

    # When enabled=False and divisor=0, inner guard is skipped and returns 0 normally.
    assert execute_cfg(proposal.original_cfg, (False, 0)) == ConcreteReturn(0)
    assert execute_cfg(proposal.transformed_cfg, (False, 0)) == ConcreteReturn(0)

    # When enabled=True and divisor=0, inner guard evaluates 8 / 0 -> ArithmeticException.
    assert execute_cfg(proposal.original_cfg, (True, 0)) == ConcreteException(
        "java.lang.ArithmeticException"
    )
    assert execute_cfg(proposal.transformed_cfg, (True, 0)) == ConcreteException(
        "java.lang.ArithmeticException"
    )
