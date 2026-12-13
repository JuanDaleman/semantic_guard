"""SemanticGuard Workbench — Streamlit UI consuming exclusively ``src.cli``."""

from __future__ import annotations

from collections import Counter
import difflib
from pathlib import Path
import sys

# Allow launching via `streamlit run src/ui/app.py` from repository root.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import streamlit as st

from src.cli import (
    PipelineMode,
    PipelineReport,
    VersionArtifacts,
    compare_sources,
    refactor_source,
    render_highlighted_cfg_dot,
)
from src.ui.presets import PRESETS


def format_symbolic_term(term: dict) -> str:
    """Format a serialized SymbolicExpr dict into readable infix text."""
    kind = term.get("kind")
    if kind == "SymbolicLiteral":
        val = term["value"]
        return str(val).lower() if type(val) is bool else str(val)
    if kind == "InputRef":
        return f"arg[{term['position']}]"
    if kind == "SSARef":
        return f"{term['namespace']}:{term['symbol_id']}@{term['version']}"
    if kind == "SymbolicOperation":
        op = term["operator"]
        args = [format_symbolic_term(operand) for operand in term["operands"]]
        if op == "NEGATE":
            return f"(-{args[0]})"
        if op == "!":
            return f"(!{args[0]})"
        if op == "?:":
            return f"({args[0]} ? {args[1]} : {args[2]})"
        return f"({args[0]} {op} {args[1]})"
    return str(term)


def format_outcome_dict(outcome: dict) -> str:
    kind = outcome.get("kind")
    if kind == "ReturnOutcome":
        return f"return {format_symbolic_term(outcome['value'])}"
    if kind == "ExceptionOutcome":
        return f"throw {outcome['exception_type']}"
    if kind == "TruncatedOutcome":
        return f"truncated ({outcome['reason']})"
    if kind == "ConcreteReturn":
        val = outcome["value"]
        return str(val).lower() if type(val) is bool else str(val)
    if kind == "ConcreteException":
        return f"Exception: {outcome['exception_type']}"
    return str(outcome)


def _format_repeat_summary(block_ids: tuple[str, ...]) -> str | None:
    counts = Counter(block_ids)
    repeated = [f"`{bid}` (×{cnt})" for bid, cnt in counts.items() if cnt > 1]
    return ", ".join(repeated) if repeated else None


def _render_diagnostics(report: PipelineReport) -> None:
    if not report.diagnostics:
        return
    st.error(f"Estado del análisis: **{report.status.value}**")
    rows = [
        {
            "Versión": diag.version,
            "Etapa": diag.stage,
            "Ubicación": (
                f"línea {diag.line}, col {diag.column}"
                if diag.line is not None
                else "—"
            ),
            "Causa": diag.message,
        }
        for diag in report.diagnostics
    ]
    st.table(rows)
    if report.skipped_stages:
        st.info("Etapas omitidas: " + ", ".join(f"`{stage}`" for stage in report.skipped_stages))


def _render_verdict_and_testgen(report: PipelineReport) -> None:
    if report.max_loop_iterations is not None:
        st.caption(f"Cota de exploración de bucles aplicada: **k = {report.max_loop_iterations}**")

    if report.result is None:
        if report.mode is PipelineMode.REFACTOR and report.status.value == "COMPLETED" and not report.proposals:
            st.info("No se detectaron patrones refactorizables en el código proporcionado.")
        return

    verdict = report.result.verdict.value
    if verdict == "EQUIVALENT":
        st.success(
            "**Veredicto: EQUIVALENT** — Ambas implementaciones conservan el mismo comportamiento "
            "en todos los caminos explorados."
        )
    elif verdict == "NON_EQUIVALENT":
        st.error(
            "**Veredicto: NON_EQUIVALENT** — Se encontró un contraejemplo confirmado donde "
            "las dos versiones difieren."
        )
        ce = report.result.counterexample
        if ce is not None:
            ce_dict = ce.to_dict()
            param_names = (
                [p.name for p in report.original.cfg.parameters]
                if report.original.cfg is not None
                else [f"arg[{i}]" for i in range(len(ce.inputs))]
            )
            c1, c2, c3 = st.columns(3)
            inputs_str = ", ".join(
                f"{name} = {str(val).lower() if type(val) is bool else val}"
                for name, val in zip(param_names, ce.inputs)
            )
            c1.metric("Entradas del contraejemplo", inputs_str or "()")
            c2.metric("Resultado Original (v1)", format_outcome_dict(ce_dict["original"]))
            c3.metric("Resultado Modificada (v2)", format_outcome_dict(ce_dict["modified"]))
    else:
        st.warning(
            "**Veredicto: UNKNOWN** — No fue posible concluir la equivalencia con certeza "
            "(por ejemplo, se alcanzó la cota de iteraciones de un bucle o el presupuesto del solver)."
        )
        for reason in report.result.reasons:
            st.write(f"- {reason}")

    if report.testgen is not None:
        st.subheader("Prueba de regresión JUnit 5 (B2)")
        if report.testgen.reproduced_in_java and report.testgen.test is not None:
            test = report.testgen.test
            st.success(f"Diferencia reproducida en Java real. Archivo generado: `{test.file_name}`")
            st.code(test.content, language="java")
            st.download_button(
                label=f"Descargar {test.file_name}",
                data=test.content,
                file_name=test.file_name,
                mime="text/x-java-source",
                key="download_junit_btn",
            )
        else:
            st.warning(
                f"No se emitió prueba JUnit (`{report.testgen.status.value}`). "
                "Se conserva el testigo del modelo matemático."
            )
            for msg in report.testgen.diagnostics:
                st.write(f"- {msg}")


