# MiniJava-SG

## Fase 1 · métodos aislados

Un archivo contiene uno o más métodos sin envoltura de clase ni modificadores. Cada método tiene nombre único, retorno `int` o `boolean` y cero o más parámetros del mismo conjunto de tipos. Las comparaciones alinean firmas por número y tipos de parámetros en orden y tipo de retorno. Los nombres de los parámetros pueden variar.

~~~text
program     = function { function } EOF
function    = type IDENT "(" [ param { "," param } ] ")" block
param       = type IDENT
type        = "int" | "boolean"
block       = "{" { statement } "}"
statement   = block | declaration ";" | assignment ";" | ifStmt | "return" expr ";"
declaration = type IDENT [ "=" expr ]
assignment  = IDENT "=" expr
ifStmt      = "if" "(" expr ")" block [ "else" ( block | ifStmt ) ]
expr        = orExpr [ "?" expr ":" expr ]
orExpr      = andExpr { "||" andExpr }
andExpr     = equality { "&&" equality }
equality    = relational { ( "==" | "!=" ) relational }
relational  = additive { ( "<" | "<=" | ">" | ">=" ) additive }
additive    = product { ( "+" | "-" ) product }
product     = unary { ( "*" | "/" | "%" ) unary }
unary       = ( "!" | "-" ) unary | primary
primary     = DECIMAL | "true" | "false" | IDENT | "(" expr ")"
~~~

`IDENT` usa `[A-Za-z_][A-Za-z0-9_]*` y excluye palabras reservadas de Java, `true`, `false` y `null`. `DECIMAL` usa `0|[1-9][0-9]*`, sin sufijos ni separadores. Se admiten magnitudes hasta `2147483647` y `2147483648` únicamente como operando inmediato de `-` para escribir `-2147483648`. Se omiten espacios, tabulaciones, saltos de línea, comentarios `//` hasta fin de línea o de archivo y comentarios `/* … */` sin anidamiento. Las llaves obligatorias en las ramas evitan la ambigüedad de asociación de `else`. El AST representa `else if` como un `IfStmtNode` dentro del `BlockNode` de la rama alternativa.

De mayor a menor precedencia: primarias, unarios, multiplicativos, aditivos, relacionales, igualdad, `&&`, `||`, ternario. Los niveles binarios son asociativos a la izquierda. Los prefijos y el ternario se anidan a la derecha. El ternario forma parte de la Fase 1 para conservar el ejemplo de refactorización de la sección 8 y la construcción prevista en la sección 9.3 de la definición.

- Los parámetros se consideran inicializados al entrar. Las declaraciones se asocian con un ámbito léxico de método o bloque. Se rechazan redeclaraciones dentro de ámbitos locales activos, incluidos los parámetros. Se permiten nombres iguales en ámbitos hermanos. Una lectura exige asignación definida en todos los caminos que la alcanzan.
- La aritmética, la negación aritmética y las comparaciones de orden consumen `int`. Las de orden devuelven `boolean`. La igualdad compara operandos del mismo tipo. `!`, `&&`, `||` y la condición de `if` y del ternario usan `boolean`. Las dos alternativas del ternario tienen el mismo tipo. Inicializaciones, asignaciones y retornos exigen coincidencia exacta de tipos.
- Las entradas `int` son enteros matemáticos. Los resultados de aritmética siguen en ℤ y pueden exceder los límites del `int` de Java. Por ejemplo, `2147483647 + 1` vale `2147483648`. La restricción de literales conserva la sintaxis decimal seleccionada de Java, mientras que el perfil matemático define el dominio de análisis.
- Para `b != 0`, `a / b` trunca hacia cero y `a % b` vale `a - b * (a / b)`. Ejemplos: `-7 / 3 == -2`, `7 / -3 == -2`, `-7 % 3 == -1` y `7 % -3 == 1`. En ℤ, `-2147483648 / -1` vale `2147483648`. El valor de Java para ese caso es `-2147483648`.
- Los operandos se evalúan de izquierda a derecha. `&&` omite el operando derecho si el izquierdo es falso, `||` lo omite si el izquierdo es verdadero y `?:` evalúa solo la alternativa elegida. Cuando se evalúa `/` o `%` con divisor cero, el camino termina con `java.lang.ArithmeticException`. Se compara la clase de excepción y cada camino normal debe terminar con un `return` del tipo declarado.

Quedan fuera de Fase 1 los ciclos, arreglos, llamadas, clases, estados externos, E/S, `void`, conversiones, punto flotante, funciones sobrecargadas, asignaciones compuestas, operadores bit a bit, `throw` y `try/catch`. Las funciones son deterministas.

## Fase 2 · bucles acotados

Añadir `while (expr) block` y `for (init; guard; update) block`. `init` es una declaración, asignación o vacío. `guard` es una expresión booleana o vacío, que equivale a `true`. `update` es una asignación o vacío. La inicialización ocurre una vez. La guarda se evalúa antes de cada iteración y la actualización después de cada cuerpo que termina normalmente. El inicializador del `for` tiene ámbito que incluye guarda, cuerpo y actualización. El AST puede normalizar `for` a un bloque con inicializador y un `WhileStmtNode` con la actualización tras el cuerpo. Un `return` o excepción omite la actualización. `break`, `continue` y `++/--` quedan fuera del subconjunto.

Se exploran hasta `k` ejecuciones del cuerpo por entrada dinámica al bucle y por camino, con contadores independientes para bucles anidados. Si después de la iteración `k` la guarda puede seguir verdadera, queda comportamiento sin resolver. El criterio de `UNKNOWN` se detalla en [ARCHITECTURE.md](ARCHITECTURE.md).

## Fase 3 · arreglos y auxiliares

Alcance previsto para la siguiente revisión del contrato:

- `int[]` unidimensional, creación mediante `new int[expr]`, longitud con `a.length`, lectura con `a[expr]` y escritura con `a[expr] = expr;`. Se admiten arreglos como parámetros y variables locales. Los elementos comienzan en cero al crear el arreglo. Se usa índice base cero, con `NegativeArraySizeException` si la longitud es negativa y `ArrayIndexOutOfBoundsException` al acceder fuera de rango. Asignar o pasar un arreglo conserva su referencia. Dos parámetros pueden compartir un arreglo. El resultado observable incluye el contenido final de los arreglos recibidos, también si la función termina con una excepción. Las dimensiones e índices usan expresiones de tipo int y los elementos reciben valores int. La sintaxis amplía las expresiones primarias con creación y llamadas, y admite acceso y longitud sobre identificadores de arreglo. La comparación de referencias y las ramas de ternario de tipo arreglo quedan fuera del alcance. Se conserva el orden de evaluación de Java en lectura, escritura y creación. La revisión de contratos deberá representar el estado y la identidad de los arreglos. Se excluyen literales de arreglo, arreglos multidimensionales, referencias nulas y arreglos como retorno.
- Llamadas `IDENT([ expr { "," expr } ])` a funciones del mismo programa, con argumentos evaluados de izquierda a derecha, aridad y tipos exactos y retorno primitivo. El grafo de llamadas debe ser acíclico. Se excluyen receptores, sobrecarga, recursión y llamadas externas.
- Extensión opcional de VS Code sobre la CLI. El esquema v1 carece de nodos de arreglo y llamada.

Las reglas de operadores se basan en el [capítulo 15 de la especificación de Java](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html).

