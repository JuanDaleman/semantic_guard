# SemanticGuard

> Motor de análisis, transformación y validación semántica de código fuente mediante traducción dirigida por la sintaxis, ejecución simbólica y generación automática de pruebas.

| Información | Descripción |
|---|---|
| Nombre del proyecto | SemanticGuard |
| Asignatura | Lenguajes de Programación |
| Área de conocimiento | Lenguajes de programación, compiladores y análisis de programas |
| Tipo de proyecto | Herramienta de análisis y transformación de código fuente |
| Estado | Planteamiento y definición |
| Versión del documento | 1.0.0 |
| Lenguaje de implementación propuesto | Python |
| Lenguaje objeto de análisis | Subconjunto de Java |
| Institución | Universidad Nacional de Colombia |

---

## 1. Introducción

El desarrollo de software moderno implica un proceso constante de modificación, mantenimiento, optimización y refactorización de código fuente. Durante estas actividades, los desarrolladores realizan cambios orientados a mejorar la legibilidad, reducir la complejidad, corregir errores o incorporar nuevas funcionalidades.

Sin embargo, incluso modificaciones aparentemente sencillas pueden introducir alteraciones no intencionadas en el comportamiento de un programa.

Las herramientas tradicionales de análisis estático permiten identificar patrones problemáticos, incumplimientos de convenciones, malos olores de código y determinados errores. Por su parte, las herramientas de refactorización permiten realizar transformaciones estructurales sobre el código fuente.

Aunque estas herramientas son de gran utilidad, identificar un problema estructural o proponer una transformación no implica necesariamente determinar si el comportamiento del programa se conserva después de realizar dicha modificación.

SemanticGuard surge como una propuesta para abordar esta problemática mediante la integración de conceptos propios de los lenguajes de programación, la teoría de compiladores, el análisis estático, la ejecución simbólica y la generación automática de pruebas.

El proyecto propone construir un motor capaz de analizar la estructura de un programa, representar sus posibles caminos de ejecución, realizar transformaciones sobre el código y evaluar si dichas transformaciones conservan o modifican su comportamiento observable.

Cuando se detecten diferencias semánticas, el sistema deberá proporcionar evidencia concreta mediante contraejemplos y casos de prueba reproducibles.

---

## 2. Planteamiento del problema

En los procesos de mantenimiento y evolución de software, determinar si una modificación conserva el comportamiento de un programa constituye un problema relevante.

Los mecanismos convencionales utilizados para abordar esta problemática incluyen:

- Revisión manual de código.
- Pruebas unitarias.
- Pruebas de regresión.
- Análisis estático.
- Herramientas de detección de malos olores.
- Herramientas de refactorización.
- Comparación textual entre versiones de código.

Sin embargo, estos mecanismos presentan diferentes limitaciones.

Las pruebas unitarias dependen de los casos definidos por los desarrolladores y no necesariamente contemplan todas las posibles entradas de un programa. Las comparaciones textuales identifican cambios en el código, pero no determinan directamente sus consecuencias sobre el comportamiento.

Asimismo, numerosas herramientas de análisis estático se concentran en detectar patrones específicos sin proporcionar necesariamente una explicación completa de las condiciones bajo las cuales una modificación produce resultados diferentes.

Por ejemplo, modificar un operador relacional de `<` a `<=` puede parecer un cambio menor, pero puede introducir una alteración en una regla de negocio cuando una entrada coincide exactamente con un valor límite.

Esto plantea la necesidad de construir herramientas capaces de analizar no solamente la estructura sintáctica de un programa, sino también las relaciones entre sus entradas, sus caminos de ejecución y sus posibles resultados.

### 2.1. Pregunta orientadora

¿Cómo utilizar técnicas de análisis léxico, análisis sintáctico, traducción dirigida por la sintaxis y ejecución simbólica para identificar, explicar y evaluar diferencias de comportamiento entre distintas versiones de un programa?

### 2.2. Preguntas específicas

- ¿Cómo representar internamente un programa para facilitar su análisis y transformación?
- ¿Cómo identificar los posibles caminos de ejecución de una función?
- ¿Cómo representar las condiciones necesarias para alcanzar cada camino?
- ¿Cómo determinar si dos implementaciones producen resultados diferentes para las mismas entradas?
- ¿Cómo generar automáticamente entradas que evidencien diferencias de comportamiento?
- ¿Cómo transformar código fuente preservando su semántica?
- ¿Cómo generar pruebas unitarias a partir de la información obtenida durante el análisis?

---

## 3. Justificación

El proyecto se fundamenta en la necesidad de aplicar los conceptos estudiados en la asignatura de Lenguajes de Programación a una problemática real de la ingeniería de software.

En lugar de limitarse a definir una gramática formal y utilizar una herramienta generadora de analizadores, SemanticGuard plantea la construcción de múltiples componentes posteriores al análisis sintáctico.

Estos componentes permitirán desarrollar mecanismos propios de representación, interpretación, transformación y razonamiento sobre programas.

Desde una perspectiva académica, el proyecto permite integrar conocimientos relacionados con:

- Gramáticas formales.
- Expresiones regulares.
- Análisis léxico.
- Análisis sintáctico.
- Traducción dirigida por la sintaxis.
- Gramáticas atribuidas.
- Árboles sintácticos abstractos.
- Tablas de símbolos.
- Análisis semántico.
- Representaciones intermedias.
- Teoría de grafos.
- Lógica proposicional.
- Resolución de restricciones.
- Ejecución simbólica.
- Transformación y generación de código.

Desde una perspectiva práctica, el proyecto puede contribuir a mejorar los procesos de revisión, mantenimiento y validación de código fuente.

La herramienta también presenta aplicaciones potenciales en la evaluación automática de ejercicios de programación, la detección de regresiones, la revisión de Pull Requests y la validación de código generado mediante inteligencia artificial.

El valor del proyecto no reside únicamente en reconocer la sintaxis de un lenguaje, sino en utilizar dicha sintaxis como punto de partida para construir representaciones que permitan razonar sobre el comportamiento del programa.

---

## 4. Descripción general de la solución

SemanticGuard será una herramienta de análisis y transformación de código fuente capaz de comparar el comportamiento de dos implementaciones de una función y determinar si existen entradas para las cuales dichas implementaciones producen resultados diferentes.

El sistema recibirá código fuente escrito en un subconjunto de Java y realizará un proceso compuesto por diferentes etapas:

1. Análisis léxico del código fuente.
2. Análisis sintáctico mediante una gramática formal.
3. Construcción de un árbol sintáctico abstracto propio.
4. Construcción de tablas de símbolos.
5. Validación semántica del programa.
6. Construcción de un grafo de flujo de control.
7. Exploración simbólica de los caminos de ejecución.
8. Generación de restricciones lógicas.
9. Comparación del comportamiento de las implementaciones.
10. Resolución de restricciones mediante un solucionador SMT.
11. Generación de contraejemplos.
12. Generación automática de pruebas unitarias.
13. Generación de reportes explicativos.

Adicionalmente, el sistema podrá realizar determinadas transformaciones automáticas sobre el código fuente y evaluar si estas conservan el comportamiento de la implementación original.

La herramienta estará diseñada como un motor independiente de la interfaz de usuario, permitiendo su utilización desde una aplicación de línea de comandos y, posteriormente, desde una extensión para un entorno de desarrollo integrado.

### 4.1. Propuesta de valor

SemanticGuard no se limitará a identificar problemas estructurales o sugerir modificaciones sobre el código.

Su principal característica será proporcionar información acerca de las consecuencias semánticas de dichas modificaciones.

| Tipo de herramienta | Pregunta que responde |
|---|---|
| Linter | ¿Qué problemas estructurales presenta el código? |
| Analizador estático convencional | ¿Qué errores o propiedades pueden identificarse sin ejecutar normalmente el programa? |
| Herramienta de refactorización | ¿Cómo puede modificarse la estructura del código? |
| Generador de pruebas | ¿Qué entradas pueden utilizarse para evaluar el programa? |
| SemanticGuard | ¿La modificación conserva el comportamiento y, si no lo conserva, qué entradas permiten demostrar la diferencia? |

La diferenciación del proyecto consiste en integrar estas capacidades dentro de un mismo flujo de análisis, transformación y validación semántica.

---

## 5. Objetivos

### 5.1. Objetivo general

Desarrollar un motor de análisis, transformación y validación semántica de código fuente que, mediante técnicas de análisis léxico, análisis sintáctico, traducción dirigida por la sintaxis y ejecución simbólica, permita evaluar la conservación del comportamiento de programas, detectar diferencias semánticas y generar automáticamente contraejemplos y pruebas de regresión.

### 5.2. Objetivos específicos

1. Definir una gramática formal para un subconjunto del lenguaje Java que permita representar funciones, expresiones, variables y estructuras de control.

2. Implementar los mecanismos necesarios para realizar el análisis léxico y sintáctico del lenguaje seleccionado.

3. Diseñar e implementar una representación intermedia basada en árboles sintácticos abstractos, utilizando técnicas de traducción dirigida por la sintaxis.

4. Implementar mecanismos de análisis semántico y gestión de símbolos que permitan validar los tipos, declaraciones, ámbitos y operaciones presentes en el código.

5. Diseñar un algoritmo para construir grafos de flujo de control a partir de la representación abstracta del programa.

6. Implementar un motor de ejecución simbólica capaz de explorar los caminos de ejecución y generar las restricciones lógicas asociadas.

7. Integrar un solucionador de restricciones SMT para determinar la satisfacibilidad de las condiciones generadas durante el análisis.

8. Diseñar un mecanismo de comparación semántica que permita identificar diferencias de comportamiento entre dos implementaciones.

9. Implementar reglas de transformación y refactorización de código fuente cuya aplicación pueda ser evaluada mediante el comparador semántico.

10. Generar automáticamente contraejemplos y pruebas unitarias que permitan reproducir las diferencias de comportamiento identificadas.

11. Diseñar mecanismos de reporte y visualización que faciliten la interpretación de los resultados obtenidos.

12. Evaluar la correctitud, utilidad y limitaciones del sistema mediante un conjunto reproducible de casos de estudio.

---

## 6. Fundamentos teóricos

### 6.1. Análisis léxico

El análisis léxico constituye la primera etapa del procesamiento del código fuente.

Su objetivo consiste en transformar una secuencia de caracteres en una secuencia de unidades léxicas denominadas tokens.

El analizador deberá reconocer elementos como:

- Identificadores.
- Palabras reservadas.
- Literales enteros.
- Literales booleanos.
- Operadores aritméticos.
- Operadores relacionales.
- Operadores lógicos.
- Delimitadores.
- Símbolos de asignación.
- Comentarios y espacios en blanco.

Por ejemplo, la expresión:

```java
int result = x + 10;
```

Podrá generar una secuencia de tokens equivalente a:

```text
INT_TYPE
IDENTIFIER(result)
ASSIGN
IDENTIFIER(x)
PLUS
INTEGER_LITERAL(10)
SEMICOLON
```

Cada token deberá conservar información acerca de su ubicación dentro del código fuente, incluyendo su línea y columna.

Esta información será utilizada posteriormente para generar diagnósticos y asociar los resultados del análisis con fragmentos específicos del programa.

### 6.2. Análisis sintáctico

El análisis sintáctico permitirá determinar si la secuencia de tokens obtenida cumple con las reglas establecidas por la gramática formal del lenguaje.

El resultado inicial será un árbol de análisis sintáctico, también denominado Parse Tree.

Este árbol representará la manera en que las diferentes producciones gramaticales fueron utilizadas para reconocer el código fuente.