def _render_cfg_tab(report: PipelineReport) -> None:
    has_highlight = bool(report.original.highlighted_cfg_dot) or bool(
        report.modified and report.modified.highlighted_cfg_dot
    )
    show_highlight = (
        st.checkbox("Resaltar ruta del contraejemplo en el CFG", value=True, key="cfg_hl_toggle")
        if has_highlight
        else False
    )

    col1, col2 = st.columns(2)
    with col1:
        st.markdown(f"#### Original (`{report.original.function_name or 'sin función'}`)")
        dot = (
            report.original.highlighted_cfg_dot
            if show_highlight and report.original.highlighted_cfg_dot
            else report.original.cfg_dot
        )
        if dot:
            st.graphviz_chart(dot)
            if show_highlight and report.original.counterexample_trace:
                st.caption("Ruta recorrida: " + " → ".join(report.original.counterexample_trace))
                repeats = _format_repeat_summary(report.original.counterexample_trace)
                if repeats:
                    st.caption(f"Visitas repetidas: {repeats}")
        else:
            st.info("CFG no disponible para esta versión.")

    with col2:
        mod = report.modified
        title = "Propuesta" if report.mode is PipelineMode.REFACTOR else "Modificada"
        st.markdown(f"#### {title} (`{mod.function_name if mod and mod.function_name else 'sin función'}`)")
        if mod is not None:
            dot = (
                mod.highlighted_cfg_dot
                if show_highlight and mod.highlighted_cfg_dot
                else mod.cfg_dot
            )
            if dot:
                st.graphviz_chart(dot)
                if show_highlight and mod.counterexample_trace:
                    st.caption("Ruta recorrida: " + " → ".join(mod.counterexample_trace))
                    repeats = _format_repeat_summary(mod.counterexample_trace)
                    if repeats:
                        st.caption(f"Visitas repetidas: {repeats}")
            else:
                st.info("CFG no disponible para esta versión.")
        else:
            st.info("No hay segunda versión disponible.")


def _render_version_paths(artifacts: VersionArtifacts, prefix: str) -> None:
    if not artifacts.paths:
        st.info("No hay caminos simbólicos disponibles.")
        return

    labels = [
        f"Camino #{idx + 1}: {' -> '.join(path.block_ids)} ({format_outcome_dict(path.outcome.to_dict())})"
        for idx, path in enumerate(artifacts.paths)
    ]
    selected_idx = st.selectbox(
        f"Seleccionar camino ({artifacts.label})",
        options=list(range(len(labels))),
        format_func=lambda idx: labels[idx],
        key=f"path_select_{prefix}",
    )
    path = artifacts.paths[selected_idx]
    path_dict = path.to_dict()
    outcome_dict = path_dict["outcome"]

    st.markdown("**Resultado terminal:** `" + format_outcome_dict(outcome_dict) + "`")
    st.markdown("**Bloques recorridos:** " + " → ".join(f"`{b}`" for b in path.block_ids))
    repeats = _format_repeat_summary(path.block_ids)
    if repeats:
        st.markdown(f"**Visitas repetidas en bucle:** {repeats}")

    truncated_reason = None
    if outcome_dict.get("kind") == "TruncatedOutcome":
        truncated_reason = str(outcome_dict.get("reason", ""))
        st.warning(f"Motivo de corte en bloque `{path.block_ids[-1]}`: `{truncated_reason}`")

    st.markdown("**Condiciones de camino (Path Condition):**")
    conditions = path_dict["state"]["path_condition"]
    if conditions:
        for cond in conditions:
            st.code(format_symbolic_term(cond), language="text")
    else:
        st.caption("Sin restricciones (true).")

    st.markdown("**Enlaces SSA:**")
    bindings = path_dict["state"]["bindings"]
    if bindings:
        rows = [
            {
                "Namespace": b["reference"]["namespace"],
                "Symbol ID": b["reference"]["symbol_id"],
                "Versión": b["reference"]["version"],
                "Tipo": b["reference"]["value_type"],
                "Expresión": format_symbolic_term(b["value"]),
            }
            for b in bindings
        ]
        st.table(rows)
    else:
        st.caption("Sin escrituras SSA en este camino.")

    if artifacts.cfg is not None:
        if truncated_reason is not None:
            highlighted = render_highlighted_cfg_dot(
                artifacts.cfg,
                path.block_ids,
                accent_fill="#FEF7E0",
                accent_border="#E37400",
                accent_font="#B06000",
                truncated_reason=truncated_reason,
            )
        else:
            highlighted = render_highlighted_cfg_dot(
                artifacts.cfg,
                path.block_ids,
                accent_fill="#E8F0FE",
                accent_border="#1A73E8",
                accent_font="#174EA6",
            )
        st.graphviz_chart(highlighted)


