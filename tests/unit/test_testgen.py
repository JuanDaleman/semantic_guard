"""Unit tests for B2: Java concrete reproduction and JUnit 5 test generation."""

from src.contracts.ast_nodes import ValueType
from src.contracts.symbolic_models import (
    ConcreteException,
    ConcreteReturn,
    Counterexample,
)
from src.testgen import (
    JUnitRunStatus,
    MethodSignature,
    TestGenResult,
    TestGenStatus,
    generate_regression_test,
    verify_junit_test,
)


def test_is_adult_generates_junit5_passes_v1_and_fails_v2():
    v1 = "boolean isAdult(int age) { return age >= 18; }"
    v2 = "boolean isAdult(int age) { return age > 18; }"
    witness = Counterexample((18,), ConcreteReturn(True), ConcreteReturn(False))
    sig = MethodSignature("isAdult", (ValueType.INT,), ValueType.BOOLEAN)

    result = generate_regression_test(witness, sig, v1, v2)
    assert result.status is TestGenStatus.GENERATED
    assert result.reproduced_in_java is True
    assert result.test is not None
    assert result.test.file_name == "IsAdultRegressionTest.java"
    assert "assertEquals(true, target.isAdult(18));" in result.test.content

    # Deterministic output
    again = generate_regression_test(witness, sig, v1, v2)
    assert again.test == result.test

    # Same JUnit 5 test passes against v1 and fails by assertion against v2
    v1_run = verify_junit_test(result.test, v1)
    assert v1_run.status is JUnitRunStatus.PASSED, v1_run
    v2_run = verify_junit_test(result.test, v2)
    assert v2_run.status is JUnitRunStatus.ASSERTION_FAILED, v2_run

    # Full TestGenResult serializes cleanly
    assert TestGenResult.from_json(result.to_json()) == result


def test_exception_oracle_uses_assert_throws_and_verifies_in_junit5():
    v1 = "int divide(int x) { return 10 / x; }"
    v2 = "int divide(int x) { if (x == 0) { return 0; } return 10 / x; }"
    witness = Counterexample(
        (0,),
        ConcreteException("java.lang.ArithmeticException"),
        ConcreteReturn(0),
    )
    sig = MethodSignature("divide", (ValueType.INT,), ValueType.INT)

    result = generate_regression_test(witness, sig, v1, v2)
    assert result.status is TestGenStatus.GENERATED
    assert result.reproduced_in_java is True
    assert result.test is not None
    assert "assertThrows(java.lang.ArithmeticException.class, () -> target.divide(0));" in result.test.content

    v1_run = verify_junit_test(result.test, v1)
    assert v1_run.status is JUnitRunStatus.PASSED, v1_run
    v2_run = verify_junit_test(result.test, v2)
    assert v2_run.status is JUnitRunStatus.ASSERTION_FAILED, v2_run


def test_integer_min_value_literal_compiles_and_runs_in_junit5():
    v1 = "boolean isMin(int x) { return x == -2147483648; }"
    v2 = "boolean isMin(int x) { return false; }"
    witness = Counterexample((-2147483648,), ConcreteReturn(True), ConcreteReturn(False))
    sig = MethodSignature("isMin", (ValueType.INT,), ValueType.BOOLEAN)

    result = generate_regression_test(witness, sig, v1, v2)
    assert result.status is TestGenStatus.GENERATED
    assert result.test is not None
    assert "Integer.MIN_VALUE" in result.test.content
    assert verify_junit_test(result.test, v1).status is JUnitRunStatus.PASSED
    assert verify_junit_test(result.test, v2).status is JUnitRunStatus.ASSERTION_FAILED


def test_unrepresentable_input_omits_test_and_keeps_witness():
    v1 = "boolean huge(int x) { return x > 2147483647; }"
    v2 = "boolean huge(int x) { return false; }"
    witness = Counterexample((2147483648,), ConcreteReturn(True), ConcreteReturn(False))
    sig = MethodSignature("huge", (ValueType.INT,), ValueType.BOOLEAN)

    result = generate_regression_test(witness, sig, v1, v2)
    assert result.status is TestGenStatus.NOT_REPRESENTABLE_IN_JAVA
    assert result.reproduced_in_java is False
    assert result.test is None
    assert result.counterexample == witness
    assert result.diagnostics


def test_java_32bit_overflow_divergence_omits_test_and_preserves_diagnostic():
    # In Z, 2147483647 + 1 == 2147483648 != -2147483648.
    # In Java 32-bit int, 2147483647 + 1 wraps to -2147483648, matching v2!
    v1 = "int inc(int x) { return x + 1; }"
    v2 = "int inc(int x) { return -2147483648; }"
    witness = Counterexample(
        (2147483647,),
        ConcreteReturn(2147483648),
        ConcreteReturn(-2147483648),
    )
    sig = MethodSignature("inc", (ValueType.INT,), ValueType.INT)

    result = generate_regression_test(witness, sig, v1, v2)
    assert result.status is TestGenStatus.JAVA_DIVERGED
    assert result.reproduced_in_java is False
    assert result.test is None
    assert result.counterexample == witness
    assert result.java_original == ConcreteReturn(-2147483648)
    assert result.java_modified == ConcreteReturn(-2147483648)
    assert result.diagnostics


def test_missing_counterexample_returns_no_counterexample():
    sig = MethodSignature("f", (ValueType.INT,), ValueType.INT)
    result = generate_regression_test(None, sig, "int f(int x){return x;}", "int f(int x){return x;}")
    assert result.status is TestGenStatus.NO_COUNTEREXAMPLE
    assert result.reproduced_in_java is False
    assert result.test is None


def test_distinguishes_compilation_error_from_assertion_failure():
    v1 = "boolean isAdult(int age) { return age >= 18; }"
    v2 = "boolean isAdult(int age) { return age > 18; }"
    broken = "boolean isAdult(int age) { return age >>> ; }"
    witness = Counterexample((18,), ConcreteReturn(True), ConcreteReturn(False))
    sig = MethodSignature("isAdult", (ValueType.INT,), ValueType.BOOLEAN)

    broken_gen = generate_regression_test(witness, sig, v1, broken)
    assert broken_gen.status is TestGenStatus.COMPILATION_ERROR
    assert broken_gen.test is None

    valid_gen = generate_regression_test(witness, sig, v1, v2)
    assert valid_gen.test is not None
    broken_run = verify_junit_test(valid_gen.test, broken)
    assert broken_run.status is JUnitRunStatus.COMPILATION_ERROR
