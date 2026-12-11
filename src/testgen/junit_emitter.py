"""Deterministic JUnit 5 regression test emitter backed by Java verification."""

from __future__ import annotations

import re

from src.contracts.ast_nodes import ValueType
from src.contracts.cfg_models import ControlFlowGraph
from src.contracts.symbolic_models import (
    ConcreteException,
    ConcreteOutcome,
    ConcreteReturn,
    Counterexample,
)
from src.semantics import SemanticResult

from .java_runner import (
    _InvalidTarget,
    _regenerate_target,
    _run_regenerated_method,
    format_java_literal,
    is_representable_in_java_int,
)
from .models import (
    GeneratedJUnitTest,
    MethodSignature,
    TestGenResult,
    TestGenStatus,
    _regression_method_name,
)


def _to_pascal_case(identifier: str) -> str:
    parts = [part for part in re.split(r"[^A-Za-z0-9]+", identifier) if part]
    if not parts:
        return "Generated"
    result = "".join(part[0].upper() + part[1:] for part in parts)
    if result[0].isdigit():
        return f"Method{result}"
    return result


def _describe_outcome(outcome: ConcreteOutcome) -> str:
    if isinstance(outcome, ConcreteReturn):
        return format_java_literal(outcome.value)
    if isinstance(outcome, ConcreteException):
        return outcome.exception_type
    return repr(outcome)


def emit_junit_source(
    counterexample: Counterexample,
    signature: MethodSignature,
    *,
    target_class_name: str = "Target",
) -> GeneratedJUnitTest:
    """Build deterministic JUnit 5 source using ``counterexample.original`` as oracle."""
    class_name = f"{_to_pascal_case(signature.function_name)}RegressionTest"
    file_name = f"{class_name}.java"
    args = ", ".join(
        format_java_literal(val, ptype)
        for val, ptype in zip(counterexample.inputs, signature.parameter_types)
    )
    orig_desc = _describe_outcome(counterexample.original)
    mod_desc = _describe_outcome(counterexample.modified)
    call_expr = f"target.{signature.function_name}({args})"

    if isinstance(counterexample.original, ConcreteReturn):
        assertion_import = "import static org.junit.jupiter.api.Assertions.assertEquals;"
        expected = format_java_literal(counterexample.original.value, signature.return_type)
        assertion_line = f"        assertEquals({expected}, {call_expr});"
    elif isinstance(counterexample.original, ConcreteException):
        assertion_import = "import static org.junit.jupiter.api.Assertions.assertThrows;"
        exc_type = counterexample.original.exception_type
        assertion_line = f"        assertThrows({exc_type}.class, () -> {call_expr});"
    else:
        raise TypeError(f"Unsupported oracle outcome: {type(counterexample.original).__name__}")

    content = (
        f"{assertion_import}\n"
        "import org.junit.jupiter.api.Test;\n"
        "\n"
        f"public class {class_name} {{\n"
        "\n"
        "    @Test\n"
        f"    void {_regression_method_name(class_name)}() {{\n"
        f"        // Counterexample inputs: ({args})\n"
        f"        // Reference (original) outcome: {orig_desc}\n"
        f"        // Modified outcome: {mod_desc}\n"
        f"        {target_class_name} target = new {target_class_name}();\n"
        f"{assertion_line}\n"
        "    }\n"
        "}\n"
    )
    return GeneratedJUnitTest(
        file_name=file_name,
        class_name=class_name,
        target_class_name=target_class_name,
        content=content,
    )


def signature_from_cfg(
    original_cfg: ControlFlowGraph,
    modified_cfg: ControlFlowGraph | None = None,
) -> MethodSignature:
    """Extract a ``MethodSignature`` from one or two CFGs."""
    return MethodSignature(
        function_name=original_cfg.function_name,
        parameter_types=tuple(param.value_type for param in original_cfg.parameters),
        return_type=original_cfg.return_type,
        modified_function_name=modified_cfg.function_name if modified_cfg is not None else None,
    )


def _check_java_representability(
    counterexample: Counterexample,
    signature: MethodSignature,
) -> tuple[str, ...]:
    issues: list[str] = []
    if len(counterexample.inputs) != len(signature.parameter_types):
        issues.append(
            f"Counterexample has {len(counterexample.inputs)} inputs, "
            f"but signature expects {len(signature.parameter_types)}"
        )
        return tuple(issues)

    for idx, (value, value_type) in enumerate(
        zip(counterexample.inputs, signature.parameter_types)
    ):
        if value_type is ValueType.INT and not is_representable_in_java_int(int(value)):
            issues.append(
                f"Input at position {idx} ({value}) is outside Java 32-bit int range "
                "[-2147483648, 2147483647]"
            )
    return tuple(issues)


