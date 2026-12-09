# Progreso

| Módulo | Responsable | Estado | Notas y validación |
| --- | --- | --- | --- |
| Estructura Python y dependencias | Arquitectura | VALIDADO | Jerarquía y manifiesto inicial de dependencias. |
| Arquitectura, lenguaje y flujo Git | Arquitectura | VALIDADO | Documentación rectora de la preparación. |
| Contratos AST / símbolos / CFG / simbólico | Arquitectura | VALIDADO | Serialización, inmutabilidad y validación de forma comprobadas con pytest. |
| Seis fixtures CFG y suite de contrato | Arquitectura | VALIDADO | Suite de contratos con 22 pruebas satisfactorias. Los veredictos de los pares se comprobarán con B1. |
| Gramática ANTLR / AST | Desarrollador 1 · A1 | VALIDADO | Coordenadas verificadas con CR, LF y CRLF. Generación con ANTLR 4.13.2 e importación en copia limpia. `python -m pytest -q` → copia limpia `62 passed in 0.25s`, raíz `62 passed in 0.30s`. Artefactos excluidos de Git. |
| Semántica | Desarrollador 1 | VALIDADO | A2 resuelve nombres y tipos en todas las ramas y comprueba la asignación definida en las lecturas alcanzables, incluidas las de operadores con cortocircuito y ternarios. Validación en la raíz con `python -m pytest -q tests/unit/test_semantics.py` (51 pasaron en 0.13 s) y `python -m pytest -q` (113 pasaron en 0.24 s). |
| CFG y DOT | Desarrollador 1 | PENDIENTE | Constructor y visualización. |
| Transformaciones y regeneración Java | Desarrollador 1 | PENDIENTE | Refactorizaciones sujetas a comparación. |
| Motor simbólico y SSA | Desarrollador 2 · B1 | PENDIENTE | Validación prevista con los tres pares. |
| Comparador Z3 y validación concreta | Desarrollador 2 · B1 | PENDIENTE | Veredictos, testigos y manejo de incertidumbre. |
| Generador JUnit 5 | Desarrollador 2 | PENDIENTE | Pruebas de regresión reproducibles en Java. |
| CLI | Desarrollador 2 | PENDIENTE | Punto de composición e informes. |
| Extensión VS Code | Desarrollador 2 | PENDIENTE | Opcional para la Fase 3. |

