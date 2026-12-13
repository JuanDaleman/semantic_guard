# Cómo Funciona SemanticGuard

**SemanticGuard** es un motor de análisis, refactorización y verificación semántica para funciones escritas en **MiniJava-SG** (un subconjunto de Java). Su propósito es responder una pregunta clave durante el mantenimiento y la refactorización de software:

> **“Si modifico o refactorizo una función, ¿conserva exactamente el mismo comportamiento observable para cualquier entrada posible? Y si no lo conserva, ¿qué entrada concreta demuestra el error?”**

A diferencia de un *linter* (que solo revisa estilo o patrones sintácticos) o de pruebas unitarias manuales (que solo prueban unos pocos valores), SemanticGuard razona simbólicamente sobre todos los caminos del programa con el solucionador **Z3**, confirma los fallos mediante ejecución concreta y genera automáticamente una prueba de regresión **JUnit 5** verificada en la JVM real.

---

## 1. Vista general del flujo (Pipeline)

```mermaid
flowchart LR
    SRC["Codigo fuente MiniJava (v1 y v2)"] --> A1["A1 Parser ANTLR -> AST"]
    A1 --> A2["A2 Analisis Semantico y Simbolos"]
    A2 --> A3["A3 Constructor de CFG (v1 / v2) y DOT"]
    A2 --> A4["A4 Refactorizador (AST -> Java)"]
    A4 -->|Propuesta regenerada| A1
    A3 --> B1["B1/B2.1 Exploracion Simbolica + SSA (con cota k)"]
    B1 --> SOL["B1b/B2.2 Comparador Z3 + Replay Concreto"]
    SOL -->|Testigo confirmado| TG["B2/B2.3 Verificador Java + JUnit 5"]
    A1 & A2 & A3 & A4 & B1 & SOL & TG --> CLI["Fachada CLI (PipelineReport JSON)"]
    CLI --> UI["Workbench Web (Streamlit)"]
```

---

## 2. Etapas del sistema paso a paso

### Etapa 1 · Análisis léxico, sintáctico y AST (`src/parser/`)
- **Entrada:** Código fuente MiniJava-SG (uno o más métodos aislados sin envoltura de clase ni modificadores).
- **Lenguaje soportado:**
  - **Fase 1:** Tipos `int` y `boolean`, variables locales, asignaciones, bloques `{ ... }`, condicionales `if / else if / else`, operador ternario `?:`, operadores aritméticos (`+`, `-`, `*`, `/`, `%`), relacionales (`<`, `<=`, `>`, `>=`, `==`, `!=`), lógicos con cortocircuito (`&&`, `||`, `!`) y `return`.
  - **Fase 2:** Bucles `while (cond) { ... }` y `for (init; guard; update) { ... }`.
- **Normalización de `for`:** Un bucle `for` se traduce estructuralmente a un bloque exterior con la inicialización y un `WhileStmtNode` que envuelve el cuerpo original en su propio bloque y coloca la actualización después y fuera de ese bloque. Así:
  - El índice del `for` es visible en guarda, cuerpo y actualización.
  - Una variable declarada dentro del cuerpo **no** escapa hacia la actualización.
  - Un `return` o una excepción dentro del cuerpo omite la actualización, igual que en Java.
- **Salida:** Un **AST propio e inmutable** independiente de las clases generadas por ANTLR, con línea y columna en cada nodo.

### Etapa 2 · Análisis semántico y tabla de símbolos (`src/semantics/`)
- Verifica que el programa sea válido antes de razonar sobre él:
  - Todas las variables existen y respetan su ámbito léxico (sin redeclaraciones activas).
  - Coincidencia estricta de tipos en expresiones, condiciones booleanas, asignaciones y `return`.
  - **Asignación definida:** ninguna variable puede leerse si existe un camino donde aún no fue inicializada.
  - **Retorno garantizado:** cada camino que termina normalmente en el método debe devolver un valor del tipo declarado (los bucles sin salida normal, como `while (true) {}`, se modelan sin inventar un retorno).
- **Salida:** AST resuelto (cada variable/parámetro recibe un `symbol_id` único e independiente del nombre) + `SymbolTable`.

### Etapa 3 · Grafo de flujo de control y diagramas DOT (`src/cfg/`)
- Baja el AST de cada método a un **CFG** compuesto por bloques básicos (declaraciones, asignaciones y retornos) unidos por aristas `UNCONDITIONAL`, `TRUE` y `FALSE`.
- **Esquema v1 vs. v2:**
  - Métodos sin bucles producen `ControlFlowGraph` (`schema_version = 1`).
  - Métodos con bucles producen `ControlFlowGraphV2` (`schema_version = 2`), que declara explícitamente:
    - `loops`: cada `LoopRegion(loop_id, header_id, member_block_ids, parent_loop_id)` con su cabecera de guarda, bloques miembros y anidamiento estricto.
    - `unreachable_block_ids`: terminales vacíos para salidas estructuralmente inalcanzables (por ejemplo, la rama `FALSE` de `while (true) {}`).