def generate_regression_test(
    counterexample: Counterexample | None,
    signature: MethodSignature,
    original_source: str | SemanticResult,
    modified_source: str | SemanticResult,
    *,
    target_class_name: str = "Target",
    timeout_s: float = 10.0,
) -> TestGenResult:
    """Reproduce a witness in Java using MiniJava text or already checked units."""
    if counterexample is None:
        return TestGenResult(
            status=TestGenStatus.NO_COUNTEREXAMPLE,
            reproduced_in_java=False,
            diagnostics=("No counterexample provided; skipping JUnit 5 test generation.",),
        )

    rep_issues = _check_java_representability(counterexample, signature)
    if rep_issues:
        return TestGenResult(
            status=TestGenStatus.NOT_REPRESENTABLE_IN_JAVA,
            reproduced_in_java=False,
            counterexample=counterexample,
            diagnostics=rep_issues,
        )

    mod_name = signature.modified_function_name or signature.function_name
    try:
        original = _regenerate_target(original_source, "original", signature.function_name)
        modified = _regenerate_target(modified_source, "modified", mod_name)
    except _InvalidTarget as exc:
        return TestGenResult(
            status=TestGenStatus.COMPILATION_ERROR,
            reproduced_in_java=False,
            counterexample=counterexample,
            diagnostics=(str(exc),),
        )

    orig_run = _run_regenerated_method(
        original,
        signature.function_name,
        signature.parameter_types,
        signature.return_type,
        counterexample.inputs,
        class_name=target_class_name,
        timeout_s=timeout_s,
    )
    if orig_run.status != "OK" or orig_run.outcome is None:
        status = (
            TestGenStatus.COMPILATION_ERROR
            if orig_run.status == "COMPILATION_ERROR"
            else TestGenStatus.INFRASTRUCTURE_ERROR
        )
        return TestGenResult(
            status=status,
            reproduced_in_java=False,
            counterexample=counterexample,
            diagnostics=(f"original: {orig_run.diagnostic or orig_run.status}",),
        )

    mod_run = _run_regenerated_method(
        modified,
        mod_name,
        signature.parameter_types,
        signature.return_type,
        counterexample.inputs,
        class_name=target_class_name,
        timeout_s=timeout_s,
    )
    if mod_run.status != "OK" or mod_run.outcome is None:
        status = (
            TestGenStatus.COMPILATION_ERROR
            if mod_run.status == "COMPILATION_ERROR"
            else TestGenStatus.INFRASTRUCTURE_ERROR
        )
        return TestGenResult(
            status=status,
            reproduced_in_java=False,
            counterexample=counterexample,
            java_original=orig_run.outcome,
            diagnostics=(f"modified: {mod_run.diagnostic or mod_run.status}",),
        )

    java_orig = orig_run.outcome
    java_mod = mod_run.outcome
    divergence_notes: list[str] = []
    if java_orig != counterexample.original:
        divergence_notes.append(
            f"Java original outcome ({_describe_outcome(java_orig)}) differs from "
            f"mathematical model ({_describe_outcome(counterexample.original)})"
        )
    if java_mod != counterexample.modified:
        divergence_notes.append(
            f"Java modified outcome ({_describe_outcome(java_mod)}) differs from "
            f"mathematical model ({_describe_outcome(counterexample.modified)})"
        )
    if java_orig == java_mod:
        divergence_notes.append(
            f"Java produced identical outcomes ({_describe_outcome(java_orig)}) for both versions"
        )

    if divergence_notes:
        return TestGenResult(
            status=TestGenStatus.JAVA_DIVERGED,
            reproduced_in_java=False,
            counterexample=counterexample,
            java_original=java_orig,
            java_modified=java_mod,
            diagnostics=tuple(divergence_notes),
        )

    generated = emit_junit_source(
        counterexample,
        signature,
        target_class_name=target_class_name,
    )
    return TestGenResult(
        status=TestGenStatus.GENERATED,
        reproduced_in_java=True,
        counterexample=counterexample,
        java_original=java_orig,
        java_modified=java_mod,
        test=generated,
    )