La gramática deberá definir, entre otros elementos:

- Declaraciones de funciones o métodos.
- Declaraciones de variables.
- Parámetros.
- Bloques de instrucciones.
- Expresiones.
- Asignaciones.
- Condicionales.
- Instrucciones de retorno.
- Precedencia y asociatividad de operadores.

Para esta etapa se propone utilizar ANTLR v4.

ANTLR será responsable de generar los analizadores a partir de la gramática definida, pero no será responsable de implementar los mecanismos principales de razonamiento semántico del proyecto.

### 6.3. Traducción dirigida por la sintaxis

La traducción dirigida por la sintaxis consiste en asociar reglas semánticas y atributos a las producciones de una gramática con el propósito de generar información adicional durante el procesamiento del lenguaje.

Este concepto constituirá uno de los pilares principales del proyecto.

Las producciones gramaticales serán utilizadas para sintetizar representaciones internas que permitan analizar y transformar el código fuente.

Por ejemplo, dada una producción:

```text
E → E₁ + E₂
```

Se podrá establecer una regla semántica:

```text
E.ast = BinaryExpression("+", E₁.ast, E₂.ast)
```

De manera similar:

| Producción | Regla semántica |
|---|---|
| E → E₁ + E₂ | E.ast = Add(E₁.ast, E₂.ast) |
| E → E₁ * E₂ | E.ast = Multiply(E₁.ast, E₂.ast) |
| E → ID | E.ast = Variable(ID.lexeme) |
| E → NUM | E.ast = IntegerLiteral(NUM.value) |
| S → return E | S.ast = Return(E.ast) |

Los atributos sintetizados permitirán construir representaciones a partir de la información obtenida de los nodos hijos.

Los atributos heredados podrán utilizarse conceptualmente para transmitir información relacionada con ámbitos, contextos de tipos y entornos semánticos.

La implementación podrá realizarse mediante visitantes del árbol sintáctico generado por ANTLR.

Las principales transformaciones del proyecto serán:

| Representación de entrada | Representación de salida | Propósito |
|---|---|---|
| Código fuente | Tokens | Reconocimiento léxico |
| Tokens | Parse Tree | Reconocimiento sintáctico |
| Parse Tree | AST | Construcción de una representación abstracta |
| AST | Información semántica | Validación de símbolos y tipos |
| AST | CFG | Representación del flujo de control |
| AST y CFG | Expresiones simbólicas | Representación del comportamiento |
| AST original | AST transformado | Refactorización |
| AST transformado | Código fuente | Regeneración del programa |
| Contraejemplo | Código de prueba | Generación automática de pruebas |

La construcción del AST mediante reglas semánticas constituye una aplicación directa de la traducción dirigida por la sintaxis. Las demás transformaciones y algoritmos complementan este proceso y amplían sus posibilidades.

### 6.4. Árbol sintáctico abstracto (AST)

Un Abstract Syntax Tree es una representación jerárquica de la estructura esencial de un programa.

A diferencia del Parse Tree, el AST elimina aquellos elementos sintácticos que no resultan necesarios para representar el significado estructural del código.

Por ejemplo:

```java
x + y * 2
```

Podrá representarse mediante:

```text
Add
├── Variable(x)
└── Multiply
    ├── Variable(y)
    └── IntegerLiteral(2)
```

El AST permitirá representar de manera explícita la precedencia de las operaciones y facilitará los procesos de análisis y transformación.

SemanticGuard deberá implementar su propio conjunto de nodos AST, independiente de las clases generadas automáticamente por ANTLR.

Entre los principales nodos se encontrarán:

```text
ASTNode
├── Program
├── FunctionDeclaration
├── Parameter
├── Statement
│   ├── Block
│   ├── VariableDeclaration
│   ├── Assignment
│   ├── IfStatement
│   └── ReturnStatement
└── Expression
    ├── BinaryExpression
    ├── UnaryExpression
    ├── ConditionalExpression
    ├── VariableReference
    ├── IntegerLiteral
    └── BooleanLiteral
```

Cada nodo podrá contener información adicional acerca de su ubicación, tipo de dato y relaciones con otros componentes del programa.

### 6.5. Análisis semántico

Un programa sintácticamente válido no necesariamente es semánticamente válido.

Por ejemplo:

```java
int calculate(int x) {
    return x + true;
}
```

La estructura de esta función puede ser reconocida por la gramática, pero la operación realizada no es válida debido a la incompatibilidad entre los tipos involucrados.

El analizador semántico deberá realizar verificaciones relacionadas con:

- Declaración de variables.
- Resolución de identificadores.
- Compatibilidad de tipos.
- Tipos de parámetros.
- Tipos de retorno.
- Ámbitos de visibilidad.
- Variables utilizadas antes de su inicialización.
- Compatibilidad de operadores.
- Existencia de retornos en los caminos de ejecución correspondientes.

El análisis semántico deberá ejecutarse antes de iniciar la comparación del comportamiento de las funciones.

### 6.6. Tabla de símbolos

La tabla de símbolos será una estructura de datos utilizada para almacenar información acerca de los identificadores declarados dentro del programa.

Cada símbolo podrá incluir los siguientes atributos:

| Atributo | Descripción |
|---|---|
| Identificador | Nombre del símbolo |
| Tipo | Tipo de dato |
| Categoría | Parámetro, variable o función |
| Ámbito | Contexto en el que puede ser utilizado |
| Ubicación | Línea y columna de declaración |
| Inicialización | Información sobre su estado de inicialización |

La tabla de símbolos permitirá establecer las relaciones entre las declaraciones y las referencias realizadas dentro del programa.

### 6.7. Grafo de flujo de control (CFG)

Un Control Flow Graph es una representación mediante un grafo dirigido de los posibles caminos de ejecución de un programa.

Los nodos representan instrucciones o bloques de instrucciones, mientras que las aristas representan posibles transferencias de control.

Por ejemplo:

```java
int calculate(int x) {
    if (x > 0) {
        return 1;
    }

    return 0;
}
```

Podrá representarse mediante:

```mermaid
flowchart TD
    A[Inicio] --> B{x > 0}
    B -->|Verdadero| C[return 1]
    B -->|Falso| D[return 0]
    C --> E[Fin]
    D --> E
```

El CFG permitirá identificar:

- Puntos de entrada y salida.
- Bifurcaciones.
- Caminos de ejecución.
- Dependencias de control.
- Instrucciones potencialmente inalcanzables.
- Condiciones asociadas a las transiciones.

La construcción del CFG será responsabilidad de un componente desarrollado específicamente para el proyecto.

### 6.8. Ejecución simbólica

La ejecución simbólica es una técnica de análisis de programas en la cual las entradas se representan mediante símbolos en lugar de utilizar exclusivamente valores concretos.

En una ejecución convencional, una función puede evaluarse utilizando:

```text
x = 10
y = 20
```

En una ejecución simbólica, las entradas se representan como:

```text
x = X
y = Y
```

A medida que se ejecutan simbólicamente las instrucciones, el sistema construye expresiones que representan las relaciones entre los valores de entrada y los valores obtenidos durante la ejecución.

Por ejemplo:

```java
int calculate(int x, int y) {
    int result = x + y;

    if (result > 10) {
        return 1;
    }

    return 0;
}
```

Inicialmente:

```text
x = X
y = Y
```

Después de la asignación:

```text
result = X + Y
```

Al alcanzar el condicional, la ejecución se divide en dos caminos:

| Camino | Condición simbólica | Resultado |
|---|---|---|
| Camino 1 | X + Y > 10 | 1 |
| Camino 2 | X + Y <= 10 | 0 |

Las expresiones aritméticas deberán interpretarse de acuerdo con la semántica del tipo entero soportado.

El sistema podrá utilizar estas restricciones para determinar qué entradas permiten recorrer cada camino.

### 6.9. Condiciones de camino

Una condición de camino, o Path Condition, representa la conjunción de las restricciones necesarias para recorrer un determinado camino de ejecución.

Por ejemplo:

```java
int calculate(int x, int y) {
    if (x > 0) {
        if (y > x) {
            return 1;
        }
    }

    return 0;
}
```

Generará las siguientes condiciones:

| Camino | Condición | Retorno |
|---|---|---|
| P1 | x > 0 AND y > x | 1 |
| P2 | x > 0 AND y <= x | 0 |
| P3 | x <= 0 | 0 |

El motor deberá mantener un estado simbólico que contenga:

- Instrucción o nodo actual.
- Variables simbólicas.
- Expresiones asociadas a cada variable.
- Condición de camino.
- Historial de instrucciones recorridas.
- Resultado simbólico, cuando exista.

Las condiciones de camino serán utilizadas tanto para generar pruebas como para comparar implementaciones.

### 6.10. Resolución de restricciones SMT

SMT corresponde a Satisfiability Modulo Theories.

Un solucionador SMT permite determinar si existe una asignación de valores que satisfaga una expresión lógica considerando determinadas teorías matemáticas, como la aritmética o los vectores de bits.

Por ejemplo:

```text
x > 0 AND x < 10
```

Es una expresión satisfacible, debido a que existen valores de `x` que cumplen ambas condiciones.

Por el contrario:

```text
x > 10 AND x < 5
```

Es una expresión insatisfacible.

SemanticGuard utilizará un solucionador SMT, preferiblemente Z3, para determinar la viabilidad de los caminos de ejecución y encontrar entradas que produzcan diferencias de comportamiento.

El solucionador podrá proporcionar tres resultados:

| Resultado | Significado |
|---|---|
| SAT | Existe una asignación de valores que satisface la expresión |
| UNSAT | No existe una asignación que satisfaga la expresión |
| UNKNOWN | El solucionador no pudo determinar el resultado |

El proyecto no pretende implementar un solucionador SMT desde cero.

El aporte propio consistirá en diseñar e implementar el mecanismo que permite traducir las construcciones de un lenguaje de programación a expresiones simbólicas y restricciones compatibles con el solucionador.

### 6.11. Equivalencia semántica

Dos implementaciones serán consideradas semánticamente equivalentes dentro del modelo soportado cuando produzcan el mismo comportamiento observable para todas las entradas válidas consideradas.

Para dos funciones `f` y `g`, se busca determinar si:

$$
\forall x \in D,\quad f(x)=g(x)
$$

Donde:

- `f` representa la implementación original.
- `g` representa la implementación modificada.
- `D` representa el dominio de entradas considerado.

En lugar de verificar directamente todas las entradas, el motor buscará una entrada que satisfaga:

$$
\exists x \in D:\quad f(x)\neq g(x)
$$

Si existe dicha entrada, las funciones presentan una diferencia de comportamiento.

En caso de que la expresión sea insatisfacible y el análisis haya considerado todos los comportamientos relevantes del modelo, podrá establecerse la equivalencia de ambas implementaciones dentro de dicho modelo.

El sistema no deberá afirmar una equivalencia cuando el análisis haya sido incompleto.

### 6.12. Contraejemplos

Un contraejemplo es una entrada concreta que permite demostrar que dos implementaciones no presentan el mismo comportamiento.

Por ejemplo:

```text
Entrada: x = 100
Resultado original: 20
Resultado modificado: 0
```

Los contraejemplos deberán ser obtenidos a partir de las restricciones generadas durante el análisis.

Posteriormente, deberán comprobarse mediante una evaluación concreta para verificar que la diferencia identificada sea reproducible.

### 6.13. Refactorización

La refactorización consiste en modificar la estructura interna de un programa con el objetivo de mejorar determinadas características del código sin alterar su comportamiento observable.