def _render_paths_tab(report: PipelineReport) -> None:
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Caminos de Original (v1)")
        _render_version_paths(report.original, "orig")
    with col2:
        st.markdown("#### Caminos de Modificada / Propuesta")
        if report.modified is not None:
            _render_version_paths(report.modified, "mod")
        else:
            st.info("No hay segunda versión disponible.")


def _render_ast_and_symbols_tab(report: PipelineReport) -> None:
    col1, col2 = st.columns(2)
    for col, artifacts, heading in (
        (col1, report.original, "Original (v1)"),
        (col2, report.modified, "Modificada / Propuesta"),
    ):
        with col:
            st.markdown(f"#### {heading}")
            if artifacts is None:
                st.info("No disponible.")
                continue
            if artifacts.ast_dot:
                st.graphviz_chart(artifacts.ast_dot)
            else:
                st.info("AST no disponible.")
            if artifacts.symbol_table is not None:
                st.markdown("**Tabla de símbolos:**")
                rows = [
                    {
                        "ID": sym.symbol_id,
                        "Nombre": sym.name,
                        "Tipo": sym.value_type.value,
                        "Categoría": sym.kind.value,
                        "Ámbito": sym.scope_id,
                        "Ubicación": f"{sym.line}:{sym.column}",
                    }
                    for sym in artifacts.symbol_table.symbols
                ]
                st.table(rows)


def _render_diff_and_json_tab(report: PipelineReport) -> None:
    if report.modified is not None:
        diff_lines = list(
            difflib.unified_diff(
                report.original.source.splitlines(),
                report.modified.source.splitlines(),
                fromfile="original.java",
                tofile="modified.java",
                lineterm="",
            )
        )
        st.markdown("#### Diferencia textual (diff)")
        st.code("\n".join(diff_lines) if diff_lines else "(Sin diferencias textuales)", language="diff")

    st.markdown("#### Reporte JSON (`PipelineReport`)")
    json_payload = report.to_json()
    st.download_button(
        label="Descargar PipelineReport (.json)",
        data=json_payload,
        file_name="semantic_guard_report.json",
        mime="application/json",
        key="download_json_btn",
    )
    with st.expander("Ver JSON completo"):
        st.code(json_payload, language="json")


