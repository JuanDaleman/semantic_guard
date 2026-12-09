# SemanticGuard · Guía de implementación para el desarrollador 2

El primer entregable es un comparador que reciba dos funciones representadas como grafos de flujo de control (CFG) y conteste si una misma entrada puede producir resultados distintos. El segundo convierte una diferencia reproducible en una prueba JUnit 5. La fachada y el Workbench se desarrollan después de integrar A1–A4 y B1–B2 en `main`.

## 1. Preparar el relevo

El tablero registra A1–A4 y B1a como validados, con 181 pruebas en la última ejecución documentada de B1a. A4 ya regenera y reanaliza propuestas. Su estado sin comparador es `PENDING_B1`. B1a ya explora funciones acíclicas y entrega caminos simbólicos. El desarrollo empieza en estas interfaces públicas.

| Entrega | Carpeta de implementación | Entrada → salida | Evidencia para cerrar |
| --- | --- | --- | --- |
| B1b · Comparación | `src/solver/` | Dos CFG → `EquivalenceResult` | Tres pares de referencia y dos propuestas reales de A4 |
| B2 · Regresión | `src/testgen/` | Testigo, firma y ambas fuentes → prueba Java o diagnóstico | La misma prueba pasa con la original y falla con la modificada |
| Fachada de integración | `src/cli/` | Fuentes y modo de análisis → `PipelineReport` serializable | Comparación directa, refactorización y diagnóstico parcial |
| Workbench | `src/ui/` | Entrada del usuario e informe de la fachada → vista interactiva | Recorrido completo y descarga del archivo de B2 |

Lee la [arquitectura](ARCHITECTURE.md), el [subconjunto del lenguaje](LANGUAGE_SUBSET.md) y el [flujo de trabajo](TEAM_WORKFLOW.md). Comprueba que tu revisión incluye B1a (`c3992f3`). Con Python 3.10 o posterior, instala las dependencias y ejecuta la línea base desde la raíz. En una copia limpia, la suite completa requiere Java y la generación previa del parser con el JAR oficial de ANTLR 4.13.2.

```text
python -m pip install -r requirements.txt
python src/parser/generate.py RUTA_AL_JAR
python -m pytest -q
```

Trabaja en una rama por entrega. Limita las escrituras a la carpeta asignada, las pruebas unitarias propias, las pruebas de integración acordadas y la fila correspondiente de [PROGRESS.md](PROGRESS.md). Los contratos y los seis mocks son compartidos. Si una interfaz impide avanzar, reproduce el problema con un caso pequeño y revísalo con Arquitectura antes de cambiarla.

## 2. B1b · Comparar los caminos con Z3

**API de entrega:** `from src.solver import compare`, con firma `compare(original_cfg, modified_cfg) -> EquivalenceResult`. Es la función que A4 ya acepta en `propose(validado, compare)`. Usa [el explorador de B1a](../src/symbolic/explorer.py) y los [modelos simbólicos](../src/contracts/symbolic_models.py).

1. **Validar y explorar.** Comprueba aridad, tipos de parámetros por posición y tipo de retorno. Explora ambos CFG con espacios de nombres distintos, por ejemplo `original` y `modified`. Lee el estado y los diagnósticos de cada informe antes de consumir sus caminos. B1a coloca los caminos en `original_paths` en ambas llamadas. Un ciclo produce `UNSUPPORTED`; una firma incompatible corresponde a `INVALID_INPUT`. Documenta cómo llegan esos diagnósticos al llamador sin convertirlos en un veredicto.
2. **Traducir los términos.** Representa `int` con enteros matemáticos de Z3 y `boolean` con booleanos. Comparte los símbolos de entrada por posición y tipo. Para cada referencia SSA conserva la identidad completa `(namespace, symbol_id, version)`. Para división con divisor distinto de cero, divide las magnitudes y aplica el signo del cociente. Calcula el resto como `a - b*q`. Así, `-7 / 3` vale `-2` y `-7 % 3` vale `-1`.
3. **Formar la consulta de diferencia.** Para cada par de caminos, exige simultáneamente las condiciones de ambos, las igualdades de **todos** sus enlaces SSA y una diferencia entre los resultados terminales. Un camino que devuelve la última versión de una variable necesita también su cadena de definiciones. Compara retornos por valor y excepciones por clase. Retorno y excepción son resultados distintos. Aísla las restricciones de cada consulta. Si inyectas factibilidad en B1a, descarta un candidato solo tras demostrar que es insatisfacible.
4. **Reproducir el candidato.** Si Z3 responde `SAT`, extrae entradas concretas en orden de firma y reejecuta las instrucciones y guardas de ambos CFG. Respeta el orden de evaluación, el cortocircuito y las excepciones. Compara los dos resultados observados con los predichos. Esta comprobación independiente detecta errores de traducción que pasarían inadvertidos al consultar dos veces el mismo modelo.
5. **Decidir.** Una diferencia reproducida da `NON_EQUIVALENT` con un `Counterexample(inputs, original, modified)`, incluso si quedan otros caminos pendientes. `EQUIVALENT` exige cobertura completa y consultas de diferencia insatisfacibles. Si quedan consultas desconocidas, se agota el presupuesto o falla la reproducción y no hay otro testigo confirmado, devuelve `UNKNOWN` con sus motivos. Mantén los objetos Z3 dentro del adaptador.

