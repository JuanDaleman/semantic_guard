# Guía de Uso y Usabilidad · SemanticGuard

Esta guía explica paso a paso cómo instalar, ejecutar y aprovechar **SemanticGuard** tanto desde su interfaz gráfica (**Workbench en Streamlit**) como desde la **línea de comandos (CLI)** y como **librería Python**.

---

## 1. Requisitos e instalación

Necesitas:
- **Python 3.10 o superior** (probado en Python 3.12 y 3.14).
- **JDK de Java** (`java` y `javac`, por ejemplo OpenJDK 17 o superior) para generar el parser ANTLR y ejecutar la verificación JUnit 5.
- **Conexión a internet** únicamente para descargar dependencias y los dos archivos `.jar` la primera vez.

### Paso 1 · Crear y activar el entorno virtual

**macOS / Linux (Bash o Zsh):**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell):**
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

> **Nota para macOS con Homebrew:** Si tienes OpenJDK instalado con Homebrew y `javac -version` muestra error de sistema, expón el JDK en tu terminal:
> ```bash
> export PATH="/opt/homebrew/opt/openjdk@17/bin:$PATH"
> ```

### Paso 2 · Instalar dependencias, descargar JARs y generar el parser

Ejecuta desde la raíz del repositorio:

```bash
python -m pip install -r requirements.txt "antlr4-python3-runtime==4.13.2"
python -c "from pathlib import Path; Path('.venv/tools').mkdir(parents=True, exist_ok=True)"
python -c "from urllib.request import urlretrieve; urlretrieve('https://www.antlr.org/download/antlr-4.13.2-complete.jar', '.venv/tools/antlr-4.13.2-complete.jar')"
python -c "from urllib.request import urlretrieve; urlretrieve('https://repo1.maven.org/maven2/org/junit/platform/junit-platform-console-standalone/1.11.4/junit-platform-console-standalone-1.11.4.jar', '.venv/tools/junit-platform-console-standalone-1.11.4.jar')"
python src/parser/generate.py .venv/tools/antlr-4.13.2-complete.jar
```

### Paso 3 · Comprobar que todo funciona

```bash
python -m pytest -q
```

Todas las pruebas deben pasar en verde.

---

## 2. Uso de la interfaz gráfica (SemanticGuard Workbench)

### Cómo iniciarla

Desde la raíz del proyecto (con el entorno virtual activo):

```bash
python -m streamlit run src/ui/app.py --global.developmentMode=false --server.address=localhost --server.port=8501 --server.headless=true
```

Abre **http://localhost:8501** en tu navegador.

*(Si el puerto `8501` está ocupado, cámbialo por `8502` en el comando y en el navegador. Para cerrar el servidor, pulsa `Ctrl+C`.)*

### Recorrido por la pantalla

1. **Barra lateral izquierda (Configuración):**
   - **Casos de ejemplo:** Desplegable con **9 ejemplos precargados** (6 de Fase 1 y 3 de Fase 2 con bucles `while`, `for` y bucles anidados). Elige uno y pulsa **Cargar ejemplo**.
   - **Modo de trabajo:**
     - **Comparación directa (v1 vs v2):** Compara dos implementaciones escritas o pegadas lado a lado.
     - **Refactorización asistida:** Analiza un código original, propone simplificaciones estructurales y las valida automáticamente con Z3.
   - **Cota de bucles (Fase 2):**
     - Activa la casilla **Activar límite de iteraciones (k)** y elige `k >= 0` cuando tu código contenga `while` o `for`.
     - Si el código tiene bucles y dejas esta casilla desactivada, la herramienta informará `UNSUPPORTED` indicando que falta fijar la cota `k`.
   - **Tiempo máximo Z3 (ms)** y **Método específico (opcional)** cuando el archivo contiene varias funciones.

2. **Editores lado a lado (Zona superior):**
   - Escribe o modifica métodos MiniJava directamente (sin envolverlos en `class`).
   - Pulsa **Analizar equivalencia** (o **Proponer y validar refactorizaciones**).

3. **Panel de Veredicto y descarga JUnit 5 (Zona media):**
   - **Verde (`EQUIVALENT`):** Ambas versiones coinciden en todos los caminos cubiertos.
   - **Rojo (`NON_EQUIVALENT`):** Muestra las entradas del contraejemplo, el resultado de `v1`, el resultado de `v2` y, si Java real reprodujo la diferencia, el código de `*RegressionTest.java` junto al botón **Descargar `<Nombre>RegressionTest.java`**.
   - **Amarillo (`UNKNOWN`):** Muestra el motivo exacto de incertidumbre (por ejemplo `LOOP_LIMIT:L:1` si la cota `k` fue insuficiente para completar el bucle).
   - **Diagnósticos parciales (`INVALID_INPUT` / `UNSUPPORTED`):** Si hay un error léxico, sintáctico o semántico, muestra tabla con versión, etapa, línea/columna y causa, conservando los artefactos válidos ya calculados.

