"""Integration tests for B2.3: Java reproduction and JUnit 5 tests on loops."""

from src.cfg import build_cfgs
from src.contracts import ast_nodes as ast
from src.contracts.symbolic_models import (
    ConcreteException,
    ConcreteReturn,
    Counterexample,
    Verdict,
)
from src.parser import parse
from src.semantics import SemanticResult, analyze
from src.solver import compare
from src.testgen import (
    JUnitRunStatus,
    TestGenStatus,
    generate_regression_test,
    signature_from_cfg,
    verify_junit_test,
)


def checked(source: str) -> SemanticResult:
    parsed = parse(source)
    assert isinstance(parsed, ast.ProgramNode), parsed
    result = analyze(parsed)
    assert isinstance(result, SemanticResult), result
    return result


def test_plan_acceptance_for_loop_junit5_passes_v1_and_fails_v2():
    v1_src = "int f() { int x = 0; for (int i = 0; i < 2; i = i + 1) { x = x + 1; } return x; }"
    v2_src = "int f() { int x = 0; for (int i = 0; i < 1; i = i + 1) { x = x + 1; } return x; }"

    sem1 = checked(v1_src)
    sem2 = checked(v2_src)
    cfg1, = build_cfgs(sem1)
    cfg2, = build_cfgs(sem2)

    eq = compare(cfg1, cfg2, max_loop_iterations=2)
    assert eq.verdict is Verdict.NON_EQUIVALENT
    assert eq.counterexample is not None
    assert eq.counterexample.inputs == ()
    assert eq.counterexample.original == ConcreteReturn(2)
    assert eq.counterexample.modified == ConcreteReturn(1)

    gen = generate_regression_test(eq.counterexample, signature_from_cfg(cfg1, cfg2), sem1, sem2)
    assert gen.status is TestGenStatus.GENERATED, gen
    assert gen.reproduced_in_java is True
    assert gen.test is not None
    assert "assertEquals(2, target.f());" in gen.test.content

    assert verify_junit_test(gen.test, sem1).status is JUnitRunStatus.PASSED
    assert verify_junit_test(gen.test, sem2).status is JUnitRunStatus.ASSERTION_FAILED


def test_parameterized_while_loop_junit5_passes_v1_and_fails_v2():
    v1_src = """
    int sumUp(int n) {
        int s = 0;
        int i = 1;
        while (i <= n) {
            s = s + i;
            i = i + 1;
        }
        return s;
    }
    """
    v2_src = """
    int sumUp(int n) {
        int s = 0;
        int i = 1;
        while (i < n) {
            s = s + i;
            i = i + 1;
        }
        return s;
    }
    """
    sem1 = checked(v1_src)
    sem2 = checked(v2_src)
    cfg1, = build_cfgs(sem1)
    cfg2, = build_cfgs(sem2)

    eq = compare(cfg1, cfg2, max_loop_iterations=2)
    assert eq.verdict is Verdict.NON_EQUIVALENT
    assert eq.counterexample is not None

    gen = generate_regression_test(eq.counterexample, signature_from_cfg(cfg1, cfg2), sem1, sem2)
    assert gen.status is TestGenStatus.GENERATED, gen
    assert gen.reproduced_in_java is True
    assert gen.test is not None

    assert verify_junit_test(gen.test, sem1).status is JUnitRunStatus.PASSED
    assert verify_junit_test(gen.test, sem2).status is JUnitRunStatus.ASSERTION_FAILED


def test_loop_guard_exception_junit5_assert_throws():
    v1_src = "int guardDiv(int d) { while (10 / d > 1) { return 1; } return 0; }"
    v2_src = "int guardDiv(int d) { if (d == 0) { return 0; } while (10 / d > 1) { return 1; } return 0; }"

    sem1 = checked(v1_src)
    sem2 = checked(v2_src)
    cfg1, = build_cfgs(sem1)
    cfg2, = build_cfgs(sem2)

    eq = compare(cfg1, cfg2, max_loop_iterations=1)
    assert eq.verdict is Verdict.NON_EQUIVALENT
    assert eq.counterexample is not None
    assert eq.counterexample.inputs == (0,)
    assert eq.counterexample.original == ConcreteException("java.lang.ArithmeticException")
    assert eq.counterexample.modified == ConcreteReturn(0)

    gen = generate_regression_test(eq.counterexample, signature_from_cfg(cfg1, cfg2), sem1, sem2)
    assert gen.status is TestGenStatus.GENERATED, gen
    assert gen.test is not None
    assert "assertThrows(java.lang.ArithmeticException.class, () -> target.guardDiv(0));" in gen.test.content

    assert verify_junit_test(gen.test, sem1).status is JUnitRunStatus.PASSED
    assert verify_junit_test(gen.test, sem2).status is JUnitRunStatus.ASSERTION_FAILED


def test_infinite_loop_respects_java_timeout():
    v1_src = "int spin() { while (true) { } }"
    v2_src = "int spin() { return 0; }"
    sem1 = checked(v1_src)
    sem2 = checked(v2_src)
    cfg1, = build_cfgs(sem1)
    cfg2, = build_cfgs(sem2)

    fake_witness = Counterexample((), ConcreteReturn(1), ConcreteReturn(0))
    gen = generate_regression_test(
        fake_witness,
        signature_from_cfg(cfg1, cfg2),
        sem1,
        sem2,
        timeout_s=1.0,
    )
    assert gen.status is TestGenStatus.INFRASTRUCTURE_ERROR
    assert gen.reproduced_in_java is False
    assert gen.test is None
    assert any("timed out" in d.lower() for d in gen.diagnostics)