SemanticGuard implementará un conjunto limitado de reglas de transformación estructural.

Estas reglas operarán sobre el AST y no exclusivamente mediante reemplazos textuales.

Cada transformación deberá generar una nueva representación del programa, que posteriormente será evaluada mediante el comparador semántico.

### 6.14. Generación automática de pruebas

Los resultados obtenidos mediante la ejecución simbólica permitirán generar automáticamente entradas concretas que recorran diferentes caminos del programa.

Cuando se identifiquen diferencias semánticas, estas entradas podrán utilizarse para generar pruebas unitarias de regresión.

Las pruebas generadas deberán contener:

- Entradas concretas.
- Invocación de la función.
- Resultado esperado.
- Aserciones.
- Información relacionada con el camino o diferencia analizada.

El resultado esperado se obtendrá de la implementación original cuando esta sea utilizada como referencia.

Esto no implica que la implementación original sea necesariamente correcta respecto a los requisitos del negocio.

---

## 7. Funcionamiento general del sistema

### 7.1. Flujo principal

```mermaid
flowchart TD
    A[Codigo fuente original] --> C[Frontend del lenguaje]
    B[Codigo fuente modificado] --> C

    subgraph Frontend
        C --> D[Analisis lexico]
        D --> E[Analisis sintactico]
        E --> F[Parse Tree]
        F --> G[Construccion del AST]
        G --> H[Analisis semantico]
    end

    H --> I[Construccion del CFG]
    I --> J[Motor de ejecucion simbolica]
    J --> K[Condiciones de camino]
    K --> L[Comparador semantico]
    L --> M[Solucionador SMT]
    M --> N{Resultado}

    N -->|SAT| O[Contraejemplo]
    N -->|UNSAT y analisis completo| P[Equivalencia dentro del modelo]
    N -->|UNKNOWN o analisis incompleto| Q[Resultado inconcluso]

    O --> R[Validacion concreta]
    R --> S[Generacion de prueba]
    S --> T[Reporte]
    P --> T
    Q --> T
```

### 7.2. Modos de funcionamiento

El sistema contará inicialmente con tres modos principales.

#### Modo 1. Análisis de código

El usuario proporciona una función y el sistema genera información relacionada con su estructura y comportamiento.

Los resultados podrán incluir:

- Tokens.
- Árbol sintáctico.
- AST.
- Tabla de símbolos.
- CFG.
- Caminos de ejecución.
- Condiciones de camino.
- Caminos inalcanzables.
- Casos de prueba asociados a caminos alcanzables.

#### Modo 2. Comparación semántica

El usuario proporciona dos implementaciones de una misma función.

El sistema analiza ambas implementaciones y determina si existen diferencias de comportamiento.

En caso de detectar una diferencia, genera un contraejemplo y una prueba de regresión.

#### Modo 3. Refactorización validada

El usuario proporciona una función sobre la cual se identifican posibles transformaciones estructurales.

El sistema genera una propuesta de refactorización, compara ambas implementaciones y proporciona un resultado que permita evaluar la conservación del comportamiento.

La transformación no deberá aplicarse automáticamente cuando el análisis resulte inconcluso o identifique una diferencia semántica.

---

## 8. Ejemplo de funcionamiento

### 8.1. Implementación original

Se considera una función encargada de calcular el porcentaje de descuento aplicable a un cliente.

```java
int calculateDiscount(int amount, boolean premium) {
    if (amount >= 100) {
        if (premium) {
            return 20;
        } else {
            return 10;
        }
    }

    return 0;
}
```

### 8.2. Representación mediante AST

```text
FunctionDeclaration: calculateDiscount
├── ReturnType: int
├── Parameters
│   ├── amount: int
│   └── premium: boolean
└── Block
    ├── IfStatement
    │   ├── Condition
    │   │   └── GreaterThanOrEqual
    │   │       ├── Variable: amount
    │   │       └── IntegerLiteral: 100
    │   └── ThenBlock
    │       └── IfStatement
    │           ├── Condition: premium
    │           ├── ThenBlock
    │           │   └── Return: 20
    │           └── ElseBlock
    │               └── Return: 10
    └── Return: 0
```

### 8.3. Representación mediante CFG

```mermaid
flowchart TD
    A[Inicio] --> B{amount >= 100}
    B -->|Verdadero| C{premium}
    B -->|Falso| F[return 0]
    C -->|Verdadero| D[return 20]
    C -->|Falso| E[return 10]
    D --> G[Fin]
    E --> G
    F --> G
```

### 8.4. Condiciones obtenidas mediante ejecución simbólica

| Camino | Condición | Resultado |
|---|---|---|
| P1 | amount >= 100 AND premium = true | 20 |
| P2 | amount >= 100 AND premium = false | 10 |
| P3 | amount < 100 | 0 |

### 8.5. Propuesta de refactorización

El sistema identifica que es posible reducir el anidamiento de los condicionales mediante una cláusula de guarda.

```java
int calculateDiscount(int amount, boolean premium) {
    if (amount < 100) {
        return 0;
    }

    return premium ? 20 : 10;
}
```

El motor deberá analizar ambas implementaciones y determinar si existe alguna entrada que produzca resultados diferentes.

Para este ejemplo, ambas implementaciones son equivalentes dentro de la semántica considerada.

### 8.6. Modificación incorrecta

Se considera ahora una modificación que contiene un cambio en el operador relacional.

```java
int calculateDiscount(int amount, boolean premium) {
    if (amount <= 100) {
        return 0;
    }

    return premium ? 20 : 10;
}
```

Aunque la diferencia textual es pequeña, el comportamiento ha cambiado.

### 8.7. Comparación simbólica

La implementación original retorna `20` bajo la condición:

```text
amount >= 100 AND premium = true
```

La implementación modificada retorna `0` bajo la condición:

```text
amount <= 100
```

Al combinar ambas condiciones y exigir que los resultados sean diferentes, se obtiene:

```text
amount >= 100
AND premium = true
AND amount <= 100
AND 20 != 0
```

El solucionador SMT podrá encontrar una asignación satisfactoria:

```text
amount = 100
premium = true
```

Esta entrada representa un contraejemplo.

### 8.8. Reporte generado

El siguiente reporte representa una salida esperada del sistema:

```text
SemanticGuard Analysis Report

Function: calculateDiscount
Analysis: Semantic Comparison
Status: NOT_EQUIVALENT

Behavioral difference detected.

Counterexample:
    amount = 100
    premium = true

Original result:
    20

Modified result:
    0

Related condition:
    Original: amount >= 100
    Modified: amount <= 100

Concrete validation:
    Difference reproduced.

Regression test:
    Generated successfully.
```

El sistema podrá asociar las diferencias encontradas con las instrucciones y condiciones recorridas en ambas implementaciones.

La identificación de una condición relacionada con el cambio no implica necesariamente demostrar que dicha condición constituye la única causa posible de la diferencia.

### 8.9. Prueba de regresión generada

```java
@Test
void shouldApplyPremiumDiscountAtThreshold() {
    int amount = 100;
    boolean premium = true;

    int result = calculateDiscount(amount, premium);

    assertEquals(20, result);
}
```

Este fragmento representa el método de prueba que deberá integrarse dentro de una clase de pruebas JUnit válida.

La prueba deberá ejecutarse correctamente sobre la implementación original y fallar sobre la implementación modificada.

---

## 9. Alcance del proyecto

### 9.1. Producto mínimo viable (MVP)

El producto mínimo viable consistirá en un motor de análisis semántico capaz de procesar funciones pertenecientes a un subconjunto de Java, representar sus caminos de ejecución, comparar su comportamiento y generar contraejemplos y pruebas.

Las funcionalidades obligatorias serán:

- Definición de una gramática formal propia.
- Análisis léxico.
- Análisis sintáctico.
- Construcción de un AST.
- Construcción y gestión de tablas de símbolos.
- Validación semántica básica.
- Construcción de grafos de flujo de control.
- Ejecución simbólica de funciones sin ciclos.
- Generación de condiciones de camino.
- Integración con un solucionador SMT.
- Comparación semántica de funciones.
- Generación y validación concreta de contraejemplos.
- Generación de pruebas unitarias.
- Implementación de al menos dos reglas de refactorización.
- Regeneración de código fuente a partir del AST.
- Generación de reportes.
- Interfaz de línea de comandos.

### 9.2. Lenguaje objeto de análisis

Se utilizará un subconjunto de Java denominado provisionalmente MiniJava-SG.

Este subconjunto conservará la sintaxis y semántica de las construcciones de Java seleccionadas, pero excluirá aquellas características que introduzcan una complejidad excesiva para el alcance inicial.

MiniJava-SG no pretende convertirse en un lenguaje de programación de propósito general.

Su finalidad será establecer un dominio formal y controlado sobre el cual puedan implementarse y evaluarse los algoritmos del proyecto.

### 9.3. Construcciones soportadas

| Categoría | Elementos soportados |
|---|---|
| Tipos de datos | `int`, `boolean` |
| Literales | Enteros y booleanos |
| Funciones | Métodos aislados con parámetros y retorno |
| Variables | Declaración, inicialización y asignación |
| Operadores aritméticos | `+`, `-`, `*` |
| Operadores relacionales | `<`, `>`, `<=`, `>=`, `==`, `!=` |
| Operadores lógicos | `&&`, `\|\|`, `!` |
| Operadores unarios | Negación lógica y aritmética |
| Condicionales | `if`, `else`, `else if` |
| Expresiones condicionales | Operador ternario |
| Retornos | `return` |
| Ámbitos | Funciones y bloques |
| Comentarios | De línea y de bloque |
| Agrupación | Paréntesis y bloques |

Las funciones podrán recibirse inicialmente como fragmentos de métodos Java aislados.

Cuando sea necesario compilar o ejecutar las implementaciones y sus pruebas, el sistema podrá incorporarlas dentro de una clase Java auxiliar.

### 9.4. Modelo semántico

Para reducir la complejidad y garantizar consistencia durante el análisis, se establecen las siguientes condiciones:

- Las funciones serán deterministas.
- Las funciones no podrán modificar estados externos.
- No se permitirán operaciones de entrada y salida.
- Los parámetros serán de tipos primitivos soportados.
- Las funciones deberán retornar un valor.
- Las variables serán locales a la función o a sus bloques.
- No se permitirá recursividad.
- No se permitirán llamadas a funciones externas en el MVP.
- No se permitirán ciclos en el MVP.
- Las operaciones deberán respetar la precedencia y asociatividad de Java.
- Los enteros deberán representarse mediante valores de 32 bits con signo.
- El desbordamiento de enteros deberá respetar la semántica de Java.
- Los operadores lógicos deberán conservar su comportamiento de cortocircuito.
- Las implementaciones comparadas deberán tener firmas compatibles.

La representación de enteros mediante vectores de bits de 32 bits permitirá evitar discrepancias entre la aritmética de enteros matemáticos y la aritmética utilizada por Java.

En el alcance inicial, el comportamiento observable estará determinado por el valor de retorno de la función.

El dominio predeterminado de análisis comprenderá todos los valores válidos de los tipos de entrada soportados.

### 9.5. Funcionalidades excluidas del MVP

Inicialmente no se contemplará:

- Soporte completo del lenguaje Java.
- Clases y objetos.
- Herencia.
- Polimorfismo.
- Interfaces.
- Arreglos y colecciones.
- Cadenas de caracteres.
- Números de punto flotante.
- Recursividad.
- Concurrencia.
- Manejo general de excepciones.
- Entrada y salida.
- Acceso a bases de datos.
- Dependencias externas.
- Análisis entre múltiples funciones.
- Operadores de división y módulo.
- Bucles sin límites de exploración.
- Verificación de programas arbitrarios.
- Desarrollo de un solucionador SMT propio.

