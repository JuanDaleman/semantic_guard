"""JUnit 5 regression test generator and Java concrete reproduction verifier."""

from .java_runner import (
    find_jdk_binaries,
    find_junit_console_jar,
    format_java_literal,
    run_java_method,
    verify_junit_test,
    wrap_target_class,
)
from .junit_emitter import (
    emit_junit_source,
    generate_regression_test,
    signature_from_cfg,
)
from .models import (
    GeneratedJUnitTest,
    JavaExecutionOutcome,
    JUnitRunResult,
    JUnitRunStatus,
    MethodSignature,
    TestGenResult,
    TestGenStatus,
)

__all__ = [
    "GeneratedJUnitTest",
    "JUnitRunResult",
    "JUnitRunStatus",
    "JavaExecutionOutcome",
    "MethodSignature",
    "TestGenResult",
    "TestGenStatus",
    "emit_junit_source",
    "find_jdk_binaries",
    "find_junit_console_jar",
    "format_java_literal",
    "generate_regression_test",
    "run_java_method",
    "signature_from_cfg",
    "verify_junit_test",
    "wrap_target_class",
]
