# Arquitectura de SemanticGuard

La definición académica está en [project_definition.md](../project_definition.md). Estas decisiones rigen las rebanadas verticales del equipo. La numeración de fases de este arranque describe entregas funcionales y es independiente de las etapas de desarrollo de la sección 23 de la definición.

~~~mermaid
flowchart LR
    UI[Workbench Streamlit] -->|v1 y v2 o solicitud de propuesta| CLI[Fachada CLI]
    CLI --> A1[A1 Parser] --> A2[A2 Semántica] --> A3[A3 CFG]
    A2 --> A4[A4 Transformer]
    A4 -->|Fuente propuesta| A1
    A3 --> B1[B1 Exploración SSA y comparación Z3]
    B1 -->|Testigo reproducido en Java| B2[B2 JUnit]
    A1 & A2 & A3 & A4 & B1 & B2 --> R[PipelineReport de la fachada]
    R --> UI
~~~

| Módulo | Responsabilidad |
| --- | --- |
| `src/parser` | `MiniJava.g4`, generación de lexer y parser ANTLR v4 y Visitor hacia el AST. Regenerar los archivos de ANTLR con la misma versión que la del runtime. |
| `src/semantics` | Resolver referencias y tipos, comprobar inicialización y retornos y producir AST resuelto y `SymbolTable`. |
| `src/cfg` | Bajar el AST a bloques básicos, producir JSON y exportar AST y CFG a DOT con Graphviz. Renderizar PNG requiere el ejecutable Graphviz. |
| `src/transformer` | Proponer refactorizaciones y regenerar Java desde el AST. Priorizar los retornos booleanos y la reducción de condicionales anidados. Volver a validar y comparar antes de recomendar la propuesta. |
| `src/symbolic` | Explorar el CFG, construir condiciones de camino y producir resultados simbólicos serializables. |
| `src/solver` | Traducir términos propios a Z3, verificar factibilidad y diferencias, extraer testigos y verificar su reproducción concreta en el modelo. |
| `src/testgen` | Emitir JUnit 5 con el valor o excepción de la versión de referencia cuando un testigo se reproduce en Java. |
| `src/cli/` | Fachada de integración y punto de entrada desde terminal. |
| `src/ui/` | SemanticGuard Workbench en Streamlit. Consume la API pública de la fachada. |

## Capa de Orquestación y Visualización Web

En la etapa final, `src/cli/` coordinará A1–A4 y B1–B2 mediante sus interfaces públicas. En una comparación directa procesará v1 y v2. En una refactorización solicitará una propuesta a A4 y usará los CFG del original y de la fuente regenerada para la comparación. B2 aportará el archivo JUnit cuando exista un testigo reproducible en Java.

La fachada devolverá un `PipelineReport` serializable a JSON. Para cada versión reunirá la fuente, los artefactos disponibles de cada etapa (AST, tabla de símbolos, CFG y textos DOT), las rutas con sus condiciones, enlaces SSA y resultados terminales. El informe incluirá la propuesta cuando corresponda, el veredicto, las razones de incertidumbre o el contraejemplo con los resultados de ambas versiones y, cuando B2 genere una prueba, su nombre y contenido. Ante errores léxicos, sintácticos o semánticos, la fachada recogerá la etapa, la versión, la ubicación y la causa. Devolverá los artefactos ya obtenidos e identificará las etapas omitidas, sin propagar excepciones no controladas a la interfaz.

`src/ui/` presentará dos editores lado a lado para v1 y v2 o la propuesta regenerada. Consumirá exclusivamente `src/cli/`. A partir del informe, Streamlit renderizará de forma nativa los textos Graphviz DOT de AST y CFG, permitirá seleccionar caminos y examinar sus condiciones y versiones SSA, mostrará el veredicto de Z3 y su evidencia, y ofrecerá la descarga directa del `*Test.java` generado. Si una etapa falla, el usuario podrá localizar el diagnóstico en la versión correspondiente.

### Estructura prevista

~~~text
src/
  contracts/                      Modelos compartidos
  parser/  semantics/  cfg/        A1–A3
  transformer/                    A4
  symbolic/  solver/  testgen/     B1–B2
  cli/                            Orquestación y PipelineReport
  ui/                             Workbench en Streamlit
~~~

Una extensión para VS Code queda como posible cliente futuro de la fachada.

## Frontera CFG

El Bloque A entrega un `ControlFlowGraph` por función. El Bloque B recibe el JSON a través de `ControlFlowGraph.from_json()`. La versión inicial del esquema es `schema_version: 1`. Cada grafo incluye la firma (parámetros en orden, tipo de retorno), la tabla de símbolos, los bloques, las aristas y los IDs de entrada y salida. Los símbolos locales de la tabla corresponden a las declaraciones retenidas en los bloques, aunque la tabla semántica de la unidad pueda incluir más declaraciones. El parser puede dejar `symbol_id` sin resolver en el AST. El CFG requiere IDs resueltos para parámetros, declaraciones y referencias.