La incorporación de estas características requerirá ampliar el modelo semántico y los mecanismos de ejecución simbólica.

---

## 10. Requerimientos funcionales

### RF-01. Procesamiento de código fuente

El sistema deberá permitir recibir código fuente escrito en el subconjunto de Java soportado.

### RF-02. Análisis léxico

El sistema deberá identificar los tokens correspondientes al código fuente y reportar errores léxicos.

### RF-03. Análisis sintáctico

El sistema deberá validar la estructura del código de acuerdo con la gramática definida y reportar errores sintácticos.

### RF-04. Construcción del AST

El sistema deberá transformar el Parse Tree en una representación abstracta propia.

### RF-05. Gestión de símbolos

El sistema deberá registrar y resolver los identificadores presentes en el programa.

### RF-06. Validación semántica

El sistema deberá verificar la compatibilidad de tipos, declaraciones, ámbitos, inicializaciones y retornos.

### RF-07. Construcción del CFG

El sistema deberá generar un grafo dirigido que represente los posibles caminos de ejecución.

### RF-08. Ejecución simbólica

El sistema deberá explorar los caminos de ejecución utilizando entradas simbólicas.

### RF-09. Generación de restricciones

El sistema deberá construir las condiciones lógicas asociadas a cada camino explorado.

### RF-10. Resolución de restricciones

El sistema deberá determinar la satisfacibilidad de las condiciones mediante un solucionador SMT.

### RF-11. Identificación de caminos inalcanzables

El sistema deberá identificar los caminos cuyas condiciones sean insatisfacibles.

### RF-12. Comparación semántica

El sistema deberá comparar dos implementaciones con firmas compatibles y determinar si presentan diferencias de comportamiento.

### RF-13. Generación de contraejemplos

Cuando se identifique una diferencia, el sistema deberá generar al menos una entrada concreta que permita reproducirla.

### RF-14. Validación concreta

El sistema deberá comprobar que el contraejemplo obtenido produce efectivamente resultados diferentes en ambas implementaciones.

### RF-15. Detección de oportunidades de refactorización

El sistema deberá identificar estructuras de código sobre las cuales puedan aplicarse las reglas de transformación soportadas.

### RF-16. Transformación del AST

El sistema deberá generar una nueva representación abstracta al aplicar una regla de refactorización.

### RF-17. Validación de refactorizaciones

El sistema deberá comparar el comportamiento de la implementación original con el de la implementación transformada.

### RF-18. Generación de código fuente

El sistema deberá traducir un AST válido a código fuente correspondiente al lenguaje soportado.

### RF-19. Generación de pruebas

El sistema deberá generar pruebas unitarias a partir de caminos alcanzables y contraejemplos identificados.

### RF-20. Generación de reportes

El sistema deberá presentar los resultados del análisis, incluyendo restricciones, caminos, estados y contraejemplos.

### RF-21. Gestión de resultados inconclusos

El sistema deberá identificar y comunicar aquellos casos en los que no sea posible establecer una conclusión definitiva.

### RF-22. Interfaz de línea de comandos

El sistema deberá permitir acceder a las funcionalidades principales mediante comandos ejecutables desde una terminal.

### RF-23. Gestión de entradas no soportadas

El sistema deberá identificar y rechazar explícitamente las construcciones que se encuentren fuera del alcance del lenguaje definido.

---

## 11. Requerimientos no funcionales

| Identificador | Requerimiento | Descripción |
|---|---|---|
| RNF-01 | Modularidad | Los componentes deberán tener responsabilidades claramente diferenciadas. |
| RNF-02 | Extensibilidad | El sistema deberá facilitar la incorporación de nuevas construcciones y reglas. |
| RNF-03 | Mantenibilidad | El código deberá seguir convenciones y contar con documentación técnica. |
| RNF-04 | Independencia | El motor principal deberá funcionar independientemente de cualquier IDE. |
| RNF-05 | Trazabilidad | Los resultados deberán relacionarse con los fragmentos de código correspondientes. |
| RNF-06 | Reproducibilidad | Los contraejemplos y pruebas deberán poder reproducirse. |
| RNF-07 | Correctitud | Las conclusiones deberán respetar el modelo semántico establecido. |
| RNF-08 | Transparencia | El sistema deberá explicar sus resultados y limitaciones. |
| RNF-09 | Robustez | El sistema deberá manejar entradas inválidas sin finalizar inesperadamente. |
| RNF-10 | Portabilidad | El motor deberá poder ejecutarse en Windows y Linux. |
| RNF-11 | Rendimiento | El sistema deberá permitir configurar límites de exploración y tiempos máximos de resolución. |
| RNF-12 | Testabilidad | Los componentes principales deberán contar con pruebas automatizadas. |
| RNF-13 | Conservación | Las transformaciones no deberán sobrescribir el código original sin autorización. |
| RNF-14 | Seguridad | La evaluación concreta de código deberá ejecutarse con límites de recursos y sin permitir operaciones externas no soportadas. |
| RNF-15 | Consistencia | Las distintas representaciones internas deberán conservar la semántica definida para el lenguaje. |

---

## 12. Arquitectura propuesta

Se propone una arquitectura modular inspirada en las diferentes etapas de procesamiento de un compilador.

El sistema estará dividido en un frontend de lenguaje, un núcleo de análisis, un conjunto de componentes de transformación y generación, y una capa de presentación.

```mermaid
flowchart TD
    A[Codigo fuente]

    subgraph Frontend
        B[Lexer]
        C[Parser]
        D[AST Builder]
        E[Semantic Analyzer]
        F[Symbol Table]
        B --> C
        C --> D
        D --> E
        F <--> E
    end

    subgraph AnalysisCore
        G[CFG Builder]
        H[Symbolic Executor]
        I[Constraint Solver Adapter]
        J[Semantic Comparator]
        G --> H
        H --> I
        H --> J
        J <--> I
    end

    subgraph Transformation
        K[Refactoring Engine]
        L[Code Generator]
        K --> L
    end

    subgraph Results
        M[Counterexample Validator]
        N[Test Generator]
        O[Report Generator]
    end

    subgraph Presentation
        P[CLI]
        Q[IDE Extension - Optional]
    end

    A --> B
    E --> G
    E --> K
    K --> E
    J --> M
    J --> O
    M --> N
    M --> O
    H --> N
    N --> O
    L --> O
    O --> P
    O --> Q
```

### 12.1. Frontend del lenguaje

El frontend será responsable de recibir y procesar el código fuente hasta obtener una representación interna válida.

Estará compuesto por:

- Gramática formal.
- Lexer.
- Parser.
- Gestor de errores.
- Constructor de AST.
- Analizador semántico.
- Tabla de símbolos.

El frontend deberá proporcionar una representación independiente de ANTLR al núcleo del sistema.

### 12.2. Núcleo de análisis

El núcleo de análisis será responsable de interpretar las representaciones internas y obtener información sobre el comportamiento del programa.

Estará compuesto por:

- Constructor de CFG.
- Gestor de estados simbólicos.
- Motor de ejecución simbólica.
- Explorador de caminos.
- Generador de restricciones.
- Adaptador del solucionador SMT.
- Comparador semántico.

Este núcleo constituirá el principal componente algorítmico del proyecto.

### 12.3. Núcleo de transformación

Será responsable de identificar estructuras transformables y generar nuevas representaciones del programa.

Incluirá:

- Detector de oportunidades de refactorización.
- Reglas de transformación.
- Mecanismo de modificación del AST.
- Generador de código fuente.
- Integración con el comparador semántico.

### 12.4. Núcleo de generación de resultados

Será responsable de transformar los resultados del análisis en elementos utilizables por el desarrollador.

Incluirá:

- Generador de contraejemplos.
- Validador concreto.
- Generador de pruebas unitarias.
- Generador de reportes.
- Exportador de representaciones gráficas.

### 12.5. Capa de presentación

La capa de presentación permitirá al usuario interactuar con el motor.

Inicialmente se implementará una interfaz de línea de comandos.

Posteriormente, podrá desarrollarse una extensión para Visual Studio Code que reutilice las funcionalidades del motor sin modificar su lógica interna.

---

## 13. Componentes principales

| Componente | Responsabilidad | Implementación |
|---|---|---|
| Grammar | Definir el lenguaje soportado | Propia |
| Lexer | Reconocer tokens | Generada mediante ANTLR |
| Parser | Reconocer estructuras sintácticas | Generada mediante ANTLR |
| AST Builder | Construir la representación abstracta | Propia |
| Symbol Table | Gestionar identificadores y ámbitos | Propia |
| Semantic Analyzer | Validar propiedades semánticas | Propia |
| CFG Builder | Construir el flujo de control | Propia |
| Symbolic Executor | Explorar caminos simbólicamente | Propia |
| Constraint Generator | Traducir expresiones a restricciones | Propia |
| SMT Solver | Resolver restricciones | Z3 |
| Solver Adapter | Gestionar consultas y resultados | Propia |
| Semantic Comparator | Comparar comportamientos | Propia |
| Concrete Validator | Comprobar los contraejemplos | Propia, apoyada en herramientas Java |
| Refactoring Engine | Transformar el AST | Propia |
| Code Generator | Regenerar código fuente | Propia |
| Test Generator | Generar pruebas unitarias | Propia |
| Report Generator | Presentar resultados | Propia |
| CLI | Proporcionar interacción mediante terminal | Propia |
| IDE Extension | Integrar el sistema con VS Code | Propia, opcional |

Esta distribución permite establecer claramente que ANTLR y Z3 serán herramientas de apoyo.

Los procesos relacionados con la representación, exploración, traducción, transformación, comparación y generación serán desarrollados específicamente para el proyecto.

---

## 14. Diseño preliminar de los algoritmos

### 14.1. Construcción del AST

El AST será construido mediante un visitante del Parse Tree.

Cada producción relevante deberá generar un nodo perteneciente al modelo abstracto.

Pseudocódigo:

```text
function buildAST(parseTree):
    if parseTree represents an integer:
        return IntegerLiteral(parseTree.value)

    if parseTree represents an identifier:
        return VariableReference(parseTree.name)

    if parseTree represents a binary expression:
        left = buildAST(parseTree.left)
        right = buildAST(parseTree.right)

        return BinaryExpression(
            parseTree.operator,
            left,
            right
        )

    if parseTree represents a return statement:
        expression = buildAST(parseTree.expression)
        return ReturnStatement(expression)

    continue processing other productions
```

La construcción del AST deberá conservar la estructura jerárquica y la información necesaria para las etapas posteriores.

### 14.2. Construcción del CFG

El constructor recorrerá el AST e identificará las instrucciones que generan cambios en el flujo de control.

Pseudocódigo conceptual:

```text
function buildCFG(functionAST):
    create entryNode
    create exitNode

    process function statements

    for each statement:
        if statement is a sequential instruction:
            create or extend basic block

        if statement is a conditional:
            create decision node
            create true branch
            create false branch
            connect reachable continuations

        if statement is a return:
            connect current block to exitNode
            terminate current path

    return generated graph
```

El algoritmo deberá considerar que una instrucción `return` finaliza el camino correspondiente.

La evaluación de operadores de cortocircuito y expresiones ternarias deberá representarse de manera explícita o mediante un mecanismo semántico equivalente.

### 14.3. Exploración simbólica

El motor comenzará asignando valores simbólicos a los parámetros de entrada.

