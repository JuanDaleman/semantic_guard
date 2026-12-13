"""Built-in demo presets for SemanticGuard Workbench (Phase 1 and Phase 2 loops)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DemoPreset:
    title: str
    mode: str  # "compare" or "refactor"
    description: str
    v1: str
    v2: str = ""
    default_loop_bound: int | None = None


PRESETS: tuple[DemoPreset, ...] = (
    DemoPreset(
        title="Bug limite: isAdult (18 anos)",
        mode="compare",
        description="Cambia >= 18 por > 18. Z3 detecta age = 18 y genera prueba JUnit 5.",
        v1=(
            "boolean isAdult(int age) {\n"
            "    if (age >= 18) {\n"
            "        return true;\n"
            "    }\n"
            "    return false;\n"
            "}\n"
        ),
        v2=(
            "boolean isAdult(int age) {\n"
            "    if (age > 18) {\n"
            "        return true;\n"
            "    }\n"
            "    return false;\n"
            "}\n"
        ),
    ),
    DemoPreset(
        title="Equivalencia: max con empate",
        mode="compare",
        description="Compara condicional if/else contra operador ternario con parametros renombrados.",
        v1=(
            "int max(int a, int b) {\n"
            "    if (a > b) {\n"
            "        return a;\n"
            "    } else {\n"
            "        return b;\n"
            "    }\n"
            "}\n"
        ),
        v2=(
            "int max(int x, int y) {\n"
            "    return x >= y ? x : y;\n"
            "}\n"
        ),
    ),
    DemoPreset(
        title="SSA anidado: adjust",
        mode="compare",
        description="Reasignaciones de variable local x en ramas anidadas equivalentes.",
        v1=(
            "int adjust(int n, boolean bump) {\n"
            "    int x = n;\n"
            "    if (n > 0) {\n"
            "        if (bump) {\n"
            "            x = n + 1;\n"
            "        } else {\n"
            "            x = n - 1;\n"
            "        }\n"
            "    } else {\n"
            "        x = 0;\n"
            "    }\n"
            "    return x;\n"
            "}\n"
        ),
        v2=(
            "int adjust(int n, boolean bump) {\n"
            "    int x = 0;\n"
            "    if (n > 0) {\n"
            "        x = n;\n"
            "        if (bump) {\n"
            "            x = x + 1;\n"
            "        } else {\n"
            "            x = x - 1;\n"
            "        }\n"
            "    }\n"
            "    return x;\n"
            "}\n"
        ),
    ),
    DemoPreset(
        title="Excepcion vs retorno: division por cero",
        mode="compare",
        description="v1 lanza ArithmeticException con x = 0; v2 protege y devuelve 0.",
        v1=(
            "int safeDiv(int x) {\n"
            "    return 10 / x;\n"
            "}\n"
        ),
        v2=(
            "int safeDiv(int x) {\n"
            "    if (x == 0) {\n"
            "        return 0;\n"
            "    }\n"
            "    return 10 / x;\n"
            "}\n"
        ),
    ),
    DemoPreset(
        title="Refactorizacion: boolean-return",
        mode="refactor",
        description="Simplifica if (cond) return true; else return false; validado con Z3.",
        v1=(
            "boolean isEligible(int age, boolean member) {\n"
            "    if (age >= 18 && member) {\n"
            "        return true;\n"
            "    } else {\n"
            "        return false;\n"
            "    }\n"
            "}\n"
        ),
    ),
    DemoPreset(
        title="Refactorizacion: merge-nested-if con division",
        mode="refactor",
        description="Une dos if anidados con && preservando cortocircuito ante divisor cero.",
        v1=(
            "int guardedRatio(boolean enabled, int divisor) {\n"
            "    if (enabled) {\n"
            "        if (8 / divisor > 1) {\n"
            "            return 1;\n"
            "        }\n"
            "    }\n"
            "    return 0;\n"
            "}\n"
        ),
    ),
    DemoPreset(
        title="Bucles (Fase 2): cota exacta while",
        mode="compare",
        description="Con k=1 devuelve UNKNOWN por corte de bucle; con k=2 demuestra EQUIVALENT.",
        v1=(
            "int f() {\n"
            "    int i = 0;\n"
            "    while (i < 2) {\n"
            "        i = i + 1;\n"
            "    }\n"
            "    return i;\n"
            "}\n"
        ),
        v2=(
            "int f() {\n"
            "    return 2;\n"
            "}\n"
        ),
        default_loop_bound=2,
    ),
    DemoPreset(
        title="Bucles (Fase 2): diferencia en for",
        mode="compare",
        description="Compara for con i < 2 vs i < 1. Con k=2 detecta 2 vs 1 y genera JUnit 5.",
        v1=(
            "int f() {\n"
            "    int x = 0;\n"
            "    for (int i = 0; i < 2; i = i + 1) {\n"
            "        x = x + 1;\n"
            "    }\n"
            "    return x;\n"
            "}\n"
        ),
        v2=(
            "int f() {\n"
            "    int x = 0;\n"
            "    for (int i = 0; i < 1; i = i + 1) {\n"
            "        x = x + 1;\n"
            "    }\n"
            "    return x;\n"
            "}\n"
        ),
        default_loop_bound=2,
    ),
    DemoPreset(
        title="Bucles (Fase 2): bucles anidados (2x2)",
        mode="compare",
        description="Dos iteraciones exteriores con dos interiores cada una equivalen a devolver 4.",
        v1=(
            "int nested() {\n"
            "    int x = 0;\n"
            "    for (int i = 0; i < 2; i = i + 1) {\n"
            "        for (int j = 0; j < 2; j = j + 1) {\n"
            "            x = x + 1;\n"
            "        }\n"
            "    }\n"
            "    return x;\n"
            "}\n"
        ),
        v2=(
            "int nested() {\n"
            "    return 4;\n"
            "}\n"
        ),
        default_loop_bound=2,
    ),
)
