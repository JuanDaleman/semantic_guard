import pytest

from src.cfg import build_cfgs
from src.contracts import ast_nodes as ast
from src.contracts.symbolic_models import ConcreteReturn, Counterexample, EquivalenceResult, Verdict
from src.parser import parse
from src.semantics import SemanticResult, analyze
from src.transformer import generate_source, propose


def checked(source):
    parsed = parse(source)
    assert isinstance(parsed, ast.ProgramNode), parsed
    result = analyze(parsed)
    assert isinstance(result, SemanticResult), result
    return result


def structure(value):
    if isinstance(value, dict):
        return {k: structure(v) for k, v in value.items() if k not in ("line", "column", "symbol_id")}
    if isinstance(value, list):
        return [structure(item) for item in value]
    return value


@pytest.mark.parametrize("expr", [
    "a - (b - c)", "a / (b * c)", "- -a", "-2147483648", "- -2147483648",
    "a % b / c + a * (b + c)", "(p ? q : r) ? a : b",
    "p ? q ? a : b : r ? c : a", "p || (q || r) ? a : b",
    "(p == (q != r)) && !(a <= b) ? a : b",
])
def test_source_round_trip(expr):
    unit = checked(f"""int g() {{ return 0; }}
        int f(boolean p, boolean q, boolean r, int a, int b, int c) {{
          int x; {{ int y = {expr}; x = y; }}
          if (a >= c) {{}} else if (b < c) {{ x = a; }} else {{ x = b; }}
          return x;
        }}""")
    source = generate_source(unit.program)
    assert "--" not in source
    restored = checked(source)
    assert structure(restored.program.to_dict()) == structure(unit.program.to_dict())
    assert len(build_cfgs(restored)) == 2


def test_independent_boolean_returns_in_nested_blocks():
    unit = checked("""int first() { return 7; }
boolean f(boolean p, boolean q) {
  if (q) { {
    if (p) { return true; } else { return false; }
  } } else {
    if (p || q) { return false; } else { return true; }
  }
}""")
    before = unit.program.to_json()
    direct, inverse = propose(unit)
    assert unit.program.to_json() == before
    outer = unit.program.functions[1].body.statements[0]
    first = outer.then_block.statements[0].statements[0]
    second = outer.else_block.statements[0]
    for proposal, line in [(direct, 4), (inverse, 6)]:
        assert (proposal.rule, proposal.function_name, proposal.line, proposal.column) == (
            "boolean-return", "f", line, 4)
        assert proposal.status == "PENDING_B1" and not proposal.recommended
        assert structure(checked(proposal.source).program.functions[0].to_dict()) == structure(
            proposal.transformed.to_dict())
    one = direct.transformed.body.statements[0]
    two = inverse.transformed.body.statements[0]
    ret = one.then_block.statements[0].statements[0]
    assert ret.value is first.condition
    assert (ret.line, ret.column) == (direct.line, direct.column)
    assert one.else_block is outer.else_block
    assert two.then_block is outer.then_block
    negation = two.else_block.statements[0].value
    assert negation.operator is ast.UnaryOp.NOT and negation.operand is second.condition
    assert (negation.line, negation.column) == (inverse.line, inverse.column)


@pytest.mark.parametrize("body", [
    "if(p){return true;}else{return true;}",
    "if(p){return true;} return false;",
    "if(p){return p;}else{return false;}",
    "if(p){return true;}else{int n; return false;}",
    "if(p){int n; if(q){return true;}} return false;",
    "if(p){if(q){return true;}else{}} return false;",
    "if(p){if(q){return true;}}else{} return false;",
])
def test_near_misses(body):
    assert propose(checked(f"boolean f(boolean p, boolean q){{{body}}}")) == ()


def test_integer_literals_and_invalid_guard():
    assert propose(checked("int f(boolean p){if(p){return 1;}else{return 0;}}")) == ()
    raw = parse("boolean f(int x){if(x){return true;}else{return false;}}")
    errors = analyze(raw)
    assert isinstance(errors, tuple)
    for invalid in (raw, errors):
        with pytest.raises(TypeError, match="SemanticResult"):
            propose(invalid)


GUARDED = """int f(boolean enabled, int x) {
    if (enabled) { if (8 / x > 1) { return 1; } }
    return 0;
}"""


def run_guarded(fn, enabled, x):
    """Oráculo concreto limitado a las construcciones de GUARDED."""
    reads = []

    def evaluate(node):
        if isinstance(node, ast.VarRefNode):
            reads.append(node.name)
            return {"enabled": enabled, "x": x}[node.name]
        if isinstance(node, ast.LiteralNode):
            return node.value
        left = evaluate(node.left)
        if node.operator is ast.BinaryOp.AND:
            return left and evaluate(node.right)
        right = evaluate(node.right)
        if node.operator is ast.BinaryOp.DIVIDE:
            return int(left / right)
        assert node.operator is ast.BinaryOp.GREATER
        return left > right

    def execute(block):
        for stmt in block.statements:
            if isinstance(stmt, ast.ReturnStmtNode):
                return evaluate(stmt.value)
            if evaluate(stmt.condition):
                result = execute(stmt.then_block)
                if result is not None:
                    return result

    try:
        outcome = execute(fn.body)
    except ZeroDivisionError:
        outcome = "ArithmeticException"
    return outcome, reads


@pytest.mark.parametrize("enabled,x,outcome,reads", [
    (False, 0, 0, ["enabled"]), (True, 0, "ArithmeticException", ["enabled", "x"]),
    (True, 2, 1, ["enabled", "x"]), (True, 8, 0, ["enabled", "x"]),
])
def test_nested_guard_evaluation(enabled, x, outcome, reads):
    unit = checked(GUARDED)
    proposal, = propose(unit)
    outer = unit.program.functions[0].body.statements[0]
    inner, = outer.then_block.statements
    merged = proposal.transformed.body.statements[0]
    assert proposal.rule == "merge-nested-if"
    assert merged.then_block is inner.then_block
    assert merged.condition.left is outer.condition and merged.condition.right is inner.condition
    restored, = checked(proposal.source).program.functions
    for fn in (unit.program.functions[0], restored):
        assert run_guarded(fn, enabled, x) == (outcome, reads)


@pytest.mark.parametrize("result,recommended", [
    (EquivalenceResult(Verdict.EQUIVALENT, True), True),
    (EquivalenceResult(Verdict.UNKNOWN, False, reasons=("Tiempo agotado",)), False),
    (EquivalenceResult(Verdict.NON_EQUIVALENT, False, Counterexample(
        (True, 2), ConcreteReturn(1), ConcreteReturn(0))), False),
])
def test_comparator_decision_and_evidence(result, recommended):
    unit = checked("int before(){return 2;}\n" + GUARDED)
    calls = []

    def compare(original, transformed):
        calls.append((original, transformed))
        return result

    proposal, = propose(unit, compare)
    assert calls == [(build_cfgs(unit)[1], build_cfgs(checked(proposal.source))[0])]
    assert calls == [(proposal.original_cfg, proposal.transformed_cfg)]
    assert proposal.original_cfg != proposal.transformed_cfg
    assert proposal.comparison is result
    assert proposal.status == result.verdict.value
    assert proposal.recommended is recommended