### Pruebas de aceptación de B1b

Carga cada versión desde [tests/mocks](../tests/mocks/) con `ControlFlowGraph.from_json()`. Estos resultados son expectativas para la implementación.

| Archivos v1/v2 | Qué debe demostrar la prueba |
| --- | --- |
| `pair1_equiv_v1.json`, `pair1_equiv_v2.json` | `max` es equivalente, incluido el empate. |
| `pair2_bug_v1.json`, `pair2_bug_v2.json` | `age = 18` reproduce la diferencia entre `>= 18` y `> 18`. Original `true`, modificada `false`. |
| `pair3_nested_v1.json`, `pair3_nested_v2.json` | `adjust` es equivalente. Las dos ramas internas y la salida para `n <= 0` usan la definición SSA correcta. |

Añade casos de parámetros renombrados, enteros fuera de 32 bits, divisores negativos y cero, excepción frente a retorno y un resultado desconocido reproducible sin depender del reloj. En `tests/integration/test_transformer_solver.py`, pasa el comparador real a A4. Comprueba `EQUIVALENT` y `recommended is True` para las reglas `boolean-return` y `merge-nested-if`. Para la segunda, usa una división en la guarda interior y verifica que, con divisor cero, omitir esa guarda devuelve normalmente y evaluarla produce `java.lang.ArithmeticException`.

## 3. B2 · Convertir un testigo en una prueba JUnit 5

1. Recibe el contraejemplo reproducido, el método objetivo, su firma y las fuentes original y modificada. Usa como oráculo el resultado de la versión original. Los datos del testigo por sí solos no identifican qué método Java debe invocarse.
2. Verifica que los argumentos se puedan representar en Java. Compila las funciones aisladas dentro de una clase auxiliar y ejecútalas por separado con la misma entrada y límites de recursos. Compara los resultados con el testigo. Java usa enteros de 32 bits y puede desbordarse incluso con entradas representables. Si la reproducción en Java difiere, conserva el diagnóstico y el testigo del modelo.
3. Cuando se reproduzca la diferencia, genera un archivo determinista `*Test.java` con JUnit 5. Usa `assertEquals` para el retorno original y `assertThrows` para su clase de excepción. Devuelve nombre y contenido para que tanto la CLI como la web puedan entregar el mismo archivo.
4. Compila y ejecuta **la misma prueba** contra las dos versiones con un JDK y un ejecutor JUnit 5. Para `isAdult(18)`, la aserción debe esperar `true`. Verifica que pasa en v1 y falla por la aserción en v2. Distingue un fallo de compilación o de infraestructura de una regresión reproducida. Cubre también excepciones, incompatibilidad con la aritmética Java y ausencia de testigo.

## 4. Etapa final · Fachada y Workbench

**Condición de inicio:** A1–A4 y B1–B2 integrados en `main`. Implementa primero la fachada y usa su informe como única interfaz del Workbench.

- **Fachada.** Para comparación directa, procesa cada fuente con `parse → analyze → build_cfgs`, selecciona métodos compatibles y llama al comparador. Para refactorización, llama a `propose(validado, compare)`. Reúne por versión fuentes, AST, símbolos, CFG, DOT, caminos, condiciones y enlaces SSA. Añade veredicto, motivos, contraejemplo y archivo JUnit cuando proceda. Ante un diagnóstico conserva etapa, versión, ubicación, artefactos disponibles y etapas omitidas. Verifica la serialización del futuro `PipelineReport` con una comparación equivalente, otra con testigo, una propuesta y una fuente inválida.
- **Workbench.** En Streamlit presenta v1 junto a v2 o a la propuesta elegida. Renderiza los textos DOT de la fachada, permite seleccionar un camino y seguir sus versiones SSA hasta el retorno o excepción, y muestra el veredicto con su evidencia. Habilita la descarga solo cuando el informe contenga el archivo generado por B2. Prueba también la navegación por un informe parcial tras un error de entrada. La interfaz consume exclusivamente `src/cli/`.

## 5. Cierre de cada entrega

Ejecuta primero las pruebas del módulo, después las de integración aplicables y al final `python -m pytest -q`. Revisa `git status --short --untracked-files=all`. Entrega para auditoría la firma pública, un comando manual reproducible, el resultado real de las pruebas y las limitaciones pendientes. Actualiza solo tu fila del tablero. Para el cierre de extremo a extremo, usa el caso de los 18 años: debe poder seguirse desde la edición de las dos fuentes hasta la descarga de una prueba cuya diferencia se haya reproducido en Java.