def main() -> None:
    st.set_page_config(
        page_title="SemanticGuard Workbench",
        page_icon="🛡️",
        layout="wide",
    )
    st.title("SemanticGuard Workbench")
    st.caption(
        "Análisis simbólico, bucles acotados, validación de equivalencia con Z3, "
        "refactorización segura y generación JUnit 5."
    )

    if "mode" not in st.session_state:
        st.session_state["mode"] = "compare"
    if "v1_source" not in st.session_state:
        st.session_state["v1_source"] = PRESETS[0].v1
    if "v2_source" not in st.session_state:
        st.session_state["v2_source"] = PRESETS[0].v2
    if "enable_loop_bound" not in st.session_state:
        st.session_state["enable_loop_bound"] = PRESETS[0].default_loop_bound is not None
    if "loop_bound_k" not in st.session_state:
        st.session_state["loop_bound_k"] = (
            PRESETS[0].default_loop_bound if PRESETS[0].default_loop_bound is not None else 2
        )

    with st.sidebar:
        st.header("Configuración")
        preset_titles = [preset.title for preset in PRESETS]
        chosen_preset_idx = st.selectbox(
            "Casos de ejemplo",
            options=list(range(len(preset_titles))),
            format_func=lambda i: preset_titles[i],
            key="preset_selector",
        )
        st.caption(PRESETS[chosen_preset_idx].description)
        if st.button("Cargar ejemplo", key="load_preset_btn"):
            preset = PRESETS[chosen_preset_idx]
            st.session_state["mode"] = preset.mode
            st.session_state["v1_source"] = preset.v1
            st.session_state["v2_source"] = preset.v2
            st.session_state["enable_loop_bound"] = preset.default_loop_bound is not None
            if preset.default_loop_bound is not None:
                st.session_state["loop_bound_k"] = preset.default_loop_bound
            st.session_state.pop("last_report", None)

        st.divider()
        mode_choice = st.radio(
            "Modo de trabajo",
            options=["compare", "refactor"],
            format_func=lambda m: (
                "Comparación directa (v1 vs v2)"
                if m == "compare"
                else "Refactorización asistida"
            ),
            index=0 if st.session_state["mode"] == "compare" else 1,
            key="mode_radio",
        )
        st.session_state["mode"] = mode_choice

        st.divider()
        st.subheader("Cota de bucles (Fase 2)")
        use_loop_bound = st.checkbox(
            "Activar límite de iteraciones (k)",
            key="enable_loop_bound",
            help="Requerido para funciones con bucles while/for.",
        )
        loop_k_value = st.number_input(
            "Límite máximo de iteraciones (k)",
            min_value=0,
            max_value=50,
            step=1,
            disabled=not use_loop_bound,
            key="loop_bound_k",
        )
        active_loop_bound: int | None = int(loop_k_value) if use_loop_bound else None

        st.divider()
        timeout_ms = st.slider(
            "Tiempo máximo Z3 (ms)", min_value=500, max_value=15000, value=5000, step=500
        )
        method_filter = st.text_input("Método específico (opcional)", value="", key="method_filter")

    if st.session_state["mode"] == "compare":
        col_left, col_right = st.columns(2)
        with col_left:
            st.subheader("Versión 1 (Original)")
            v1_text = st.text_area("Código original MiniJava", key="v1_source", height=240)
        with col_right:
            st.subheader("Versión 2 (Modificada)")
            v2_text = st.text_area("Código modificado MiniJava", key="v2_source", height=240)

        if st.button("Analizar equivalencia", type="primary", key="run_compare_btn"):
            st.session_state["last_report"] = compare_sources(
                v1_text,
                v2_text,
                function_name=method_filter.strip() or None,
                timeout_ms=timeout_ms,
                max_loop_iterations=active_loop_bound,
            )
    else:
        col_left, col_right = st.columns(2)
        with col_left:
            st.subheader("Código Original")
            v1_text = st.text_area("Código fuente MiniJava", key="v1_source", height=240)
        proposal_idx = int(st.session_state.get("selected_proposal_idx", 0))
        if st.button("Proponer y validar refactorizaciones", type="primary", key="run_refactor_btn"):
            st.session_state["selected_proposal_idx"] = 0
            st.session_state["last_report"] = refactor_source(
                v1_text,
                proposal_index=0,
                timeout_ms=timeout_ms,
                max_loop_iterations=active_loop_bound,
            )
        current_report: PipelineReport | None = st.session_state.get("last_report")
        with col_right:
            st.subheader("Propuesta refactorizada")
            if (
                current_report is not None
                and current_report.mode is PipelineMode.REFACTOR
                and current_report.proposals
            ):
                prop_labels = [
                    f"#{p.index + 1} · {p.rule} ({p.function_name}@{p.line}:{p.column}) [{p.status}]"
                    for p in current_report.proposals
                ]
                chosen_idx = st.selectbox(
                    "Seleccionar propuesta",
                    options=list(range(len(prop_labels))),
                    format_func=lambda i: prop_labels[i],
                    index=min(proposal_idx, len(prop_labels) - 1),
                    key="proposal_picker",
                )
                if chosen_idx != current_report.selected_proposal_index:
                    st.session_state["selected_proposal_idx"] = chosen_idx
                    st.session_state["last_report"] = refactor_source(
                        v1_text,
                        proposal_index=chosen_idx,
                        timeout_ms=timeout_ms,
                        max_loop_iterations=active_loop_bound,
                    )
                    current_report = st.session_state["last_report"]
                if current_report.modified is not None:
                    st.code(current_report.modified.source, language="java")
            else:
                st.info("Pulsa el botón para generar y validar propuestas de refactorización.")

    report: PipelineReport | None = st.session_state.get("last_report")
    if report is None:
        return

    st.divider()
    _render_diagnostics(report)
    _render_verdict_and_testgen(report)

    tab_cfg, tab_paths, tab_ast, tab_diff = st.tabs(
        ["Grafos CFG", "Caminos simbólicos y SSA", "AST y Símbolos", "Diff y JSON"]
    )
    with tab_cfg:
        _render_cfg_tab(report)
    with tab_paths:
        _render_paths_tab(report)
    with tab_ast:
        _render_ast_and_symbols_tab(report)
    with tab_diff:
        _render_diff_and_json_tab(report)


if __name__ == "__main__":
    main()
