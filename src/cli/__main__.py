"""Command-line entry point for SemanticGuard (``python -m src.cli``)."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from src.contracts.symbolic_models import ReportStatus

from .facade import compare_sources, refactor_source
from .models import PipelineReport


def _write_outputs(report: PipelineReport, json_out: Path | None, junit_dir: Path | None) -> None:
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(report.to_json(), encoding="utf-8")
    if junit_dir is not None and report.testgen is not None and report.testgen.test is not None:
        junit_dir.mkdir(parents=True, exist_ok=True)
        test_file = junit_dir / report.testgen.test.file_name
        test_file.write_text(report.testgen.test.content, encoding="utf-8")


def _format_summary(report: PipelineReport) -> str:
    lines = [f"Mode: {report.mode.value}", f"Status: {report.status.value}"]
    if report.function_name:
        lines.append(f"Function: {report.function_name}")
    if report.max_loop_iterations is not None:
        lines.append(f"Max loop iterations (k): {report.max_loop_iterations}")
    if report.result is not None:
        lines.append(f"Verdict: {report.result.verdict.value}")
        if report.result.counterexample is not None:
            ce = report.result.counterexample
            lines.append(f"Counterexample inputs: {ce.inputs}")
            lines.append(f"Original outcome: {ce.original}")
            lines.append(f"Modified outcome: {ce.modified}")
        if report.result.reasons:
            lines.append("Reasons: " + "; ".join(report.result.reasons))
    if report.testgen is not None:
        lines.append(f"TestGen status: {report.testgen.status.value}")
        if report.testgen.test is not None:
            lines.append(f"Generated JUnit test: {report.testgen.test.file_name}")
    if report.proposals:
        lines.append(f"Proposals found: {len(report.proposals)}")
        for prop in report.proposals:
            lines.append(
                f"  [{prop.index}] {prop.rule} ({prop.function_name}@{prop.line}:{prop.column}) "
                f"-> {prop.status} (recommended={prop.recommended})"
            )
    if report.diagnostics:
        lines.append("Diagnostics:")
        for diag in report.diagnostics:
            loc = f" (line {diag.line}, col {diag.column})" if diag.line is not None else ""
            lines.append(f"  [{diag.version}/{diag.stage}]{loc}: {diag.message}")
    if report.skipped_stages:
        lines.append("Skipped stages: " + ", ".join(report.skipped_stages))
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m src.cli",
        description="SemanticGuard semantic equivalence comparator and refactoring validator.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    cmp_cmd = sub.add_parser("compare", help="Compare two MiniJava source files.")
    cmp_cmd.add_argument("original", type=Path, help="Path to original MiniJava file (v1).")
    cmp_cmd.add_argument("modified", type=Path, help="Path to modified MiniJava file (v2).")
    cmp_cmd.add_argument("--function", dest="function_name", default=None, help="Target method name.")
    cmp_cmd.add_argument("--modified-function", dest="modified_function_name", default=None)
    cmp_cmd.add_argument("--no-testgen", action="store_true", help="Skip JUnit 5 test generation.")
    cmp_cmd.add_argument("--timeout-ms", type=int, default=5000)
    cmp_cmd.add_argument(
        "-k",
        "--max-loop-iterations",
        type=int,
        default=None,
        help="Bounded loop iteration limit k >= 0 (required for functions with loops).",
    )
    cmp_cmd.add_argument("--replay-max-steps", type=int, default=10_000)
    cmp_cmd.add_argument("--json", action="store_true", help="Print full PipelineReport as JSON.")
    cmp_cmd.add_argument("--json-out", type=Path, default=None, help="Write JSON report to file.")
    cmp_cmd.add_argument("--junit-out", type=Path, default=None, help="Write generated *Test.java to directory.")

    ref_cmd = sub.add_parser("refactor", help="Propose and validate refactorings for a MiniJava file.")
    ref_cmd.add_argument("source", type=Path, help="Path to MiniJava source file.")
    ref_cmd.add_argument("--proposal", type=int, default=0, help="Proposal index to inspect.")
    ref_cmd.add_argument("--timeout-ms", type=int, default=5000)
    ref_cmd.add_argument(
        "-k",
        "--max-loop-iterations",
        type=int,
        default=None,
        help="Bounded loop iteration limit k >= 0 (required for functions with loops).",
    )
    ref_cmd.add_argument("--replay-max-steps", type=int, default=10_000)
    ref_cmd.add_argument("--json", action="store_true", help="Print full PipelineReport as JSON.")
    ref_cmd.add_argument("--json-out", type=Path, default=None, help="Write JSON report to file.")
    ref_cmd.add_argument("--junit-out", type=Path, default=None, help="Write generated *Test.java to directory.")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "compare":
        v1 = args.original.read_text(encoding="utf-8")
        v2 = args.modified.read_text(encoding="utf-8")
        report = compare_sources(
            v1,
            v2,
            function_name=args.function_name,
            modified_function_name=args.modified_function_name,
            generate_test=not args.no_testgen,
            timeout_ms=args.timeout_ms,
            max_loop_iterations=args.max_loop_iterations,
            replay_max_steps=args.replay_max_steps,
        )
    else:
        src = args.source.read_text(encoding="utf-8")
        report = refactor_source(
            src,
            proposal_index=args.proposal,
            timeout_ms=args.timeout_ms,
            max_loop_iterations=args.max_loop_iterations,
            replay_max_steps=args.replay_max_steps,
        )

    _write_outputs(report, args.json_out, args.junit_out)
    print(report.to_json() if args.json else _format_summary(report))
    return 0 if report.status is ReportStatus.COMPLETED else 1


if __name__ == "__main__":
    sys.exit(main())