Cada estado simbólico contendrá un entorno de variables y una condición de camino.

Cuando se alcance una bifurcación, el estado actual se dividirá en estados independientes.

```text
function symbolicExecute(cfg):
    initialState = createSymbolicState(cfg.entry)
    pendingStates = [initialState]
    results = []
    complete = true

    while pendingStates is not empty:
        if explorationLimitReached():
            complete = false
            break

        state = pendingStates.pop()

        if state represents an assignment:
            update symbolic environment
            continue execution

        if state represents a conditional:
            condition = evaluateSymbolically(state.condition)

            trueState = copy(state)
            trueState.pathCondition =
                state.pathCondition AND condition

            falseState = copy(state)
            falseState.pathCondition =
                state.pathCondition AND NOT condition

            for branch in [trueState, falseState]:
                status = solver.check(branch.pathCondition)

                if status is SAT:
                    enqueue branch

                else if status is UNKNOWN:
                    mark branch as unresolved
                    complete = false

                else:
                    mark branch as unreachable

        if state represents a return:
            result = evaluateSymbolically(state.expression)

            results.append(
                state.pathCondition,
                result,
                state.executionTrace
            )

    return results, complete
```

El sistema deberá establecer límites de exploración para evitar un consumo excesivo de recursos.

Cuando se alcance alguno de estos límites, el análisis deberá marcarse como incompleto.

### 14.4. Comparación semántica

Cada implementación será representada mediante un conjunto de caminos y resultados simbólicos.

Formalmente:

```text
Original:
    (PC₁, R₁)
    (PC₂, R₂)
    ...
    (PCₙ, Rₙ)

Modified:
    (PC'₁, R'₁)
    (PC'₂, R'₂)
    ...
    (PC'ₘ, R'ₘ)
```

Para cada combinación de caminos se construirá una consulta:

