"""Public integration facade and CLI entry point for SemanticGuard."""

from .dot_highlight import render_highlighted_cfg_dot
from .facade import compare_sources, refactor_source
from .models import (
    PipelineMode,
    PipelineReport,
    ProposalSummary,
    StageDiagnostic,
    VersionArtifacts,
)

__all__ = [
    "PipelineMode",
    "PipelineReport",
    "ProposalSummary",
    "StageDiagnostic",
    "VersionArtifacts",
    "compare_sources",
    "refactor_source",
    "render_highlighted_cfg_dot",
]
