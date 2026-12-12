# Progreso

| Módulo | Responsable | Estado | Notas y validación |
| --- | --- | --- | --- |
| Estructura Python y dependencias | Arquitectura | VALIDADO | Jerarquía y manifiesto inicial de dependencias. |
| Arquitectura, lenguaje y flujo Git | Arquitectura | VALIDADO | Documentación rectora de la preparación. |
| Contratos AST / símbolos / CFG / simbólico | Arquitectura | VALIDADO | Serialización, inmutabilidad y validación de forma comprobadas con pytest. |
| Seis fixtures CFG y suite de contrato | Arquitectura | VALIDADO | Suite de contratos con 22 pruebas satisfactorias. Los veredictos de los pares se comprobarán con B1. |
| Gramática ANTLR / AST | Desarrollador 1 · A1 | VALIDADO | Coordenadas verificadas con CR, LF y CRLF. Generación con ANTLR 4.13.2 e importación en copia limpia. `python -m pytest -q` → copia limpia `62 passed in 0.25s`, raíz `62 passed in 0.30s`. Artefactos excluidos de Git. |
| Semántica | Desarrollador 1 | VALIDADO | A2 resuelve nombres y tipos en todas las ramas y comprueba la asignación definida en las lecturas alcanzables, incluidas las de operadores con cortocircuito y ternarios. Validación en la raíz con `python -m pytest -q tests/unit/test_semantics.py` (51 pasaron en 0.13 s) y `python -m pytest -q` (113 pasaron en 0.24 s). |
| CFG y DOT | Desarrollador 1 | VALIDADO | `build_cfgs` entrega un CFG v1 por función. Ida y vuelta por JSON y caminos contrastados con los seis mocks. `python -m pytest -q tests/unit/test_cfg.py` → 14 pasaron en 0.52 s. `python -m pytest -q` → 127 pasaron en 0.71 s. DOT de AST y CFG verificado sin ejecutable en PATH y renderizado a PNG por separado. |
| Transformaciones y regeneración Java | Desarrollador 1 | VALIDADO | Validación estructural de A4. Retornos booleanos y combinación de condicionales con cortocircuito. Fuente regenerada reanalizada por A1/A2 y CFG construidos por A3. Equivalencia pendiente de B1 (`PENDING_B1`). Las decisiones para los tres veredictos se probaron con comparador inyectado. `python -m pytest -q tests/unit/test_transformer.py` → 26 pasaron en 0.25 s. `python -m pytest -q` → 153 pasaron en 0.49 s. |
| Motor simbólico y SSA | Desarrollador 2 · B1a | VALIDADO | Exploración acíclica y SSA por camino verificadas con los seis CFG, cortocircuito, excepciones y serialización. `python -m pytest -q tests/unit/test_symbolic.py` → 28 pasaron en 0.13 s. `python -m pytest -q` → 181 pasaron en 0.53 s. |
| Comparador Z3 y validación concreta | Desarrollador 2 · B1 | VALIDADO | `compare` y `compare_report` con traducción Z3 (división/residuo truncados hacia cero de Java), poda temprana con `feasibility_checker`, preferencia de testigos en rango `int` de 32 bits y confirmación concreta independiente sobre el CFG. `python -m pytest -q tests/unit/test_solver.py tests/integration/test_transformer_solver.py` → 13 pasaron. |
| Generador JUnit 5 | Desarrollador 2 | VALIDADO | Reproducción concreta aislada en OpenJDK 17 (`javac`/`java`) y emisión determinista de `*Test.java` (`assertEquals`/`assertThrows`), verificada contra JUnit 5 Console Launcher (pasa en v1, falla por aserción en v2) y control de desbordamientos de 32 bits. `python -m pytest -q tests/unit/test_testgen.py` → 7 pasaron. |
| Fachada CLI e Integración (`src/cli/`) | Desarrollador 2 | VALIDADO | `compare_sources`, `refactor_source`, `PipelineReport` serializable a JSON, diagnósticos parciales sin excepciones no controladas, resaltado de ruta de contraejemplo en DOT y entrada de consola `python -m src.cli`. `python -m pytest -q tests/integration/test_cli_facade.py` → 5 pasaron. |
| Interfaz Web Workbench (`src/ui/`) | Desarrollador 2 | VALIDADO | Workbench en Streamlit consumiendo exclusivamente `src/cli/`, con editores lado a lado, presets de demostración, grafos AST/CFG (con ruta resaltada), explorador de caminos/SSA, veredicto y descarga directa del `*Test.java`. `python -m pytest -q tests/integration/test_ui_workbench.py` → 5 pasaron; suite total `python -m pytest -q` → 211 pasaron en 11.03 s. |


## Fase 2

| Entrega | Responsable | Estado | Evidencia o dependencia |
| --- | --- | --- | --- |
| P2-0 · Contratos y fixtures | Arquitectura | VALIDADO | [Contrato y oráculos](CONTRATO_CFG_V2.md). Contratos: 53 pruebas aprobadas. Suite completa: 257 aprobadas en 51.69 s (base: 226). |
| A2.1 · Parser y normalización | Desarrollador 1 | VALIDADO | ANTLR 4.13.2 regenerado en una copia limpia. Coordenadas sintéticas documentadas en el Visitor. Base P2-0: 257 aprobadas. Los dos programas válidos de A1 se trasladaron a pruebas positivas del AST. `python -m pytest -q` → 278 aprobadas en 44.22 s. |
| A2.2 · Semántica de ciclos | Desarrollador 1 | VALIDADO | Guardas booleanas, ámbitos, asignación definida y continuación normal. La línea base `339e9c5` pasó 278 pruebas en 52.59 s. Las pruebas de semántica (`test_semantics.py` y `test_semantics_loops.py`) pasaron 71 en 0.25 s. La suite completa pasó 298 en 43.46 s. Auditoría en copia limpia: 298 aprobadas en 48.99 s. |
| A2.3 · CFG y DOT | Desarrollador 1 | VALIDADO | Auditoría independiente en copia limpia con ANTLR 4.13.2 y Python 3.12.14. Suite completa 313 aprobadas en 56.30 s, 60 de CFG, 75 comparaciones v1 y 8 casos adversos v2 con Graphviz. CFG v2 por método con bucles, regiones anidadas, guardas resueltas y terminales inalcanzables. Ida y vuelta JSON y siete topologías contrastadas con los mocks de P2-0. Graphviz renderizó el `for` con retorno temprano y los bucles anidados. Base `8633f09` → 298 aprobadas en 45.67 s. `python -m pytest -q tests/unit/test_cfg_loops.py` → 15 aprobadas en 0.30 s. `python -m pytest -q` → 313 aprobadas en 45.97 s. `git diff --check` sin hallazgos. `git status --short --untracked-files=all` mostró solo los cinco archivos de A2.3. |
| A2.4 · Regeneración | Desarrollador 1 | PENDIENTE | AST normalizado. |
| B2.1 · Exploración acotada | Desarrollador 2 | PENDIENTE | Puede comenzar con los mocks de P2-0. |
| B2.2 · Comparación y replay | Desarrollador 2 | PENDIENTE | Caminos y cortes de B2.1. |
| B2.3 · JUnit | Desarrollador 2 | PENDIENTE | Reproducción en Java. |
| B2.4 · Fachada | Desarrollador 2 | PENDIENTE | Propagación de la cota. |
| B2.5 · Workbench | Desarrollador 2 | PENDIENTE | Informe de fachada. |
| P2-F · Auditoría conjunta | Arquitectura | PENDIENTE | Integración y regresiones de Fase 1. |