$$
D(x) \land PC_i(x) \land PC'_j(x)
\land (R_i(x)\neq R'_j(x))
$$

Donde:

- `D(x)` representa el dominio de entradas.
- `PCᵢ` representa una condición de camino de la implementación original.
- `PC'ⱼ` representa una condición de camino de la implementación modificada.
- `Rᵢ` y `R'ⱼ` representan los resultados simbólicos correspondientes.

Ambas implementaciones deberán utilizar los mismos símbolos para representar parámetros equivalentes.

Pseudocódigo:

```text
function compare(originalPaths, modifiedPaths):
    unresolved = false

    for originalPath in originalPaths:
        for modifiedPath in modifiedPaths:

            constraint =
                inputDomain
                AND originalPath.condition
                AND modifiedPath.condition
                AND originalPath.result != modifiedPath.result

            status = solver.check(constraint)

            if status is SAT:
                candidate = solver.getModel()

                if validateConcretely(candidate):
                    return NOT_EQUIVALENT, candidate

                unresolved = true

            else if status is UNKNOWN:
                unresolved = true

    if unresolved:
        return INCONCLUSIVE

    if explorationWasIncomplete():
        return INCONCLUSIVE

    return EQUIVALENT
```

Esta estrategia permitirá encontrar diferencias sin tener que ejecutar exhaustivamente todas las posibles combinaciones de entradas.

### 14.5. Complejidad del análisis

La ejecución simbólica puede presentar un problema conocido como explosión de caminos.

En el peor caso, una función con `n` bifurcaciones binarias independientes puede generar un número de caminos del orden de:

$$
O(2^n)
$$

Si la implementación original contiene `P` caminos y la implementación modificada contiene `Q` caminos, una comparación directa puede requerir hasta:

$$
O(P \times Q)
$$

consultas al solucionador, sin considerar la complejidad interna de cada consulta SMT.

Por este motivo, se contemplarán estrategias como:

- Descartar caminos insatisfacibles.
- Reutilizar resultados de consultas.
- Simplificar expresiones simbólicas.
- Limitar el número de estados explorados.
- Configurar tiempos máximos de resolución.
- Evitar comparaciones redundantes.

La optimización de estos procesos podrá convertirse en una línea adicional de experimentación dentro del proyecto.

---

## 15. Reglas iniciales de refactorización

### 15.1. Simplificación de retornos booleanos

Código original:

```java
boolean check(int x) {
    if (x > 10) {
        return true;
    } else {
        return false;
    }
}
```

Código transformado:

```java
boolean check(int x) {
    return x > 10;
}
```

La transformación identificará condicionales cuyas ramas retornan valores booleanos complementarios.

### 15.2. Reducción de condicionales anidados

Código original:

```java
int calculate(int x, boolean enabled) {
    if (x > 0) {
        if (enabled) {
            return 1;
        }
    }

    return 0;
}
```

Código transformado:

```java
int calculate(int x, boolean enabled) {
    if (x > 0 && enabled) {
        return 1;
    }

    return 0;
}
```

La transformación deberá conservar las condiciones de ejecución y el comportamiento de cortocircuito.

### 15.3. Introducción de cláusulas de guarda

Código original:

```java
int calculate(int x) {
    if (x >= 0) {
        return x * 2;
    } else {
        return 0;
    }
}
```

Código transformado:

```java
int calculate(int x) {
    if (x < 0) {
        return 0;
    }

    return x * 2;
}
```

Esta transformación permitirá reducir determinados niveles de anidamiento.

### 15.4. Eliminación de ramas inalcanzables

Código original:

```java
int calculate(int x) {
    if (x > 10) {
        if (x < 5) {
            return 100;
        }
    }

    return 0;
}
```

El sistema identificará que la condición:

```text
x > 10 AND x < 5
```

Es insatisfacible.

Una posible transformación será:

```java
int calculate(int x) {
    return 0;
}
```

La transformación deberá comprobarse mediante el comparador semántico.

### 15.5. Proceso de aplicación de una regla

```mermaid
flowchart TD
    A[AST original] --> B[Busqueda de patrones]
    B --> C{Patron encontrado}
    C -->|No| D[Sin propuesta]
    C -->|Si| E[Validar precondiciones]
    E --> F[Construir AST transformado]
    F --> G[Validacion semantica]
    G --> H[Comparar comportamiento]
    H --> I{Resultado}
    I -->|Equivalente| J[Proponer transformacion]
    I -->|Diferente| K[Rechazar y generar contraejemplo]
    I -->|Inconcluso| L[No aplicar automaticamente]
```

Cada regla deberá definir:

- Identificador.
- Nombre.
- Patrón estructural.
- Precondiciones.
- Transformación.
- Justificación.
- Ubicación del código afectado.
- Resultado de la validación semántica.

Las reglas deberán trabajar sobre representaciones estructurales y no sobre sustituciones basadas exclusivamente en cadenas de texto.

---

## 16. Resultados del análisis

El comparador semántico deberá generar uno de los siguientes estados:

| Estado | Significado |
|---|---|
| `EQUIVALENT` | No se encontraron diferencias y se completó el análisis de todos los comportamientos relevantes del modelo. |
| `NOT_EQUIVALENT` | Se obtuvo un contraejemplo concreto y reproducible. |
| `INCONCLUSIVE` | No fue posible establecer una conclusión definitiva. |
| `INVALID_INPUT` | El código presenta errores léxicos, sintácticos o semánticos, o firmas incompatibles. |
| `UNSUPPORTED` | El código contiene construcciones fuera del alcance definido. |
| `ANALYSIS_ERROR` | Se presentó un error interno durante el análisis. |

La ausencia de un contraejemplo no será suficiente para declarar equivalencia.

Para proporcionar un resultado `EQUIVALENT`, el sistema deberá verificar que:

- Ambas implementaciones pertenecen al lenguaje soportado.
- Ambas implementaciones son semánticamente válidas.
- Los parámetros y tipos de retorno son compatibles.
- Las operaciones respetan la semántica definida.
- Todos los caminos relevantes fueron considerados.
- Las consultas necesarias resultaron insatisfacibles.
- No existen resultados desconocidos o estados pendientes.
- No se alcanzaron límites que impidan completar el análisis.

---

## 17. Interfaz de usuario

### 17.1. Interfaz de línea de comandos

La primera versión permitirá ejecutar el sistema desde una terminal.

Se propone la siguiente interfaz conceptual:

#### Analizar una función

```bash
semanticguard analyze example.java
```

#### Mostrar el AST

```bash
semanticguard ast example.java
```

#### Mostrar el CFG

```bash
semanticguard cfg example.java
```

#### Explorar los caminos de ejecución

```bash
semanticguard paths example.java
```

#### Comparar dos implementaciones

```bash
semanticguard compare original.java modified.java
```

#### Identificar oportunidades de refactorización

```bash
semanticguard refactor example.java
```

#### Generar pruebas

```bash
semanticguard generate-tests example.java
```

#### Generar pruebas de regresión

```bash
semanticguard compare original.java modified.java --generate-tests
```

#### Exportar un reporte

```bash
semanticguard compare original.java modified.java --format json
```

Los comandos anteriores representan una propuesta de interfaz y podrán modificarse durante la etapa de diseño.

### 17.2. Extensión para Visual Studio Code

Como ampliación del proyecto, se propone desarrollar una extensión para Visual Studio Code.

La extensión deberá actuar como una interfaz gráfica sobre el motor de análisis.

Sus posibles funcionalidades serán:

- Seleccionar funciones para su análisis.
- Comparar versiones de una función.
- Visualizar diagnósticos directamente sobre el editor.
- Mostrar contraejemplos.
- Mostrar condiciones de camino.
- Visualizar grafos de flujo de control.
- Proponer refactorizaciones.
- Mostrar el código original y transformado.
- Generar archivos de pruebas.
- Consultar resultados anteriores.
- Comparar el código actual con versiones almacenadas en Git.

La extensión no será responsable de realizar directamente el análisis semántico.

La lógica deberá permanecer dentro del motor independiente.

---

## 18. Tecnologías propuestas

| Tecnología | Propósito |
|---|---|
| Python | Implementación del motor principal |
| ANTLR v4 | Generación del lexer y parser |
| ANTLR Python Runtime | Integración de los analizadores con Python |
| Z3 | Resolución de restricciones SMT |
| Z3Py | Integración del solucionador con el motor |
| Java JDK | Compilación y validación concreta de funciones |
| JUnit 5 | Generación y ejecución de pruebas Java |
| pytest | Pruebas del motor desarrollado en Python |
| Graphviz | Visualización de AST y CFG |
| Git | Control de versiones |
| GitHub | Gestión del repositorio |
| TypeScript | Desarrollo de la extensión opcional |
| VS Code Extension API | Integración con el IDE |
| FastAPI | Exposición opcional del motor mediante una API |

### 18.1. Justificación de Python

Python permitirá desarrollar los algoritmos principales utilizando estructuras de datos, mecanismos de abstracción y bibliotecas que faciliten la implementación.

Asimismo, ofrece integración con ANTLR y Z3.

El motor deberá mantener una separación clara entre el lenguaje de implementación y el lenguaje objeto de análisis.

### 18.2. Justificación de ANTLR

ANTLR permitirá generar los analizadores léxico y sintáctico a partir de una gramática formal.

Su utilización permitirá concentrar los esfuerzos del proyecto en los procesos posteriores al reconocimiento sintáctico.

El equipo será responsable de definir la gramática, implementar sus visitantes, diseñar las reglas semánticas y construir las representaciones internas.

### 18.3. Justificación de Z3

Z3 permitirá resolver las restricciones obtenidas mediante la ejecución simbólica.

Se utilizará como componente especializado de resolución lógica, evitando la necesidad de implementar un solucionador SMT desde cero.

La interpretación de las expresiones Java, la construcción de estados simbólicos y la generación de consultas serán responsabilidad del motor desarrollado.

### 18.4. Justificación de Java

Java presenta una sintaxis estructurada y un sistema de tipos estático que facilita la delimitación inicial del lenguaje.

La selección de un subconjunto permitirá concentrar los esfuerzos en el análisis y transformación de programas sin abordar inmediatamente características como objetos, herencia, concurrencia o administración de memoria.

---

## 19. Estructura preliminar del repositorio

```text
SemanticGuard/
│
├── README.md
├── PROJECT_DEFINITION.md
├── CHANGELOG.md
├── pyproject.toml
├── .gitignore
│
├── docs/
│   ├── architecture.md
│   ├── language-specification.md
│   ├── grammar-design.md
│   ├── syntax-directed-translation.md
│   ├── semantic-model.md
│   ├── symbolic-execution.md
│   ├── refactoring-rules.md
│   ├── testing-strategy.md
│   └── development-roadmap.md
│
├── grammar/
│   └── MiniJavaSG.g4
│
├── scripts/
│   └── generate_parser.py
│
├── src/
│   └── semanticguard/
│       ├── __init__.py
│       │
│       ├── frontend/
│       │   ├── generated/
│       │   ├── lexer.py
│       │   ├── parser.py
│       │   ├── ast_nodes.py
│       │   ├── ast_builder.py
│       │   ├── symbol_table.py
│       │   ├── semantic_analyzer.py
│       │   └── diagnostics.py
│       │
│       ├── analysis/
│       │   ├── cfg.py
│       │   ├── cfg_builder.py
│       │   ├── path_explorer.py
│       │   ├── symbolic_state.py
│       │   ├── symbolic_executor.py
│       │   ├── symbolic_expressions.py
│       │   ├── constraint_solver.py
│       │   ├── semantic_comparator.py
│       │   └── concrete_validator.py
│       │
│       ├── transformations/
│       │   ├── refactoring_engine.py
│       │   ├── pattern_matcher.py
│       │   └── rules/
│       │
│       ├── generators/
│       │   ├── code_generator.py
│       │   ├── test_generator.py
│       │   ├── report_generator.py
│       │   └── graph_generator.py
│       │
│       ├── core/
│       │   ├── engine.py
│       │   ├── configuration.py
│       │   └── analysis_result.py
│       │
│       └── cli/
│           ├── commands.py
│           └── main.py
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── semantic/
│   ├── regression/
│   └── fixtures/
│
├── examples/
│   ├── equivalent/
│   ├── non_equivalent/
│   ├── refactoring/
│   ├── unreachable_code/
│   ├── boundary_cases/
│   └── invalid_programs/
│
├── benchmarks/
│   ├── datasets/
│   └── results/
│
└── vscode-extension/
```

Esta estructura representa una organización preliminar.

Los directorios y archivos podrán incorporarse progresivamente de acuerdo con las necesidades reales de la implementación.

No será necesario crear componentes vacíos únicamente para cumplir con la estructura propuesta.

---

## 20. Estrategia de pruebas y validación

### 20.1. Pruebas léxicas

Se verificará que el analizador reconozca correctamente los tokens correspondientes a las construcciones soportadas.

Se incluirán casos con caracteres inválidos, palabras reservadas, comentarios y operadores.

### 20.2. Pruebas sintácticas

Se verificará que el parser acepte programas válidos y rechace programas que incumplan la gramática.

### 20.3. Pruebas del AST

Se comprobará que las representaciones abstractas correspondan a la estructura esperada.

Se prestará especial atención a la precedencia y asociatividad de operadores.

### 20.4. Pruebas semánticas

Se incluirán casos relacionados con:

- Variables no declaradas.
- Tipos incompatibles.
- Retornos incorrectos.
- Ámbitos inválidos.
- Variables no inicializadas.
- Declaraciones duplicadas.
- Operaciones inválidas.

### 20.5. Pruebas del CFG

Se verificarán las relaciones entre nodos, bifurcaciones, retornos y caminos de ejecución.

### 20.6. Pruebas de ejecución simbólica

Se comprobará que las asignaciones y expresiones simbólicas correspondan a la semántica del programa.

También se verificará que los caminos alcanzables e inalcanzables sean identificados correctamente.

### 20.7. Pruebas de comparación semántica

Se construirán pares de funciones previamente clasificados como equivalentes o no equivalentes.

Los casos deberán incluir:

- Transformaciones que conservan el comportamiento.
- Modificaciones de operadores relacionales.
- Modificaciones de constantes.
- Cambios en expresiones aritméticas.
- Inversión de condiciones.
- Cambios en valores de retorno.
- Eliminación incorrecta de instrucciones.
- Casos relacionados con desbordamiento de enteros.
- Casos relacionados con cortocircuito lógico.

### 20.8. Pruebas diferenciales

Los resultados obtenidos mediante el motor simbólico podrán contrastarse con la ejecución concreta de las funciones mediante Java.

Esta estrategia permitirá detectar inconsistencias entre la semántica implementada por SemanticGuard y la semántica real del subconjunto de Java.

### 20.9. Pruebas de regeneración de código

Se verificará el proceso:

```text
Código fuente
    → Parse Tree
    → AST
    → Código regenerado
    → Nuevo AST
```

El código regenerado deberá ser sintácticamente válido y conservar la representación estructural y semántica relevante.

No se exigirá inicialmente la conservación exacta del formato, espacios o comentarios originales.

### 20.10. Pruebas de integración

Se comprobará el funcionamiento completo del sistema desde la recepción del código fuente hasta la generación del reporte y las pruebas de regresión.

### 20.11. Validación de pruebas generadas

Cada prueba de regresión generada deberá comprobarse ejecutándola sobre las dos implementaciones.

Cuando exista una diferencia validada, se espera que:

- La prueba sea satisfactoria sobre la implementación original.
- La prueba falle sobre la implementación modificada.
- Los resultados coincidan con el contraejemplo reportado.

---

## 21. Métricas de evaluación

La evaluación del proyecto deberá realizarse mediante un conjunto de funciones y transformaciones reproducibles.

| Métrica | Propósito |
|---|---|
| Exactitud de clasificación | Evaluar los resultados de equivalencia y no equivalencia |
| Precisión | Evaluar la proporción de diferencias reportadas que son reales |
| Recall | Evaluar la proporción de diferencias conocidas que son detectadas |
| Contraejemplos válidos | Evaluar la reproducibilidad de los contraejemplos |
| Cobertura de caminos | Evaluar la exploración de caminos alcanzables |
| Cobertura de ramas | Evaluar las alternativas de los condicionales |
| Pruebas generadas correctamente | Evaluar la validez de las pruebas producidas |
| Tiempo de análisis | Medir el rendimiento del motor |
| Consultas SMT | Evaluar la cantidad de consultas necesarias |
| Estados explorados | Analizar el comportamiento del explorador |
| Caminos descartados | Evaluar la eliminación de caminos insatisfacibles |
| Resultados inconclusos | Identificar limitaciones del análisis |
| Refactorizaciones válidas | Evaluar las transformaciones propuestas |

### 21.1. Exactitud

$$
Accuracy = \frac{TP + TN}{TP + TN + FP + FN}
$$

Donde la clase positiva corresponde a la existencia de una diferencia semántica.

### 21.2. Precisión

$$
Precision = \frac{TP}{TP + FP}
$$

### 21.3. Recall

$$
Recall = \frac{TP}{TP + FN}
$$

### 21.4. Cobertura de caminos

$$
PathCoverage =
\frac{\text{Caminos alcanzables cubiertos}}
{\text{Total de caminos alcanzables}}
\times 100
$$

Esta métrica se utilizará cuando sea posible establecer el conjunto de caminos alcanzables de referencia.

### 21.5. Tasa de contraejemplos válidos

$$
CounterexampleValidity =
\frac{\text{Contraejemplos reproducidos}}
{\text{Contraejemplos generados}}
\times 100
$$

### 21.6. Resultados inconclusos

Los resultados inconclusos deberán reportarse por separado.

No deberán clasificarse automáticamente como equivalencias o diferencias correctas.

Las métricas de clasificación deberán indicar sobre cuántos casos concluyentes fueron calculadas y qué proporción del conjunto de evaluación quedó sin resolver.

### 21.7. Conjunto de evaluación propuesto

Se propone construir un conjunto inicial de al menos 40 pares de funciones:

| Categoría | Cantidad propuesta |
|---|---:|
| Implementaciones equivalentes | 15 |
| Implementaciones no equivalentes | 15 |
| Casos límite semánticos | 10 |
| Total | 40 |

Adicionalmente, se deberán incluir programas sintácticamente inválidos, programas semánticamente inválidos y programas que contengan construcciones no soportadas.

Las cantidades representan metas iniciales de evaluación y podrán ampliarse durante el desarrollo.

---

## 22. Criterios de aceptación del MVP

El producto mínimo viable se considerará funcional cuando se cumplan los siguientes criterios:

- [ ] Existe una gramática formal documentada para MiniJava-SG.
- [ ] El lexer identifica correctamente las construcciones soportadas.
- [ ] El parser reconoce programas sintácticamente válidos.
- [ ] Los errores léxicos y sintácticos son reportados.
- [ ] El sistema construye un AST propio.
- [ ] El sistema construye y utiliza una tabla de símbolos.
- [ ] Se identifican errores semánticos básicos.
- [ ] El sistema genera grafos de flujo de control.
- [ ] El motor explora simbólicamente funciones sin ciclos.
- [ ] Se generan condiciones de camino.
- [ ] Se identifican caminos insatisfacibles.
- [ ] Se comparan dos implementaciones de una función.
- [ ] Se detectan diferencias de comportamiento.
- [ ] Se generan contraejemplos automáticamente.
- [ ] Los contraejemplos son comprobados mediante ejecución concreta.
- [ ] Se generan pruebas unitarias de regresión.
- [ ] Las pruebas generadas reproducen las diferencias identificadas.
- [ ] Se implementan al menos dos reglas de refactorización.
- [ ] Las refactorizaciones son evaluadas semánticamente.
- [ ] Se regenera código fuente a partir del AST.
- [ ] Los resultados inconclusos son identificados correctamente.
- [ ] Las construcciones no soportadas se rechazan explícitamente.
- [ ] Existe una interfaz de línea de comandos funcional.
- [ ] Los componentes principales cuentan con pruebas automatizadas.
- [ ] Se documentan los resultados experimentales.
- [ ] Se documentan las limitaciones del sistema.

---

## 23. Metodología de desarrollo

Se propone utilizar una metodología incremental, en la cual cada etapa produzca componentes funcionales, verificables y documentados.

El desarrollo deberá priorizar los componentes relacionados directamente con los objetivos académicos de la asignatura.

### Fase 0. Definición y diseño

Actividades:

- Formalizar el planteamiento del proyecto.
- Delimitar el lenguaje soportado.
- Definir la semántica de las construcciones.
- Establecer la arquitectura.
- Definir los criterios de aceptación.
- Preparar el repositorio.

Entregable:

Documentación inicial y especificación del lenguaje.

### Fase 1. Análisis léxico y sintáctico

Actividades:

- Diseñar la gramática.
- Definir tokens.
- Establecer precedencia y asociatividad.
- Generar el lexer y parser mediante ANTLR.
- Implementar el manejo de errores.
- Construir pruebas de reconocimiento.

Entregable:

Frontend capaz de reconocer las construcciones soportadas.

### Fase 2. Traducción dirigida por la sintaxis

Actividades:

- Diseñar el modelo del AST.
- Definir los atributos y reglas semánticas.
- Implementar visitantes.
- Construir el AST.
- Conservar información de ubicación.
- Implementar pruebas de representación.

Entregable:

Representación abstracta propia e independiente de ANTLR.

### Fase 3. Análisis semántico

Actividades:

- Implementar la tabla de símbolos.
- Gestionar ámbitos.
- Resolver identificadores.
- Validar tipos.
- Verificar inicializaciones.
- Validar retornos.

Entregable:

Representaciones abstractas semánticamente válidas.

### Fase 4. Representaciones de flujo de control

Actividades:

- Diseñar el modelo del CFG.
- Implementar el constructor de grafos.
- Identificar bloques y transiciones.
- Identificar puntos de entrada y salida.
- Implementar mecanismos de visualización.

Entregable:

Grafos de flujo de control funcionales.

### Fase 5. Ejecución simbólica

Actividades:

- Diseñar los estados simbólicos.
- Implementar la evaluación de expresiones.
- Gestionar entornos de variables.
- Explorar bifurcaciones.
- Construir condiciones de camino.
- Implementar el adaptador de Z3.
- Identificar caminos insatisfacibles.

Entregable:

Motor capaz de representar simbólicamente el comportamiento de funciones.

### Fase 6. Comparación semántica

Actividades:

- Unificar parámetros simbólicos.
- Comparar condiciones de camino.
- Generar restricciones de diferencias.
- Resolver consultas.
- Obtener contraejemplos.
- Validar resultados mediante ejecución concreta.
- Gestionar resultados inconclusos.

Entregable:

Motor funcional de comparación semántica.

### Fase 7. Generación de pruebas

Actividades:

- Generar entradas concretas para caminos alcanzables.
- Obtener resultados esperados.
- Diseñar plantillas de pruebas.
- Generar pruebas JUnit.
- Validar las pruebas generadas.

Entregable:

Generador automático de pruebas funcionales y de regresión.

### Fase 8. Refactorización

Actividades:

- Diseñar patrones estructurales.
- Implementar reglas de transformación.
- Modificar representaciones AST.
- Regenerar código.
- Validar semánticamente las transformaciones.

Entregable:

Motor de refactorización validada.

### Fase 9. Integración y evaluación

Actividades:

- Integrar los componentes.
- Implementar la interfaz CLI.
- Generar reportes.
- Construir el conjunto de evaluación.
- Medir el rendimiento.
- Documentar resultados.
- Preparar la demostración final.

Entregable:

Producto mínimo viable completo, probado y documentado.

### Fase 10. Ampliaciones opcionales

Actividades:

- Desarrollar la extensión para Visual Studio Code.
- Integrar Git.
- Incorporar nuevas construcciones del lenguaje.
- Implementar un DSL de reglas de transformación.
- Optimizar el motor de análisis.

Entregable:

Funcionalidades avanzadas según la disponibilidad y el alcance restante del proyecto.

---

## 24. Priorización de funcionalidades

| Funcionalidad | Prioridad |
|---|---|
| Gramática formal | Crítica |
| Análisis léxico y sintáctico | Crítica |
| Construcción del AST | Crítica |
| Traducción dirigida por la sintaxis | Crítica |
| Análisis semántico | Crítica |
| Construcción del CFG | Crítica |
| Ejecución simbólica | Crítica |
| Integración SMT | Crítica |
| Comparación semántica | Crítica |
| Generación de contraejemplos | Crítica |
| Validación concreta | Crítica |
| Generación de pruebas | Alta |
| Refactorización automática | Alta |
| Regeneración de código | Alta |
| Reportes | Alta |
| Interfaz CLI | Alta |
| Visualización avanzada | Media |
| Extensión de VS Code | Opcional |
| Integración con Git | Opcional |
| Soporte para ciclos | Opcional |
| DSL de refactorización | Opcional |
| Comparación entre lenguajes | Futura |

El proyecto deberá garantizar primero el cumplimiento de las funcionalidades críticas antes de incorporar características adicionales.

La implementación de interfaces gráficas no deberá desplazar el desarrollo de los componentes principales del análisis de programas.

---

## 25. Posibles ampliaciones

### 25.1. Integración con Git

La herramienta podrá comparar el comportamiento de una función con versiones anteriores almacenadas en un repositorio.

Mientras que Git proporciona una comparación textual, SemanticGuard podrá proporcionar una comparación basada en el comportamiento de las implementaciones soportadas.

### 25.2. Revisión automática de Pull Requests

El motor podrá integrarse dentro de procesos de integración continua.

Las modificaciones realizadas sobre funciones soportadas podrán analizarse automáticamente para identificar cambios semánticos y generar pruebas que evidencien las diferencias.

La herramienta deberá distinguir entre cambios de comportamiento y regresiones confirmadas, debido a que una modificación semántica puede ser intencionada.

### 25.3. Validación de código generado por inteligencia artificial

SemanticGuard podrá utilizarse como mecanismo independiente de validación de modificaciones propuestas por asistentes de programación basados en inteligencia artificial.

Por ejemplo, cuando un asistente genere una refactorización, el motor podrá evaluar si la modificación conserva el comportamiento de la implementación original.

El funcionamiento de esta aplicación no requerirá necesariamente incorporar un modelo de inteligencia artificial dentro de SemanticGuard.

### 25.4. Evaluación automática de ejercicios de programación

El sistema podrá comparar una implementación realizada por un estudiante con una implementación de referencia.

Cuando se detecten diferencias, podrá generar entradas que permitan demostrar los comportamientos divergentes.

Esto permitiría complementar los mecanismos convencionales de evaluación basados en casos de prueba predefinidos.

### 25.5. Detección avanzada de errores

Una ampliación del modelo semántico permitirá incorporar mecanismos para detectar:

- Divisiones por cero.
- Excepciones alcanzables.
- Condiciones contradictorias.
- Código inalcanzable.
- Desbordamientos no intencionados.
- Errores relacionados con valores límite.
- Violaciones de precondiciones y postcondiciones.

### 25.6. Incorporación de ciclos

La incorporación de ciclos requerirá mecanismos adicionales para evitar una exploración potencialmente ilimitada.

Una estrategia inicial consistirá en utilizar ejecución simbólica acotada.

Por ejemplo, explorar un ciclo hasta un máximo configurable de iteraciones.

Cuando el límite impida analizar completamente una ejecución, el resultado deberá marcarse como inconcluso.

### 25.7. Lenguaje declarativo de refactorización

Como ampliación especialmente relacionada con la asignatura de Lenguajes de Programación, se propone diseñar un DSL que permita definir reglas de transformación de código.

En lugar de implementar todas las reglas directamente en Python, el usuario podría escribirlas mediante una sintaxis declarativa propia.

Ejemplo conceptual:

```text
rule SimplifyBooleanReturn {

    match:
        if ($condition) {
            return true;
        } else {
            return false;
        }

    replace:
        return $condition;

    require:
        $condition.type == boolean;

    verify:
        semantic_equivalence;
}
```

El sistema deberá:

1. Reconocer la sintaxis del DSL.
2. Construir una representación interna de la regla.
3. Identificar patrones dentro del AST.
4. Resolver las metavariables.
5. Validar las precondiciones.
6. Aplicar la transformación.
7. Comparar semánticamente los resultados.

Esta ampliación incorporaría un segundo lenguaje formal dentro del proyecto.

Su desarrollo requerirá nuevamente análisis léxico, análisis sintáctico y traducción dirigida por la sintaxis, pero esta vez sobre un lenguaje diseñado específicamente para expresar transformaciones de programas.

### 25.8. Comparación entre lenguajes de programación

En una evolución futura, el motor podría incorporar diferentes frontends capaces de traducir código escrito en distintos lenguajes hacia una representación semántica común.

```mermaid
flowchart TD
    A[Java] --> D[Representacion intermedia]
    B[Python] --> D
    C[C++] --> D
    D --> E[Motor de analisis]
    E --> F[Comparacion semantica]
```

Esta arquitectura permitiría evaluar si una función traducida de un lenguaje a otro conserva su comportamiento.

Para ello sería necesario modelar explícitamente las diferencias semánticas entre los lenguajes involucrados.

---

## 26. Riesgos y limitaciones

| Riesgo | Impacto | Estrategia de mitigación |
|---|---|---|
| Explosión de caminos | Alto | Descartar caminos inviables y establecer límites |
| Complejidad de Java | Alto | Utilizar un subconjunto formalmente delimitado |
| Errores en el modelo semántico | Alto | Realizar pruebas diferenciales y de casos límite |
| Comparaciones incorrectas | Alto | Validar concretamente los contraejemplos |
| Declaraciones de equivalencia injustificadas | Alto | Exigir exploración completa y consultas concluyentes |
| Consultas SMT demasiado complejas | Medio-alto | Configurar tiempos máximos y reportar incertidumbre |
| Refactorizaciones incorrectas | Alto | Validar cada transformación antes de proponerla |
| Crecimiento excesivo del alcance | Alto | Priorizar el MVP |
| Acoplamiento con ANTLR | Medio | Utilizar un AST propio |
| Dependencia del IDE | Medio | Mantener un motor independiente |
| Generación incorrecta de código | Medio-alto | Implementar pruebas de regeneración |
| Consumo de tiempo en interfaces | Medio-alto | Desarrollar primero la CLI |
| Dificultad de integración | Medio | Implementar pruebas de integración progresivas |

### 26.1. Limitaciones conceptuales

La equivalencia semántica de programas arbitrarios constituye un problema indecidible en general.

Por tanto, SemanticGuard no pretende determinar la equivalencia de cualquier par de programas escritos en un lenguaje de propósito general.

El proyecto establece un subconjunto restringido y un modelo semántico explícito para hacer viable el análisis.

Incluso dentro de este subconjunto, determinados programas pueden requerir cantidades considerables de recursos debido al número de caminos o a la complejidad de las restricciones.

El sistema deberá distinguir claramente entre:

- Equivalencia establecida dentro del modelo.
- Diferencias demostradas mediante contraejemplos.
- Resultados inconclusos.
- Construcciones fuera del alcance.

### 26.2. Limitaciones de las pruebas generadas

Las pruebas generadas a partir del comportamiento de una implementación original representan pruebas de caracterización o regresión.

Estas pruebas no garantizan que la implementación original cumpla correctamente los requisitos funcionales.

Si el código original contiene un error, la herramienta podría generar pruebas que preserven dicho comportamiento.

SemanticGuard evalúa diferencias de comportamiento y no determina por sí mismo cuál comportamiento es correcto desde la perspectiva del dominio del problema.

---

## 27. Relación con la asignatura de Lenguajes de Programación

El proyecto deberá demostrar de manera explícita la aplicación de los conceptos principales de la asignatura.

| Tema de la asignatura | Aplicación dentro del proyecto |
|---|---|
| Lenguajes formales | Definición del subconjunto MiniJava-SG |
| Expresiones regulares | Reconocimiento de patrones léxicos |
| Gramáticas libres de contexto | Definición de estructuras sintácticas |
| Análisis léxico | Generación y procesamiento de tokens |
| Análisis sintáctico | Construcción del Parse Tree |
| Precedencia y asociatividad | Interpretación correcta de expresiones |
| Traducción dirigida por la sintaxis | Construcción de representaciones intermedias |
| Atributos sintetizados | Generación de nodos AST |
| Atributos heredados | Propagación de contextos semánticos |
| Análisis semántico | Validación de tipos, ámbitos e identificadores |
| Representaciones intermedias | AST, CFG y expresiones simbólicas |
| Transformación de programas | Refactorización estructural |
| Generación de código | Regeneración de programas y pruebas |
| Interpretación de lenguajes | Evaluación simbólica de instrucciones |

### 27.1. Evidencias académicas

Como parte de la documentación y presentación del proyecto, deberán incluirse:

- Especificación de la gramática.
- Definición de tokens.
- Ejemplos de derivaciones sintácticas.
- Representaciones del Parse Tree.
- Reglas semánticas asociadas a producciones.
- Ejemplos de atributos sintetizados y heredados.
- Representaciones del AST.
- Algoritmos de construcción del CFG.
- Reglas de evaluación simbólica.
- Traducción de expresiones a restricciones.
- Algoritmos de transformación.
- Ejemplos de generación de código.

Estas evidencias permitirán demostrar que el proyecto no consiste únicamente en utilizar una herramienta generadora de analizadores.

---

## 28. Aporte propio del proyecto

El aporte principal de SemanticGuard consistirá en la construcción de un sistema capaz de transformar la representación sintáctica de un programa en información utilizable para razonar sobre su comportamiento.

Los componentes externos serán utilizados únicamente como herramientas especializadas dentro de una arquitectura desarrollada por el equipo.

ANTLR proporcionará los mecanismos básicos de reconocimiento léxico y sintáctico.

Z3 proporcionará los mecanismos necesarios para resolver restricciones lógicas.

Sin embargo, ninguno de estos componentes será responsable de definir por sí mismo cómo interpretar el lenguaje soportado ni cómo comparar el comportamiento de las implementaciones.

Las principales contribuciones propias serán:

1. Diseño de una gramática formal delimitada.
2. Definición del modelo semántico del lenguaje.
3. Construcción de un AST propio.
4. Implementación de reglas de traducción dirigida por la sintaxis.
5. Gestión de símbolos y ámbitos.
6. Construcción de grafos de flujo de control.
7. Implementación de estados simbólicos.
8. Diseño de algoritmos de exploración de caminos.
9. Traducción de operaciones del lenguaje a expresiones simbólicas.
10. Generación de condiciones y restricciones.
11. Diseño del algoritmo de comparación semántica.
12. Generación y validación de contraejemplos.
13. Implementación de reglas de transformación de programas.
14. Regeneración de código fuente.
15. Generación automática de pruebas.
16. Construcción de mecanismos explicativos de los resultados.

La originalidad del proyecto no se fundamenta en afirmar que estas técnicas no existen previamente, sino en su integración dentro de un motor académico propio, explicable, extensible y orientado a la aplicación práctica de los conceptos estudiados.

---

## 29. Entregables esperados

### 29.1. Entregables de software

- Repositorio de código fuente.
- Gramática formal.
- Analizadores léxico y sintáctico.
- Motor de construcción del AST.
- Analizador semántico.
- Constructor de CFG.
- Motor de ejecución simbólica.
- Comparador semántico.
- Motor de refactorización.
- Generador de código.
- Generador de pruebas.
- Interfaz de línea de comandos.
- Conjunto de pruebas automatizadas.
- Ejemplos de uso.

### 29.2. Entregables de documentación

- Documento de planteamiento y definición del proyecto.
- Especificación formal del lenguaje.
- Documentación de la gramática.
- Documentación de las reglas de traducción.
- Documentación de la arquitectura.
- Documentación de los algoritmos.
- Especificación del modelo semántico.
- Estrategia de pruebas.
- Manual de instalación y uso.
- Reporte de evaluación experimental.
- Documentación de riesgos y limitaciones.

### 29.3. Entregables de presentación

- Presentación general del proyecto.
- Demostración del funcionamiento.
- Visualización de representaciones intermedias.
- Ejemplos de comparación semántica.
- Ejemplos de contraejemplos generados.
- Demostración de refactorizaciones.
- Resultados de las pruebas.
- Conclusiones y posibilidades de ampliación.

### 29.4. Entregables opcionales

- Extensión para Visual Studio Code.
- Integración con Git.
- DSL de reglas de refactorización.
- API de acceso al motor.
- Soporte para construcciones adicionales.

---

## 30. Antecedentes y trabajos relacionados

### 30.1. KLEE

KLEE es una herramienta de ejecución simbólica orientada a la generación automática de casos de prueba.

Su trabajo demuestra la utilidad de representar entradas simbólicamente y resolver restricciones para explorar caminos de ejecución.

SemanticGuard utilizará principios relacionados con esta técnica, pero sobre un subconjunto de Java y con un enfoque adicional en la comparación y transformación de programas.

### 30.2. Z3

Z3 es un solucionador SMT desarrollado por Microsoft Research.

Permite resolver problemas de satisfacibilidad considerando diferentes teorías matemáticas.

Su utilización permitirá implementar mecanismos de razonamiento simbólico sin desarrollar desde cero un solucionador de restricciones.

### 30.3. ANTLR

ANTLR es una herramienta para la generación de analizadores a partir de gramáticas formales.

Proporciona mecanismos para construir árboles sintácticos y recorrerlos mediante visitantes y listeners.

En SemanticGuard será utilizada como infraestructura para el frontend del lenguaje.

### 30.4. ChangeGuard

ChangeGuard es un trabajo de investigación orientado a identificar cambios de comportamiento entre distintas versiones de código mediante ejecución comparada guiada por aprendizaje.

Aunque su metodología difiere del enfoque simbólico planteado para SemanticGuard, constituye un antecedente relevante para la detección de cambios semánticos y la evaluación de refactorizaciones.

---

## 31. Referencias bibliográficas y técnicas

### 31.1. Bibliografía académica

1. Aho, A. V., Lam, M. S., Sethi, R., & Ullman, J. D. (2006). *Compilers: Principles, Techniques, and Tools*. Second Edition. Addison-Wesley.

2. Cooper, K. D., & Torczon, L. (2011). *Engineering a Compiler*. Second Edition. Morgan Kaufmann.

3. King, J. C. (1976). Symbolic execution and program testing. *Communications of the ACM, 19*(7), 385–394.

4. Cadar, C., Dunbar, D., & Engler, D. (2008). KLEE: Unassisted and Automatic Generation of High-Coverage Tests for Complex Systems Programs. *8th USENIX Symposium on Operating Systems Design and Implementation (OSDI)*.

   https://www.usenix.org/conference/osdi-08/klee-unassisted-and-automatic-generation-high-coverage-tests-complex-systems

5. De Moura, L., & Bjørner, N. (2008). Z3: An Efficient SMT Solver. *Tools and Algorithms for the Construction and Analysis of Systems (TACAS)*.

6. Fowler, M. (2018). *Refactoring: Improving the Design of Existing Code*. Second Edition. Addison-Wesley.

7. Parr, T. (2013). *The Definitive ANTLR 4 Reference*. The Pragmatic Bookshelf.

8. Gröninger, L., Souza, B., & Pradel, M. (2025). ChangeGuard: Validating Code Changes via Pairwise Learning-Guided Execution. *Proceedings of the ACM on Software Engineering*.

   https://doi.org/10.1145/3715760

### 31.2. Documentación técnica

- ANTLR: https://www.antlr.org/
- ANTLR Documentation: https://github.com/antlr/antlr4/blob/dev/doc/index.md
- ANTLR Python Target: https://github.com/antlr/antlr4/blob/dev/doc/python-target.md
- Z3 Guide: https://microsoft.github.io/z3guide/
- Z3 Bitvectors: https://microsoft.github.io/z3guide/docs/theories/Bitvectors/
- Programming Z3: https://z3prover.github.io/papers/programmingz3.html
- Java Language Specification: https://docs.oracle.com/javase/specs/
- JUnit: https://junit.org/
- Graphviz: https://graphviz.org/
- VS Code Extension API: https://code.visualstudio.com/api
- KLEE: https://klee.github.io/

---

## 32. Glosario

| Término | Definición |
|---|---|
| Lexer | Componente encargado de transformar caracteres en tokens |
| Token | Unidad léxica reconocida por el analizador |
| Parser | Componente encargado de reconocer estructuras gramaticales |
| Gramática | Conjunto de reglas que define la estructura de un lenguaje |
| Parse Tree | Árbol que representa las producciones utilizadas durante el análisis sintáctico |
| AST | Representación abstracta de la estructura de un programa |
| CFG | Grafo que representa los posibles flujos de ejecución |
| Traducción dirigida por la sintaxis | Técnica que asocia reglas semánticas a producciones gramaticales |
| Tabla de símbolos | Estructura que almacena información de identificadores |
| Ejecución simbólica | Técnica de análisis mediante entradas representadas simbólicamente |
| Path Condition | Restricciones necesarias para recorrer un camino |
| Estado simbólico | Representación de variables, restricciones y posición de ejecución |
| SMT | Satisfacibilidad módulo teorías |
| Solver | Herramienta utilizada para resolver restricciones |
| SAT | Resultado que indica la existencia de una solución |
| UNSAT | Resultado que indica la inexistencia de una solución |
| Contraejemplo | Entrada que demuestra el incumplimiento de una propiedad |
| Equivalencia semántica | Igualdad de comportamiento observable dentro de un modelo definido |
| Refactorización | Transformación estructural que conserva el comportamiento |
| Regresión | Alteración no deseada de un comportamiento previamente existente |
| DSL | Lenguaje diseñado para un dominio específico |
| MVP | Producto mínimo viable |
| CLI | Interfaz de línea de comandos |
| IDE | Entorno de desarrollo integrado |

---

## 33. Resultados esperados

Al finalizar el proyecto se espera obtener una herramienta capaz de recibir funciones escritas en un subconjunto de Java, construir sus representaciones sintácticas y semánticas, explorar simbólicamente sus posibles caminos y determinar si existen diferencias de comportamiento entre distintas implementaciones.

El sistema deberá proporcionar evidencia reproducible de las diferencias identificadas mediante contraejemplos y pruebas de regresión.

Asimismo, deberá permitir realizar transformaciones estructurales sobre el código fuente y evaluar si dichas transformaciones conservan el comportamiento de la implementación original.

Desde una perspectiva académica, se espera demostrar que los conceptos de análisis léxico, análisis sintáctico y traducción dirigida por la sintaxis pueden utilizarse como fundamento para construir herramientas de análisis avanzado de programas.

Desde una perspectiva práctica, se espera obtener un motor extensible que pueda evolucionar hacia aplicaciones relacionadas con revisión automática de código, mantenimiento de software, evaluación de ejercicios de programación y validación de modificaciones generadas mediante inteligencia artificial.

---

## 34. Conclusión

SemanticGuard propone una aplicación práctica de los fundamentos de los lenguajes de programación mediante el desarrollo de un motor de análisis, transformación y validación semántica de código fuente.

A diferencia de una herramienta limitada al reconocimiento sintáctico o a la detección de patrones estructurales, el sistema utilizará las representaciones obtenidas durante el análisis como punto de partida para construir modelos del comportamiento de los programas.

La integración de árboles sintácticos abstractos, grafos de flujo de control, ejecución simbólica, resolución de restricciones y generación automática de pruebas permitirá desarrollar una solución que combine fundamentos teóricos y aplicaciones reales de la ingeniería de software.

El proyecto busca demostrar que analizar un programa no consiste únicamente en reconocer su sintaxis, sino también en construir representaciones que permitan comprender, transformar y razonar sobre su comportamiento.

---

> **Principio fundamental del proyecto**
>
> SemanticGuard no se limita a indicar cómo modificar un programa. Busca determinar si dicha modificación altera su comportamiento y, cuando identifica una diferencia, proporciona evidencia concreta que permite reproducirla y comprenderla.