El campo `instructions` conserva el orden y admite declaraciones, asignaciones y retornos. Las estructuras de control viven en las aristas. Una bifurcación se representa con exactamente una arista `TRUE` y otra `FALSE` que contienen la misma expresión, evaluada una vez. La segunda toma su negación lógica. Un salto `UNCONDITIONAL` lleva `condition: null`. Un bloque de salida termina en `ReturnStmtNode` y carece de aristas salientes. Las excepciones durante evaluación se registran como resultados simbólicos de camino. La Fase 1 exige un grafo acíclico. En Fase 2, el CFG conserva ciclos estructurados y el motor simbólico controla el desenrollado.

Los nodos AST llevan el discriminador `kind` con el nombre de la clase y coordenadas `line` (base 1) y `column` (base 0), según ANTLR. Las colecciones se guardan como tuplas en Python y arreglos en JSON. El decodificador rechaza campos desconocidos, tipos incorrectos y claves JSON duplicadas. Los cuatro métodos de serialización también funcionan en objetos anidados.

## Identidad y SSA

Cada ámbito tiene un `scope_id` estable dentro de la unidad, con `parent_scope_id` que apunta al ámbito exterior. Cada declaración tiene un `symbol_id` independiente de su nombre. El CFG transporta esos IDs para distinguir declaraciones homónimas en ámbitos separados. El resolvedor asigna IDs reproducibles dentro de cada versión. El comparador no depende de que se repitan entre versiones.

Cada camino conserva un entorno propio. Una escritura crea una versión SSA para el `symbol_id` correspondiente y evalúa primero el lado derecho usando las versiones anteriores. Las versiones comienzan en cero. La identidad de `SSARef` incluye `namespace`, `symbol_id` y `version`. El espacio de nombres distingue versión comparada y origen de definición para que ramas divergentes mantengan sus propias restricciones. Los parámetros de ambas versiones se alinean por posición y tipo mediante `InputRef`. El motor puede mantener estados separados en un punto de reunión, sin nodos phi en esta fase.

`SymbolicState` transporta la ubicación, enlaces SSA y restricciones. `ExecutionPath` añade los IDs recorridos y el resultado terminal. `SymbolicExpr` usa literales, referencias de entrada, referencias SSA y operaciones tipadas. Un retorno, una excepción y un camino truncado llevan variantes distintas. Los contraejemplos guardan los valores de entrada por posición con los comportamientos de ambas versiones. Z3 vive en `src/solver`. El JSON se compone de datos propios, independientes del contexto y de las clases de Z3.

## Modelo de comparación y errores

Fase 1 usa `z3.Int` sobre ℤ y `z3.Bool`. Esto reduce la complejidad del arranque y difiere del modelo de `BitVec(32)` de la sección 9.4. Conservar la aritmética Java de 32 bits requerirá un perfil explícito de análisis. La especificación del [subconjunto](LANGUAGE_SUBSET.md) fija división truncada hacia cero, restos con signo del dividendo, evaluación de izquierda a derecha, cortocircuito y `ArithmeticException` por divisor cero. La semántica de `div` y `mod` de SMT-LIB difiere con operandos negativos. [Java Language Specification, capítulo 15](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html) · [SMT-LIB, teoría Ints](https://smt-lib.org/theories-Ints.shtml).

Comparar resultados de caminos compatibles bajo las mismas entradas. Son observables el valor devuelto y la clase de excepción. Una diferencia reproducida mediante evaluación concreta del modelo basta para `NON_EQUIVALENT`, incluso si quedan caminos sin analizar. `EQUIVALENT` exige cobertura completa y consultas de diferencia `UNSAT`. Si falta cobertura y no se reprodujo un testigo, usar `UNKNOWN`. Eso incluye tiempos máximos de Z3, estados pendientes, candidatos sin reproducir y bucles capaces de continuar tras `k` iteraciones. En la Fase 2 se permite evaluar la guarda tras la iteración `k`. Solo se trunca la continuación factible o de factibilidad desconocida que requeriría una iteración adicional.

Los errores léxicos, sintácticos, semánticos, JSON mal formado y firmas incompatibles producen diagnósticos de `INVALID_INPUT`. Las construcciones reconocidas fuera del alcance se reportan como `UNSUPPORTED` y las fallas internas como `ANALYSIS_ERROR`. Estos estados pertenecen al reporte, mientras que `Verdict` contiene `EQUIVALENT`, `NON_EQUIVALENT` y `UNKNOWN`. Los dos últimos corresponden a `NOT_EQUIVALENT` e `INCONCLUSIVE` de la sección 16.

Antes de emitir JUnit 5, comprobar que la entrada se pueda representar en Java y que la ejecución sobre ambas versiones reproduzca los resultados del testigo. Para un retorno usar `assertEquals` y para una excepción de referencia usar `assertThrows`. Si hay una entrada fuera de rango o Java diverge del modelo matemático, conservar el testigo del modelo junto al diagnóstico de reproducción y omitir la prueba. La validación concreta debe respetar los límites de recursos de la definición académica.

Para Fase 2, la representación de bucles y la política de exploración se definen en el [contrato CFG v2](CONTRATO_CFG_V2.md).
