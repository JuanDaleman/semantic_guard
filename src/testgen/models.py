"""Data models for Java reproduction and JUnit 5 regression test generation."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from src.contracts._json import JsonModel
from src.contracts.ast_nodes import ValueType
from src.contracts.symbolic_models import ConcreteOutcome, Counterexample


class TestGenStatus(str, Enum):
    __test__ = False
    GENERATED = "GENERATED"
    NO_COUNTEREXAMPLE = "NO_COUNTEREXAMPLE"
    NOT_REPRESENTABLE_IN_JAVA = "NOT_REPRESENTABLE_IN_JAVA"
    JAVA_DIVERGED = "JAVA_DIVERGED"
    COMPILATION_ERROR = "COMPILATION_ERROR"
    INFRASTRUCTURE_ERROR = "INFRASTRUCTURE_ERROR"


class JUnitRunStatus(str, Enum):
    PASSED = "PASSED"
    ASSERTION_FAILED = "ASSERTION_FAILED"
    COMPILATION_ERROR = "COMPILATION_ERROR"
    INFRASTRUCTURE_ERROR = "INFRASTRUCTURE_ERROR"


@dataclass(frozen=True)
class MethodSignature(JsonModel):
    function_name: str
    parameter_types: tuple[ValueType, ...]
    return_type: ValueType
    modified_function_name: str | None = None


def _regression_method_name(class_name: str) -> str:
    return f"regressionFor{class_name.removesuffix('RegressionTest')}"


@dataclass(frozen=True)
class GeneratedJUnitTest(JsonModel):
    file_name: str
    class_name: str
    target_class_name: str
    content: str


@dataclass(frozen=True)
class JavaExecutionOutcome(JsonModel):
    status: str
    outcome: ConcreteOutcome | None = None
    diagnostic: str | None = None


@dataclass(frozen=True)
class TestGenResult(JsonModel):
    __test__ = False
    status: TestGenStatus
    reproduced_in_java: bool
    counterexample: Counterexample | None = None
    java_original: ConcreteOutcome | None = None
    java_modified: ConcreteOutcome | None = None
    test: GeneratedJUnitTest | None = None
    diagnostics: tuple[str, ...] = ()


@dataclass(frozen=True)
class JUnitRunResult(JsonModel):
    status: JUnitRunStatus
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    diagnostic: str | None = None
