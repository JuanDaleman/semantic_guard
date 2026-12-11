"""Isolated JDK compilation and execution helpers for Java reproduction and JUnit 5."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from src.contracts.ast_nodes import ProgramNode, ValueType
from src.contracts.symbolic_models import ConcreteException, ConcreteReturn
from src.parser import parse
from src.semantics import SemanticResult, analyze
from src.transformer import generate_source

from .models import (
    GeneratedJUnitTest,
    JavaExecutionOutcome,
    JUnitRunResult,
    JUnitRunStatus,
    _regression_method_name,
)

JAVA_INT_MIN = -2_147_483_648
JAVA_INT_MAX = 2_147_483_647

_RETURN_PREFIX = "__SG_RETURN__:"
_EXCEPTION_PREFIX = "__SG_EXCEPTION__:"


def format_java_literal(value: int | bool, value_type: ValueType | None = None) -> str:
    """Format a Python int/bool as a valid Java literal (handling Integer.MIN_VALUE)."""
    is_bool = (value_type is ValueType.BOOLEAN) if value_type is not None else (type(value) is bool)
    if is_bool:
        return "true" if value else "false"
    int_val = int(value)
    if int_val == JAVA_INT_MIN:
        return "Integer.MIN_VALUE"
    return str(int_val)


def is_representable_in_java_int(value: int) -> bool:
    return JAVA_INT_MIN <= value <= JAVA_INT_MAX


def find_jdk_binaries() -> tuple[Path, Path] | None:
    """Locate ``javac`` and ``java`` executables across PATH, JAVA_HOME and Homebrew."""
    candidates: list[Path] = []
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        candidates.append(Path(java_home) / "bin")

    javac_path = shutil.which("javac")
    java_path = shutil.which("java")
    if javac_path and java_path:
        # On macOS /usr/bin/javac is a stub that fails when no system JDK is registered.
        if _binary_works(Path(javac_path)) and _binary_works(Path(java_path)):
            return Path(javac_path), Path(java_path)

    for prefix in (
        Path("/opt/homebrew/opt"),
        Path("/usr/local/opt"),
        Path("/Library/Java/JavaVirtualMachines"),
    ):
        if not prefix.exists():
            continue
        if prefix.name == "JavaVirtualMachines":
            for jdk_dir in sorted(prefix.glob("*.jdk"), reverse=True):
                candidates.append(jdk_dir / "Contents" / "Home" / "bin")
        else:
            for opt_dir in sorted(prefix.glob("openjdk*"), reverse=True):
                candidates.append(opt_dir / "bin")

    for bin_dir in candidates:
        jc = bin_dir / "javac"
        jv = bin_dir / "java"
        if jc.is_file() and jv.is_file() and _binary_works(jc) and _binary_works(jv):
            return jc, jv
    return None


def _binary_works(binary: Path) -> bool:
    try:
        proc = subprocess.run(
            [str(binary), "-version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return proc.returncode == 0
    except Exception:
        return False


def find_junit_console_jar(explicit_jar: str | Path | None = None) -> Path | None:
    """Locate ``junit-platform-console-standalone*.jar`` if present."""
    if explicit_jar is not None:
        path = Path(explicit_jar)
        return path if path.is_file() else None

    env_jar = os.environ.get("JUNIT_CONSOLE_JAR")
    if env_jar:
        path = Path(env_jar)
        if path.is_file():
            return path

    repo_root = Path(__file__).resolve().parents[2]
    search_dirs = (
        repo_root / ".venv" / "tools",
        repo_root / ".tools",
        Path.home() / ".cache" / "semantic_guard" / "tools",
    )
    for directory in search_dirs:
        if directory.is_dir():
            matches = sorted(directory.glob("junit-platform-console-standalone*.jar"), reverse=True)
            if matches:
                return matches[0]
    return None


def wrap_target_class(source: str, class_name: str = "Target") -> str:
    """Wrap bare MiniJava method source(s) inside a package-visible Java class."""
    indented = "\n".join(f"    {line}" if line.strip() else "" for line in source.splitlines())
    return f"public class {class_name} {{\n{indented}\n}}\n"


class _InvalidTarget(ValueError):
    pass


def _regenerate_target(
    source: str | SemanticResult,
    version: str,
    function_name: str | None = None,
) -> str:
    """Regenerate a selected method, or the unit that a JUnit test calls."""
    checked = source
    if isinstance(source, str):
        parsed = parse(source)
        checked = analyze(parsed) if isinstance(parsed, ProgramNode) else parsed
        if not isinstance(checked, SemanticResult):
            raise _InvalidTarget("\n".join(
                f"{version}: {issue.phase} ({issue.line}:{issue.column}): {issue.message}"
                for issue in checked
            ))

    if function_name is None:
        return generate_source(checked.program)
    for method in checked.program.functions:
        if method.name == function_name:
            return generate_source(method)
    raise _InvalidTarget(f"{version}: selection: method {function_name!r} was not found")


def _build_driver(
    class_name: str,
    function_name: str,
    inputs: tuple[int | bool, ...],
    parameter_types: tuple[ValueType, ...],
    return_type: ValueType,
) -> str:
    args = ", ".join(
        format_java_literal(val, ptype) for val, ptype in zip(inputs, parameter_types)
    )
    java_ret = return_type.value
    return (
        "public class SemanticGuardDriver {\n"
        "    public static void main(String[] args) {\n"
        f"        {class_name} target = new {class_name}();\n"
        "        try {\n"
        f"            {java_ret} result = target.{function_name}({args});\n"
        f'            System.out.println("{_RETURN_PREFIX}" + result);\n'
        "        } catch (Throwable t) {\n"
        f'            System.out.println("{_EXCEPTION_PREFIX}" + t.getClass().getName());\n'
        "        }\n"
        "    }\n"
        "}\n"
    )


def run_java_method(
    source: str,
    function_name: str,
    parameter_types: tuple[ValueType, ...],
    return_type: ValueType,
    inputs: tuple[int | bool, ...],
    *,
    class_name: str = "Target",
    timeout_s: float = 10.0,
) -> JavaExecutionOutcome:
    """Compile and run one MiniJava method in an isolated temporary directory."""
    try:
        regenerated = _regenerate_target(source, "target", function_name)
    except _InvalidTarget as exc:
        return JavaExecutionOutcome("COMPILATION_ERROR", diagnostic=str(exc))
    return _run_regenerated_method(
        regenerated, function_name, parameter_types, return_type, inputs,
        class_name=class_name, timeout_s=timeout_s,
    )


def _run_regenerated_method(
    regenerated: str,
    function_name: str,
    parameter_types: tuple[ValueType, ...],
    return_type: ValueType,
    inputs: tuple[int | bool, ...],
    *,
    class_name: str,
    timeout_s: float,
) -> JavaExecutionOutcome:
    binaries = find_jdk_binaries()
    if binaries is None:
        return JavaExecutionOutcome(
            status="INFRASTRUCTURE_ERROR",
            diagnostic="No working JDK (javac/java) found on PATH, JAVA_HOME, or Homebrew",
        )
    javac_bin, java_bin = binaries

    with tempfile.TemporaryDirectory(prefix="sg_java_") as tmp:
        workdir = Path(tmp)
        target_file = workdir / f"{class_name}.java"
        driver_file = workdir / "SemanticGuardDriver.java"
        target_file.write_text(wrap_target_class(regenerated, class_name), encoding="utf-8")
        driver_file.write_text(
            _build_driver(class_name, function_name, inputs, parameter_types, return_type),
            encoding="utf-8",
        )

        try:
            compile_proc = subprocess.run(
                [str(javac_bin), "-encoding", "UTF-8", str(target_file), str(driver_file)],
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return JavaExecutionOutcome(
                status="INFRASTRUCTURE_ERROR",
                diagnostic=f"javac timed out after {timeout_s}s",
            )

        if compile_proc.returncode != 0:
            err = (compile_proc.stderr or compile_proc.stdout).strip()
            return JavaExecutionOutcome(
                status="COMPILATION_ERROR",
                diagnostic=f"Java compilation failed: {err}",
            )

        try:
            run_proc = subprocess.run(
                [str(java_bin), "-Xmx128m", "-cp", str(workdir), "SemanticGuardDriver"],
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return JavaExecutionOutcome(
                status="INFRASTRUCTURE_ERROR",
                diagnostic=f"Java execution timed out after {timeout_s}s",
            )

        if run_proc.returncode != 0:
            err = (run_proc.stderr or run_proc.stdout).strip()
            return JavaExecutionOutcome(
                status="INFRASTRUCTURE_ERROR",
                diagnostic=f"Java driver exited with code {run_proc.returncode}: {err}",
            )

        for line in reversed(run_proc.stdout.splitlines()):
            if line.startswith(_RETURN_PREFIX):
                raw = line[len(_RETURN_PREFIX) :].strip()
                if return_type is ValueType.BOOLEAN:
                    if raw not in ("true", "false"):
                        return JavaExecutionOutcome(
                            status="INFRASTRUCTURE_ERROR",
                            diagnostic=f"Unexpected boolean output from JVM: {raw!r}",
                        )
                    return JavaExecutionOutcome("OK", ConcreteReturn(raw == "true"))
                try:
                    return JavaExecutionOutcome("OK", ConcreteReturn(int(raw)))
                except ValueError:
                    return JavaExecutionOutcome(
                        status="INFRASTRUCTURE_ERROR",
                        diagnostic=f"Unexpected integer output from JVM: {raw!r}",
                    )
            if line.startswith(_EXCEPTION_PREFIX):
                exc_name = line[len(_EXCEPTION_PREFIX) :].strip()
                return JavaExecutionOutcome("OK", ConcreteException(exc_name))

        return JavaExecutionOutcome(
            status="INFRASTRUCTURE_ERROR",
            diagnostic=f"Driver produced no structured outcome. stdout={run_proc.stdout!r}",
        )


def _read_junit_result(
    report: Path, class_name: str, run: subprocess.CompletedProcess[str],
) -> JUnitRunResult:
    method_name = _regression_method_name(class_name)
    identity = f"{class_name}#{method_name}()"

    def result(status: JUnitRunStatus, detail: str) -> JUnitRunResult:
        return JUnitRunResult(status, run.returncode, run.stdout, run.stderr, f"{identity}: {detail}")

    try:
        suite = ET.parse(report).getroot()
    except (OSError, ET.ParseError) as exc:
        return result(JUnitRunStatus.INFRASTRUCTURE_ERROR, f"Cannot read JUnit report: {exc}")

    cases = suite.findall("testcase")
    if not cases:
        return result(JUnitRunStatus.INFRASTRUCTURE_ERROR, "No tests found")

    expected = [
        case for case in cases
        if case.get("classname") == class_name and case.get("name") == f"{method_name}()"
    ]
    if not expected:
        return result(JUnitRunStatus.INFRASTRUCTURE_ERROR, "Expected test did not run")
    if len(expected) != 1:
        return result(JUnitRunStatus.INFRASTRUCTURE_ERROR, "Multiple results for the expected test")

    test = expected[0]
    skipped = test.find("skipped")
    if skipped is not None:
        reason = skipped.get("message") or skipped.text or "skipped"
        return result(
            JUnitRunStatus.INFRASTRUCTURE_ERROR,
            f"Expected test did not run to completion: {reason}",
        )

    failure = test.find("failure")
    error = test.find("error")
    if failure is None and error is None:
        return result(JUnitRunStatus.PASSED, "Expected test passed")

    problem = failure if failure is not None else error
    detail = problem.get("message") or problem.get("type") or "unknown failure"
    # JUnit can attach a lifecycle assertion to the test case. Require a frame
    # from the test body in the primary assertion's stack, before any nested causes.
    if failure is not None:
        frame = f"at {class_name}.{method_name}("
        for line in (failure.text or "").splitlines():
            line = line.strip()
            if line.startswith(("Caused by:", "Suppressed:")):
                break
            if line.startswith(frame):
                return result(JUnitRunStatus.ASSERTION_FAILED, detail)

    return result(JUnitRunStatus.INFRASTRUCTURE_ERROR, f"JUnit test execution error: {detail}")


def verify_junit_test(
    generated_test: GeneratedJUnitTest,
    target_source: str,
    *,
    junit_jar: str | Path | None = None,
    timeout_s: float = 15.0,
) -> JUnitRunResult:
    """Compile and execute a generated JUnit 5 test against a target MiniJava source."""
    try:
        regenerated = _regenerate_target(target_source, "target")
    except _InvalidTarget as exc:
        return JUnitRunResult(JUnitRunStatus.COMPILATION_ERROR, -1, diagnostic=str(exc))

    binaries = find_jdk_binaries()
    if binaries is None:
        return JUnitRunResult(
            status=JUnitRunStatus.INFRASTRUCTURE_ERROR,
            exit_code=-1,
            diagnostic="No working JDK (javac/java) found",
        )
    jar_path = find_junit_console_jar(junit_jar)
    if jar_path is None:
        return JUnitRunResult(
            status=JUnitRunStatus.INFRASTRUCTURE_ERROR,
            exit_code=-1,
            diagnostic="junit-platform-console-standalone JAR not found (set JUNIT_CONSOLE_JAR)",
        )
    jar_path = jar_path.resolve()
    javac_bin, java_bin = binaries

    with tempfile.TemporaryDirectory(prefix="sg_junit_") as tmp:
        workdir = Path(tmp)
        target_file = workdir / f"{generated_test.target_class_name}.java"
        test_file = workdir / generated_test.file_name
        target_file.write_text(
            wrap_target_class(regenerated, generated_test.target_class_name),
            encoding="utf-8",
        )
        test_file.write_text(generated_test.content, encoding="utf-8")

        try:
            comp = subprocess.run(
                [
                    str(javac_bin), "-encoding", "UTF-8", "-cp", str(jar_path),
                    str(target_file), str(test_file),
                ],
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return JUnitRunResult(
                status=JUnitRunStatus.INFRASTRUCTURE_ERROR,
                exit_code=-1,
                diagnostic=f"JUnit compilation timed out after {timeout_s}s",
            )

        if comp.returncode != 0:
            return JUnitRunResult(
                status=JUnitRunStatus.COMPILATION_ERROR,
                exit_code=comp.returncode,
                stdout=comp.stdout,
                stderr=comp.stderr,
                diagnostic=(comp.stderr or comp.stdout).strip(),
            )

        reports = workdir / "reports"
        try:
            run = subprocess.run(
                [
                    str(java_bin),
                    "-Xmx128m",
                    "-jar",
                    str(jar_path),
                    "execute",
                    "--class-path",
                    str(workdir),
                    "--select-class",
                    generated_test.class_name,
                    "--fail-if-no-tests",
                    "--reports-dir",
                    str(reports),
                    "--disable-banner",
                    "--disable-ansi-colors",
                    "--details-theme=ascii",
                    "--details=verbose",
                ],
                cwd=workdir,
                capture_output=True,
                text=True,
                timeout=timeout_s,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return JUnitRunResult(
                status=JUnitRunStatus.INFRASTRUCTURE_ERROR,
                exit_code=-1,
                diagnostic=f"JUnit execution timed out after {timeout_s}s",
            )

        return _read_junit_result(reports / "TEST-junit-jupiter.xml", generated_test.class_name, run)
