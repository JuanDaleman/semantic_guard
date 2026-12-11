"""Unit tests for B2: Java concrete reproduction and JUnit 5 test generation."""

from dataclasses import replace

import pytest

from src.contracts.ast_nodes import ValueType
from src.contracts.symbolic_models import (
    ConcreteException,
    ConcreteReturn,
    Counterexample,
)
from src.testgen import (
    emit_junit_source,
    JUnitRunStatus,
    MethodSignature,
    TestGenResult,
    TestGenStatus,
    generate_regression_test,
    run_java_method,
    verify_junit_test,
)
from src.testgen import java_runner


ADULT_V1 = "boolean isAdult(int age) { return age >= 18; }"
ADULT_V2 = "boolean isAdult(int age) { return age > 18; }"
ADULT_WITNESS = Counterexample((18,), ConcreteReturn(True), ConcreteReturn(False))
ADULT_SIGNATURE = MethodSignature("isAdult", (ValueType.INT,), ValueType.BOOLEAN)


@pytest.mark.parametrize(
    ("source", "stage"),
    [
        ("public " + ADULT_V1, "syntax"),  # javac accepts this method modifier
        ("boolean isAdult(int age) { return age; }", "semantic"),
    ],
)
def test_b2_rejects_invalid_target_before_calling_javac(monkeypatch, source, stage):
    def unexpected_process(*args, **kwargs):
        pytest.fail(f"Invalid MiniJava reached a subprocess: {args!r}")

    monkeypatch.setattr(java_runner.subprocess, "run", unexpected_process)
    generated = emit_junit_source(ADULT_WITNESS, ADULT_SIGNATURE)

    single = run_java_method(source, "isAdult", (ValueType.INT,), ValueType.BOOLEAN, (18,))
    assert single.status == "COMPILATION_ERROR"
    assert single.diagnostic and f"target: {stage}" in single.diagnostic

    for original, modified, version in ((source, ADULT_V2, "original"), (ADULT_V1, source, "modified")):
        pair = generate_regression_test(ADULT_WITNESS, ADULT_SIGNATURE, original, modified)
        assert pair.status is TestGenStatus.COMPILATION_ERROR
        assert pair.diagnostics and f"{version}: {stage}" in pair.diagnostics[0]

    junit = verify_junit_test(generated, source)
    assert junit.status is JUnitRunStatus.COMPILATION_ERROR
    assert junit.diagnostic and f"target: {stage}" in junit.diagnostic


@pytest.mark.parametrize(
    ("body", "status", "detail"),
    [
        pytest.param("", JUnitRunStatus.INFRASTRUCTURE_ERROR, "No tests found", id="empty"),
        pytest.param(
            "@Disabled @Test void regressionForIsAdult() {}",
            JUnitRunStatus.INFRASTRUCTURE_ERROR, "did not run", id="disabled",
        ),
        pytest.param(
            "@Test void anotherTest() {}",
            JUnitRunStatus.INFRASTRUCTURE_ERROR, "did not run", id="unrelated-pass",
        ),
        pytest.param(
            "@Test void anotherTest() { fail(); }",
            JUnitRunStatus.INFRASTRUCTURE_ERROR, "did not run", id="unrelated-failure",
        ),
        pytest.param(
            "@Test void regressionForIsAdult() { assumeTrue(false); }",
            JUnitRunStatus.INFRASTRUCTURE_ERROR, "did not run to completion", id="aborted",
        ),
        pytest.param(
            "@BeforeEach void setup() { fail(\"setup failed\"); }"
            "@Test void regressionForIsAdult() {}",
            JUnitRunStatus.INFRASTRUCTURE_ERROR, "setup failed", id="setup-assertion",
        ),
        pytest.param(
            "@Test void regressionForIsAdult() { throw new IllegalStateException(\"unexpected\"); }",
            JUnitRunStatus.INFRASTRUCTURE_ERROR, "unexpected", id="test-error",
        ),
        pytest.param(
            "@Test void regressionForIsAdult() {} @Test void anotherTest() { fail(); }",
            JUnitRunStatus.PASSED, "passed", id="expected-pass",
        ),
        pytest.param(
            "@Test void regressionForIsAdult() { assertEquals(true, new Target().isAdult(17)); }",
            JUnitRunStatus.ASSERTION_FAILED, "expected: <true> but was: <false>",
            id="expected-assertion",
        ),
    ],
)
def test_junit_runner_classifies_the_expected_test(body, status, detail):
    generated = emit_junit_source(ADULT_WITNESS, ADULT_SIGNATURE)
    generated = replace(
        generated,
        content=(
            "import org.junit.jupiter.api.*;\n"
            "import static org.junit.jupiter.api.Assertions.*;\n"
            "import static org.junit.jupiter.api.Assumptions.*;\n"
            f"public class {generated.class_name} {{ {body} }}\n"
        ),
    )

    result = verify_junit_test(generated, ADULT_V1)

    assert result.status is status, result
    assert result.diagnostic and "IsAdultRegressionTest#regressionForIsAdult()" in result.diagnostic
    assert detail in result.diagnostic
    if not body:
        assert result.exit_code == 2


def test_junit_reports_compilation_failure_of_the_test_artifact():
    generated = emit_junit_source(ADULT_WITNESS, ADULT_SIGNATURE)
    broken = replace(generated, content=generated.content.replace("target.isAdult(18)", "???"))

    result = verify_junit_test(broken, ADULT_V1)

    assert result.status is JUnitRunStatus.COMPILATION_ERROR
    assert result.exit_code > 0
    assert result.diagnostic and generated.file_name in result.diagnostic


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
