"""Serializable report models returned by the SemanticGuard integration facade."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from src.contracts._json import JsonModel
from src.contracts.ast_nodes import ProgramNode
from src.contracts.cfg_models import ControlFlowGraph
from src.contracts.symbol_table import SymbolTable
from src.contracts.symbolic_models import (
    EquivalenceResult,
    ExecutionPath,
    ReportStatus,
)
from src.testgen.models import TestGenResult


class PipelineMode(str, Enum):
    COMPARE = "COMPARE"
    REFACTOR = "REFACTOR"


@dataclass(frozen=True)
class StageDiagnostic(JsonModel):
    stage: str
    version: str
    message: str
    line: int | None = None
    column: int | None = None


@dataclass(frozen=True)
class VersionArtifacts(JsonModel):
    label: str
    source: str
    function_name: str | None = None
    available_functions: tuple[str, ...] = ()
    ast: ProgramNode | None = None
    symbol_table: SymbolTable | None = None
    cfg: ControlFlowGraph | None = None
    ast_dot: str | None = None
    cfg_dot: str | None = None
    highlighted_cfg_dot: str | None = None
    paths: tuple[ExecutionPath, ...] = ()
    counterexample_trace: tuple[str, ...] = ()


@dataclass(frozen=True)
class ProposalSummary(JsonModel):
    index: int
    rule: str
    function_name: str
    line: int
    column: int
    source: str
    status: str
    recommended: bool
    comparison: EquivalenceResult | None = None


@dataclass(frozen=True)
class PipelineReport(JsonModel):
    mode: PipelineMode
    status: ReportStatus
    original: VersionArtifacts
    modified: VersionArtifacts | None = None
    function_name: str | None = None
    result: EquivalenceResult | None = None
    testgen: TestGenResult | None = None
    proposals: tuple[ProposalSummary, ...] = ()
    selected_proposal_index: int | None = None
    diagnostics: tuple[StageDiagnostic, ...] = ()
    skipped_stages: tuple[str, ...] = ()
    max_loop_iterations: int | None = None
