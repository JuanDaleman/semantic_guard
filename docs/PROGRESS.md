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
| Comparador Z3 y validación concreta | Desarrollador 2 · B1 | PENDIENTE | Veredictos, testigos y manejo de incertidumbre. |
| Generador JUnit 5 | Desarrollador 2 | PENDIENTE | Pruebas de regresión reproducibles en Java. |
| Fachada CLI e Integración (`src/cli/`) | Desarrollador 2 | PENDIENTE | Orquestación de A1–A4 y B1–B2, diagnósticos y PipelineReport. |
| Interfaz Web Workbench (`src/ui/`) | Desarrollador 2 | PENDIENTE | Streamlit sobre la fachada, inspección de artefactos y descarga de JUnit. |