- Exporta tanto el AST como el CFG a formato **Graphviz DOT** (en v2, las cabeceras de bucle se dibujan como rombos y las aristas de regreso con línea punteada).

### Etapa 4 · Refactorización estructural (`src/transformer/`)
- Opera directamente sobre el AST validado y regenera código MiniJava limpio que vuelve a pasar por parser, semántica y CFG.
- Reglas actuales (aplicables también dentro de cuerpos de bucles):
  - `boolean-return`: convierte `if (cond) { return true; } else { return false; }` en `return cond;` (o `!cond`).
  - `merge-nested-if`: combina dos `if` anidados sin `else` en `if (c1 && c2)` conservando el orden de evaluación y el cortocircuito.
- Una propuesta **solo se marca como recomendada (`recommended = True`)** si el comparador Z3 demuestra `EQUIVALENT`. Si resulta `UNKNOWN` o `NON_EQUIVALENT`, nunca se recomienda automáticamente.

### Etapa 5 · Ejecución simbólica, SSA y bucles acotados (`src/symbolic/`)
En lugar de ejecutar el programa con números concretos al azar, el motor reemplaza los parámetros por símbolos (`InputRef`) y recorre los caminos posibles construyendo:
- **Path Condition:** conjunción de condiciones booleanas que deben cumplirse para recorrer ese camino.
- **Forma SSA (Static Single Assignment):** cada escritura a una variable crea una nueva versión inmutable (`namespace:symbol_id@version`), de modo que las ramas divergentes y las distintas iteraciones de un bucle nunca se sobrescriben entre sí.
- **Excepciones explícitas:** al evaluar `/` o `%`, el motor divide el análisis en divisor igual a cero (`ExceptionOutcome("java.lang.ArithmeticException")`) y divisor distinto de cero.
- **Política de bucles acotados (Fase 2):**
  - El parámetro opcional `max_loop_iterations = k` (`k >= 0`) fija cuántas veces puede entrar el cuerpo de cada bucle **por camino y por activación dinámica**.
  - Si un grafo tiene bucles y `k` no se especifica (`None`), se reporta `UNSUPPORTED` con diagnóstico.
  - Al llegar a la cabecera de un bucle con contador igual a `k`, la guarda **se evalúa una vez más**:
    - Si resulta `FALSE`, el bucle termina normalmente y el contador se descarta.
    - Si lanza excepción, el camino termina con esa excepción.
    - Si resulta `TRUE` factible (o factibilidad desconocida), el camino se trunca sin ejecutar el cuerpo adicional emitiendo `TruncatedOutcome("LOOP_LIMIT:<loop_id>:<k>")`.
  - En **bucles anidados**, cada vez que el bucle exterior reentra al bucle interior, el contador interior se reinicia en `0`, permitiendo que un bucle `2 × 2` complete `4` iteraciones internas con `k = 2`.

### Etapa 6 · Comparador Z3 y validación concreta (`src/solver/`)
1. **Alineación de firmas:** Compara por número/tipos de parámetros en orden y tipo de retorno (los nombres de los parámetros pueden cambiar libremente).
2. **Poda temprana:** Inyecta un verificador Z3 (`feasibility_checker`) en el explorador simbólico para descartar ramas demostrablemente imposibles (`UNSAT`) antes de multiplicar caminos.
3. **Traducción a Z3:** Usa enteros matemáticos ($\mathbb{Z}$) y booleanos (`z3.Int`, `z3.Bool`), traduciendo `/` y `%` con la **división truncada hacia cero de Java** (`-7 / 3 == -2`, `-7 % 3 == -1`), distinta de la división euclidiana por defecto de SMT-LIB.
4. **Consulta de diferencia:** Para cada par de caminos `(camino_v1, camino_v2)`, exige simultáneamente ambas condiciones de camino, todas sus cadenas de definiciones SSA y que los resultados difieran (retorno distinto, o retorno vs. excepción).
5. **Preferencia de testigos legibles:** Si Z3 responde `SAT`, intenta primero encontrar una entrada pequeña y representable en `int` de 32 bits (`[-100, 100]` y luego `[-2147483648, 2147483647]`) antes de usar enteros arbitrariamente grandes.
6. **Confirmación por replay concreto:** Reejecuta el testigo encontrado directamente sobre ambos CFG con un evaluador independiente (`src/solver/concrete.py`) para confirmar que la diferencia es real. Si el replay excede su límite de pasos (`replay_max_steps`), el testigo **no** se confirma.
7. **Reglas de veredicto:**
   - **`NON_EQUIVALENT`:** Basta un único testigo confirmado por replay concreto, incluso si otros caminos quedaron truncados.
   - **`EQUIVALENT`:** Exige cobertura completa (sin caminos truncados factibles ni consultas desconocidas) y todas las diferencias `UNSAT`.
   - **`UNKNOWN`:** Cuando no se encontró un testigo confirmado pero quedaron caminos truncados (por cota `k` o terminal inalcanzable), presupuesto de consultas agotado o resultados `unknown` de Z3. Dos ejecuciones truncadas **nunca** se declaran equivalentes.