4. **Pestañas de inspección (Zona inferior):**
   - **Grafos CFG:** Diagramas de flujo de `v1` y `v2` lado a lado. Cuando hay contraejemplo, marca en rojo la ruta recorrida y anota cuántas veces se visitó cada bloque de bucle (`visitas: xN`).
   - **Caminos simbólicos y SSA:** Permite elegir cualquier camino para ver su secuencia de bloques, visitas repetidas, motivo de corte (`TruncatedOutcome`), condiciones lógicas (*Path Condition*), tabla de versiones SSA y el grafo resaltado para ese camino específico.
   - **AST y Símbolos:** Árbol sintáctico visual y tabla de variables/parámetros/ámbitos.
   - **Diff y JSON:** Diferencia línea a línea entre `v1` y `v2` (o propuesta) y botón para descargar el `PipelineReport` completo en `.json`.

---

## 3. Ejemplos guiados (listos para demostración)

### Caso A · Bug de valor límite (`isAdult`, Fase 1)
1. En la barra lateral selecciona **Bug limite: isAdult (18 anos)** y pulsa **Cargar ejemplo**.
2. Pulsa **Analizar equivalencia**.
3. Observarás:
   - Veredicto **`NON_EQUIVALENT`**.
   - Contraejemplo: `age = 18` → Original `true`, Modificada `false`.
   - En la pestaña **Grafos CFG**, las rutas divergentes aparecen resaltadas en rojo.
4. Pulsa **Descargar IsAdultRegressionTest.java** y guárdalo en `.venv/tools/IsAdultRegressionTest.java`.
5. Para comprobar en terminal que la misma prueba **pasa en `v1` y falla en `v2`** con JUnit 5:
   ```bash
   python -c "from pathlib import Path; from src.ui.presets import PRESETS; from src.testgen import GeneratedJUnitTest, verify_junit_test; p=Path('.venv/tools/IsAdultRegressionTest.java'); t=GeneratedJUnitTest(p.name,p.stem,'Target',p.read_text(encoding='utf-8')); demo=next(x for x in PRESETS if x.title.startswith('Bug limite: isAdult')); runs=[verify_junit_test(t,s) for s in (demo.v1,demo.v2)]; print(*[f'{v}: {r.status.value} | {r.diagnostic}' for v,r in zip(('v1','v2'),runs)],sep='\n')"
   ```

### Caso B · Efecto de la cota `k` en un bucle `while` (Fase 2)
1. Selecciona **Bucles (Fase 2): cota exacta while** (`while (i < 2) { i = i + 1; }` vs `return 2;`) y pulsa **Cargar ejemplo**.
2. Cambia **Límite máximo de iteraciones (k)** a `1` y pulsa **Analizar equivalencia**:
   - Resultado: **`UNKNOWN`** porque tras la primera iteración la guarda `i < 2` sigue verdadera y se alcanza `LOOP_LIMIT`.
   - En la pestaña **Caminos simbólicos y SSA** verás el aviso de corte resaltado en ámbar sobre la cabecera del bucle.
3. Cambia `k` a `2` y vuelve a pulsar **Analizar equivalencia**:
   - Resultado: **`EQUIVALENT`**, ya que tras la segunda iteración la guarda `2 < 2` resulta falsa y el bucle termina devolviendo `2`.

### Caso C · Diferencia en un bucle `for` con prueba JUnit 5 (Fase 2)
1. Selecciona **Bucles (Fase 2): diferencia en for** (`i < 2` vs `i < 1`) y pulsa **Cargar ejemplo** (activa `k = 2`).
2. Pulsa **Analizar equivalencia**:
   - Resultado: **`NON_EQUIVALENT`** con entradas vacías `()`, Original `2` y Modificada `1`.
   - En **Grafos CFG** se muestran las visitas repetidas al encabezado del bucle y las aristas `(regreso)`.
   - Se genera y habilita la descarga de **`FRegressionTest.java`** con `assertEquals(2, target.f());`, que pasa en `v1` y falla en `v2`.

---

## 4. Uso desde la terminal (CLI)

