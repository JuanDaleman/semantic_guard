# SemanticGuard

SemanticGuard compara métodos escritos en un subconjunto de Java. El Workbench permite editar dos versiones, inspeccionar sus caminos de ejecución, encontrar con Z3 una entrada que produzca resultados distintos y descargar una prueba de regresión JUnit 5. Esta guía reproduce el caso `isAdult(18)` desde un clon limpio.

## 1. Preparar el entorno

Necesitas Git, Python 3.10 o posterior (la Fase 1 se probó con Python 3.12) y un **JDK** con `java` y `javac` disponibles en la terminal. Usa este mismo JDK para generar el parser y ejecutar las pruebas Java.

```sh
git clone https://github.com/JuanDaleman/semantic_guard.git
cd semantic_guard
java -version
javac -version
```

Crea y activa un entorno virtual desde la raíz. Elige los comandos de tu sistema.

**Windows · PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Si tienes Python 3.12 en el PATH y careces del lanzador `py`, usa `python -m venv .venv`. Si PowerShell bloquea la activación, puedes sustituir `python` por `.\.venv\Scripts\python.exe` en los siguientes comandos.

**macOS o Linux · Bash/Zsh**

```sh
python3 -m venv .venv
source .venv/bin/activate
```

En Windows con Git Bash, activa el entorno con `source .venv/Scripts/activate`.

## 2. Instalar dependencias y generar el parser

Los siguientes comandos funcionan en PowerShell y Bash desde la raíz. Guardan ambos JAR en `.venv/tools/`, una carpeta local que el verificador JUnit del proyecto busca automáticamente. La descarga inicial requiere conexión a internet.

```sh
python -m pip install -r requirements.txt "antlr4-python3-runtime==4.13.2"
python -c "from pathlib import Path; Path('.venv/tools').mkdir(parents=True, exist_ok=True)"
python -c "from urllib.request import urlretrieve; urlretrieve('https://www.antlr.org/download/antlr-4.13.2-complete.jar', '.venv/tools/antlr-4.13.2-complete.jar')"
python -c "from urllib.request import urlretrieve; urlretrieve('https://repo.maven.apache.org/maven2/org/junit/platform/junit-platform-console-standalone/1.11.4/junit-platform-console-standalone-1.11.4.jar', '.venv/tools/junit-platform-console-standalone-1.11.4.jar')"
python src/parser/generate.py .venv/tools/antlr-4.13.2-complete.jar
python -m pytest -q -ra
```

El generador comprueba la huella del JAR de ANTLR. Como referencia, la revisión de integración `71c3cda` pasó 226 pruebas. Para comprobar únicamente la demostración de esta guía, ejecuta:

```sh
python -m pytest -q -s tests/integration/test_ui_workbench.py::test_workbench_age_18_end_to_end_and_junit_download
```

## 3. Levantar el Workbench

```sh
python -m streamlit run src/ui/app.py --global.developmentMode=false --server.address=localhost --server.port=8501 --server.headless=true
```

Abre [localhost:8501](http://localhost:8501) y mantén la terminal abierta. La opción `--global.developmentMode=false` permite fijar el puerto incluso si el entorno activa el modo de desarrollo. Si el puerto está ocupado, cambia `8501` por `8502` tanto en el comando como en el navegador. Para detener el servidor, pulsa **Ctrl+C**.

## 4. Comparar las dos versiones y descargar la prueba

1. Selecciona **Bug limite: isAdult (18 anos)**. El editor original debe contener `age >= 18` y el modificado, `age > 18`.
2. Pulsa **Analizar equivalencia**. El resultado esperado es **NON_EQUIVALENT**, con **age = 18**, retorno original **true** y retorno modificado **false**.
3. Inspecciona la ruta resaltada en ambos grafos. La misma entrada toma ramas distintas al cambiar el operador de comparación.
4. Pulsa **Descargar IsAdultRegressionTest.java**. Guarda el archivo en `.venv/tools/` dentro del clon, o cópialo allí desde la carpeta de descargas. Conserva el nombre exacto. Su aserción debe ser `assertEquals(true, target.isAdult(18));`.

## 5. Ejecutar el archivo descargado contra ambas versiones

Abre una segunda terminal en la raíz del clon y activa el mismo entorno virtual. Este comando lee el archivo que descargaste, usa las fuentes del ejemplo del Workbench y ejecuta JUnit mediante el JDK local. El verificador prepara la clase auxiliar `Target` de cada versión en un directorio temporal y comprueba la identidad del método de prueba en el informe de JUnit.

```sh
python -c "from pathlib import Path; from src.ui.presets import PRESETS; from src.testgen import GeneratedJUnitTest, verify_junit_test; p=Path('.venv/tools/IsAdultRegressionTest.java'); t=GeneratedJUnitTest(p.name,p.stem,'Target',p.read_text(encoding='utf-8')); demo=next(x for x in PRESETS if x.title.startswith('Bug limite: isAdult')); runs=[verify_junit_test(t,s) for s in (demo.v1,demo.v2)]; print(*[f'{v}: {r.status.value} | {r.diagnostic}' for v,r in zip(('v1','v2'),runs)],sep='\n'); assert [r.status.value for r in runs]==['PASSED','ASSERTION_FAILED']"
```

| Versión | Resultado esperado de JUnit | Interpretación |
| --- | --- | --- |
| v1 · `age >= 18` | `PASSED` | La prueba observa el `true` de referencia. |
| v2 · `age > 18` | `ASSERTION_FAILED` | La misma prueba esperaba `true` y recibió `false`. |

El diagnóstico debe identificar `IsAdultRegressionTest#regressionForIsAdult()`. El fallo por aserción de v2 completa la demostración. Si aparece `INFRASTRUCTURE_ERROR`, comprueba primero `java -version`, `javac -version` y la presencia de `junit-platform-console-standalone-1.11.4.jar` en `.venv/tools/`. Si aparece un error de importación de `MiniJavaLexer` o `MiniJavaParser`, repite la generación del paso 2.

## Documentación del proyecto

- [Arquitectura y flujo de datos](docs/ARCHITECTURE.md)
- [Subconjunto de Java y semántica de enteros](docs/LANGUAGE_SUBSET.md)
- [Estado de los módulos](docs/PROGRESS.md)

## Fase 2

- [Plan de trabajo por agente](docs/PLAN_FASE_2.md)
- [Contrato CFG v2, cota de iteraciones y oráculos de prueba](docs/CONTRATO_CFG_V2.md)