### Etapa 7 · Reproducción en Java real y JUnit 5 (`src/testgen/`)
- Toma el contraejemplo confirmado y comprueba si las entradas caben en `int` de 32 bits de Java.
- Regenera el código MiniJava validado dentro de una clase auxiliar `Target`, compila y ejecuta `v1` y `v2` por separado en directorios temporales con **OpenJDK** (`javac` / `java`) y límites de memoria y tiempo (`-Xmx128m`, `timeout`).
- Si la JVM real reproduce la diferencia (sin divergencias por desbordamiento de 32 bits), genera un archivo determinista `*RegressionTest.java` en **JUnit 5** usando el comportamiento de `v1` como referencia:
  - `assertEquals(esperado, target.metodo(...))` si `v1` retorna un valor.
  - `assertThrows(java.lang.ArithmeticException.class, () -> target.metodo(...))` si `v1` lanza excepción.
- En los ejemplos de `isAdult(18)` y del `for` que devuelve 2 frente a 1, la misma prueba pasa en `v1` (`PASSED`) y falla por aserción en `v2` (`ASSERTION_FAILED`). La reproducción del contraejemplo en Java y la ejecución del archivo JUnit son comprobaciones distintas.
- Si `v1` devuelve un valor y `v2` lanza una excepción, la llamada a `v2` puede fallar antes de que `assertEquals` compare los valores. El verificador clasifica ese caso como `INFRASTRUCTURE_ERROR`. Si cambia el nombre del método, la prueba sigue llamando al nombre de `v1` y puede dar `COMPILATION_ERROR` en `v2`.

### Etapa 8 · Fachada de integración y Workbench (`src/cli/` y `src/ui/`)
- **`src/cli/`** compone todo el flujo en `compare_sources(...)` y `refactor_source(...)`, devolviendo un `PipelineReport` inmutable y serializable a JSON. Ante errores léxicos, sintácticos, semánticos o de configuración, captura diagnósticos con ubicación, conserva los artefactos parciales ya construidos e indica las etapas omitidas sin lanzar excepciones no controladas.
- **`src/ui/` (SemanticGuard Workbench)** es una aplicación en **Streamlit** que consume **exclusivamente `src/cli/`**. Renderiza los diagramas AST/CFG en el navegador (resaltando rutas, conteo de visitas en bucles y motivos de corte), permite inspeccionar condiciones de camino y versiones SSA, y habilita la descarga del archivo `*RegressionTest.java` solo cuando la diferencia fue reproducida en Java.

---

## 3. Mapa del repositorio

| Carpeta | Responsabilidad principal |
| --- | --- |
| `src/contracts/` | Modelos inmutables y serialización JSON estricta (AST, `SymbolTable`, CFG v1/v2, `LoopBound`, modelos simbólicos). |
| `src/parser/` | Gramática `MiniJava.g4` (ANTLR 4.13.2), generador y Visitor hacia el AST (incluye normalización de `for`). |
| `src/semantics/` | Resolución de símbolos, chequeo de tipos, ámbitos, asignación definida y retornos. |
| `src/cfg/` | Construcción de CFG v1/v2 y exportación de AST/CFG a Graphviz DOT. |
| `src/transformer/` | Reglas de refactorización sobre AST y regeneración de código fuente MiniJava. |
| `src/symbolic/` | Motor de ejecución simbólica, SSA y exploración acotada de bucles (desacoplado de Z3). |
| `src/solver/` | Traducción a Z3, poda de factibilidad, comparación de caminos y replay concreto independiente. |
| `src/testgen/` | Compilación/ejecución aislada en JDK, verificación JUnit 5 y generación de `*RegressionTest.java`. |
| `src/cli/` | Fachada `compare_sources`/`refactor_source`, `PipelineReport`, resaltado DOT y CLI `python -m src.cli`. |
| `src/ui/` | Interfaz web *SemanticGuard Workbench* en Streamlit y galería de ejemplos precargados. |
| `tests/` | Pruebas unitarias, de contrato, de integración y mocks v1/v2 (`tests/mocks/`). |

---

## 4. Limitaciones actuales y trabajo futuro (Fase 3)
- **Aritmética matemática vs. 32 bits:** El análisis simbólico modela `int` sobre $\mathbb{Z}$ (enteros matemáticos); cuando un testigo depende de valores fuera de 32 bits o de desbordamiento modular de Java, `testgen` conserva el testigo matemático y explica la divergencia sin emitir una prueba falsa. Un perfil futuro con `z3.BitVec(32)` permitiría detectar bugs de *overflow* directamente.
- **Alcance del lenguaje (Fase 3 pendiente):** Quedan fuera de las Fases 1 y 2 los arreglos (`int[]`), llamadas entre funciones auxiliares, `break`/`continue`, `++/--`, clases y estado externo.
