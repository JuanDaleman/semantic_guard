# Trabajo en equipo

La división 50/50 se organiza en dos bloques con entregas independientes. A produce el CFG serializado y B lo consume. Ambos leen `src/contracts/`. Solo Arquitectura cambia los contratos y los fixtures compartidos, con revisión de ambos bloques.

| Bloque | Carpetas de implementación |
| --- | --- |
| A · Desarrollador 1 | `src/parser/`, `src/semantics/`, `src/cfg/`, `src/transformer/` |
| B · Desarrollador 2 | `src/symbolic/`, `src/solver/`, `src/testgen/`, `src/cli/` y `src/ui/` cuando empiece esa fase |

Cada encargo asigna una carpeta de implementación por módulo. A1 escribe en `src/parser/`. B1 coordina dos módulos con fronteras separadas: el trabajo del motor escribe en `src/symbolic/` y el del comparador en `src/solver/`. B1 mantiene la traducción y las consultas Z3 en el comparador. El único cruce A→B del núcleo es el CFG, con la excepción de la CLI como punto de composición. Para verificar la viabilidad durante la exploración, el motor puede recibir una función del adaptador mediante inyección y evita importar un módulo de Z3 o del frontend.

Las excepciones de escritura son los archivos propios en `tests/unit/`, los tests de integración acordados por ambos bloques y las filas propias de `docs/PROGRESS.md`. Solo Arquitectura edita `tests/unit/test_contracts.py` y `tests/mocks/`. Para reproducir un caso adicional, usar un fixture local de la prueba o proponer su incorporación a los fixtures compartidos.

## Etapa final de integración

El trabajo en `src/cli/` y `src/ui/` empezará únicamente cuando A1–A4 y B1–B2 estén integrados en `main`. El responsable de la fachada compondrá las interfaces públicas y verificará el `PipelineReport` tanto con entradas válidas como con diagnósticos parciales. El responsable del Workbench consumirá exclusivamente esa fachada y probará la visualización del informe y la descarga de JUnit. Cada entrega escribe en su propia carpeta, con las excepciones de pruebas y progreso indicadas arriba. Los cambios algorítmicos que requiera la integración corresponden al módulo propietario.

## Git

1. Crear ramas cortas desde la rama principal tras acordar el repositorio compartido, por ejemplo `a/parser-ast`, `b/symbolic` y `b/solver`. Cada cambio mantiene una carpeta de implementación y sus excepciones.
2. Antes de integrar, actualizar desde la rama principal, ejecutar `python -m pytest -q` y abrir una revisión con alcance, decisiones y salida de pruebas. En Git, versionar la gramática y las instrucciones de generación. Regenerar lexer, parser y Visitor con una versión ANTLR compatible con el runtime.
3. Coordinar cambios a contratos en una revisión de Arquitectura que actualice esquema, mocks, pruebas y consumidores juntos. Revisar con el otro bloque cualquier cambio de formato antes de integrarlo.
4. Actualizar únicamente las filas propias de [PROGRESS.md](PROGRESS.md) y adjuntar el comando y resultado. Marcar `VALIDADO` tras reproducir las comprobaciones correspondientes.

## Mocks de arranque para B1

Cargar los dos JSON de cada par con `ControlFlowGraph.from_json()` y comparar por posición y tipo de entrada. El test de contrato comprueba la forma y el ida y vuelta. Los resultados semánticos de esta tabla son criterios de aceptación para B1.

| Fixtures | Expectativa |
| --- | --- |
| `pair1_equiv_v1.json` / `pair1_equiv_v2.json` | `max(int a, int b)`. `EQUIVALENT` con consulta de diferencia `UNSAT`. Cubrir el empate `a == b`. |
| `pair2_bug_v1.json` / `pair2_bug_v2.json` | `isAdult(int age)`. `NON_EQUIVALENT` con `SAT` y `age = 18`. Original `true` y modificada `false`. |
| `pair3_nested_v1.json` / `pair3_nested_v2.json` | `adjust(int n, boolean bump)`. `EQUIVALENT`. Si `n > 0`, devuelve `n + 1` cuando `bump` es verdadero y `n - 1` en otro caso. Si `n <= 0`, devuelve `0`. V1 reasigna `x` en cada rama. V2 introduce la reasignación intermedia `x = x + 1` en la rama interna verdadera. Verificar que el retorno use la última versión de `x` de cada camino. |

Validación inicial desde la raíz con Python 3.10 o posterior:

~~~powershell
python -m pip install -r requirements.txt
python -m pytest -q
~~~