Puedes ejecutar análisis sin abrir el navegador mediante `python -m src.cli`:

### Comparar dos archivos MiniJava
```bash
# Sin bucles (Fase 1)
python -m src.cli compare v1.java v2.java --junit-out ./out_tests

# Con bucles (Fase 2, indicando la cota -k)
python -m src.cli compare loop_v1.java loop_v2.java -k 2 --junit-out ./out_tests --json-out ./report.json
```

### Proponer y validar refactorizaciones
```bash
python -m src.cli refactor original.java -k 2 --json-out ./refactor_report.json
```

### Opciones principales de la CLI

| Bandera | Descripción |
| --- | --- |
| `-k`, `--max-loop-iterations N` | Límite de iteraciones por bucle (`N >= 0`). Obligatorio para código con `while` o `for`. |
| `--function NOMBRE` | Selecciona un método específico si el archivo tiene varios. |
| `--modified-function NOMBRE` | Permite emparejar un método renombrado en `v2`. |
| `--timeout-ms MS` | Tiempo límite por consulta Z3 (por defecto `5000`). |
| `--replay-max-steps N` | Límite de pasos para el replay concreto sobre el CFG (por defecto `10000`). |
| `--no-testgen` | Omite la compilación/generación JUnit 5 en modo `compare`. |
| `--json` | Imprime el `PipelineReport` completo en formato JSON por salida estándar. |
| `--json-out RUTA` | Guarda el `PipelineReport` JSON en un archivo. |
| `--junit-out CARPETA` | Escribe el archivo `*RegressionTest.java` generado (si existe) en esa carpeta. |

---

## 5. Uso programático desde Python

```python
from src.cli import compare_sources, refactor_source

v1 = "int f() { int x = 0; for (int i = 0; i < 2; i = i + 1) { x = x + 1; } return x; }"
v2 = "int f() { int x = 0; for (int i = 0; i < 1; i = i + 1) { x = x + 1; } return x; }"

report = compare_sources(v1, v2, max_loop_iterations=2)
print(report.result.verdict)          # Verdict.NON_EQUIVALENT
print(report.result.counterexample)   # inputs=(), original=2, modified=1
print(report.testgen.test.file_name)  # FRegressionTest.java

# Exportar reporte completo a JSON
json_str = report.to_json()
```

---

## 6. Reglas rápidas de escritura MiniJava-SG

Para evitar errores de entrada en el editor:
- Escribe **solo métodos** (sin `public class ...`, sin `public`/`static`).
- Tipos permitidos: `int` y `boolean`.
- Los cuerpos de `if`, `else`, `while` y `for` **siempre llevan llaves `{ ... }`** (excepto `else if`).
- No uses `++`, `--`, `+=`, `break`, `continue`, arreglos ni llamadas a otros métodos (quedan fuera del subconjunto actual).

---

## 7. Solución de problemas frecuentes

| Problema | Causa probable | Cómo resolverlo |
| --- | --- | --- |
| `ModuleNotFoundError: ... MiniJavaLexer` | Falta regenerar el parser ANTLR (está ignorado en Git). | Ejecuta `python src/parser/generate.py .venv/tools/antlr-4.13.2-complete.jar`. |
| `UNSUPPORTED` al analizar código con `while`/`for` | No se activó la cota `k`. | Activa **Activar límite de iteraciones (k)** en la UI o pasa `-k 2` en la CLI. |
| `INFRASTRUCTURE_ERROR` al generar o ejecutar JUnit | Puede faltar el JDK o el JAR de JUnit 5, agotarse el tiempo o producirse una excepción antes de `assertEquals`. | Revisa el diagnóstico. Si indica `/ by zero`, comprueba la división en la versión modificada. Verifica también `javac -version` y la ruta del JAR en `.venv/tools/` o `JUNIT_CONSOLE_JAR`. |
| `COMPILATION_ERROR` al ejecutar la misma prueba contra un método renombrado | La prueba invoca el nombre original. | Expón la misma firma en ambas versiones para ejecutar la prueba sin editarla. |
| `JAVA_DIVERGED` o `NOT_REPRESENTABLE_IN_JAVA` | El contraejemplo matemático excede `int` de 32 bits o produce desbordamiento en Java. | Comportamiento esperado: SemanticGuard conserva el testigo del modelo matemático y evita emitir un test JUnit engañoso. |
| Puerto `8501` ocupado al iniciar Streamlit | Otra instancia ya está corriendo. | Cambia `--server.port=8501` por `--server.port=8502`. |
