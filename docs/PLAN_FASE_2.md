# Fase 2 · Bucles estructurados y exploración acotada

## Entrega y punto de partida

Una persona podrá comparar dos métodos MiniJava con `while` o `for`, fijar el límite de iteraciones y distinguir una diferencia reproducida de una exploración incompleta. El Workbench mostrará dónde se agotó el límite. B2 podrá generar JUnit para un testigo que también se reproduzca en Java.

La base de planificación es `main@f47ced4`. La revisión de integración anterior registró 226 pruebas aprobadas. Reproducir la línea base al iniciar la implementación. Se mantienen el modelo de enteros matemáticos, la aritmética con signo, el cortocircuito y las excepciones de Fase 1. Los arreglos y las llamadas auxiliares siguen en Fase 3. Las reglas de sintaxis están en [LANGUAGE_SUBSET.md](LANGUAGE_SUBSET.md).

## Decisiones para desacoplar los bloques

1. **Representación del programa.** Reutilizar `WhileStmtNode`. Normalizar `for (init; guard; update) { cuerpo }` a un bloque exterior con el inicializador y un `while`. Dentro del bucle, conservar el cuerpo original como bloque anidado y colocar la actualización **después y fuera** de ese bloque. Así la actualización ve el índice del inicializador y las variables exteriores, pero no las locales del cuerpo. Una guarda omitida equivale a `true`. Un retorno o excepción omite la actualización. El regenerador puede emitir la forma normalizada.
2. **Intercambio entre A y B.** Proponer un CFG v2 para ciclos estructurados, con identificador de bucle, cabecera que evalúa la guarda, pertenencia de bloques y anidamiento. El contrato debe distinguir entrada desde fuera, retorno a la cabecera y salida, incluso si el cuerpo está vacío o termina siempre en retorno. Congelar nombres y JSON en P2-0. Seguir leyendo los seis mocks v1 y conservar su ida y vuelta exacta. El decodificador actual exige campos exactos: añadir un campo obligatorio a v1 rompería a los consumidores.
3. **Límite.** Proponer `max_loop_iterations=None` como opción compatible para las APIs actuales: los CFG acíclicos mantienen su comportamiento y los ciclos requieren un límite explícito. Un entero `k >= 0` cuenta entradas al cuerpo por camino y **por activación**. Al llegar a la cabecera con contador igual a `k`, evaluar la guarda: falsa permite salir, verdadera factible trunca antes de ejecutar otro cuerpo, excepción termina el camino. Con factibilidad desconocida conservar la incertidumbre. Reiniciar el contador interior al reentrar desde el exterior. Los presupuestos de consultas, pasos concretos y tiempo son independientes de `k`.
4. **Veredicto.** Un testigo concreto reproducido permite `NON_EQUIVALENT` aun con caminos pendientes. Sin testigo, una continuación factible o sin resolver fuera de la cota implica `UNKNOWN`. Para `EQUIVALENT` deben quedar cubiertos todos los caminos relevantes y descartadas las diferencias. Dos ejecuciones truncadas no constituyen retornos iguales. JUnit exige además reproducción en Java.
5. **Finales de función.** A2 determina si existe continuación normal; A3 debe conservar la evaluación de guardas que puedan lanzar y representar también un bucle sin salida normal. P2-0 fijará con un fixture cómo representar la salida estructural inalcanzable de `while(true){}` en v2. No inventar retornos ni convertir el límite de exploración en una salida del programa.

## Reparto y secuencia

Cada fila es un encargo independiente y un PR revisable. La columna de escritura delimita código de producción. Las únicas excepciones ordinarias son las pruebas propias, las integraciones acordadas y la fila propia del tablero. Arquitectura crea las filas de Fase 2 al abrir la implementación y conserva el historial de Fase 1. Una dependencia se satisface con el contrato o fixture aprobado; el otro desarrollador puede continuar con su propia rama.

| Encargo | Depende de | Escritura | Entrega y evidencia de aceptación |
|---|---|---|---|
| P2-0 · Arquitectura, revisión de A y B | Línea base | `src/contracts/`, fixtures nuevos en `tests/mocks/`, tests de contrato y docs rectores | Esquema v2, compatibilidad v1, validación de metadatos y opción de cota. Fixtures hechos a mano para cero iteraciones, retorno temprano, ciclo sin salida, anidamiento y ciclo mal formado. Ambos bloques cargan el mismo JSON. |
| A2.1 · Gramática y Visitor | Regla de normalización acordada | `src/parser/` | Reconocer las dos formas, cláusulas vacías y posiciones de origen. Regeneración limpia con ANTLR. Probar rechazo de `++`, `break` y `continue`. |
| A2.2 · Semántica de ciclos | AST acordado; puede usar AST manual | `src/semantics/` | Resolver alcance del índice, tipos y asignación definida. Contemplar cero iteraciones, primera lectura antes de escribir, retornos y guardas constantes. Declarar `x` solo en el cuerpo no la hace visible en la actualización. |
| A2.3 · CFG y DOT | P2-0; AST resuelto real o manual | `src/cfg/` | Cabecera, ramas, retorno a la guarda y salida; los retornos del cuerpo son terminales. Sustituir la suposición de orden topológico de `trim_fallthrough` donde corresponda. Probar DOT y serialización para ciclos anidados y sin salida normal. |
| A2.4 · Regeneración y reglas existentes | AST acordado; A2.1–A2.3 para integración | `src/transformer/` | Emitir `while`, preservar alcance y orden al regenerar `for`. Reanalizar y construir CFG. Mantener propuestas sin recomendación ante `UNKNOWN`. Probar las reglas existentes dentro de un cuerpo; no introducir optimizaciones de bucles en esta entrega. |
| B2.1 · Exploración y SSA | P2-0, con mocks | `src/symbolic/` | Reemplazar el rechazo global de ciclos por reconocimiento de los estructurados bajo cota. Contadores aislados por camino y activación, definiciones SSA nuevas por escritura, `TruncatedOutcome` trazable con bucle y cota. Mantener la factibilidad inyectada y el núcleo independiente de Z3. |
| B2.2 · Comparación y reproducción | P2-0 y salida acordada de B2.1 | `src/solver/` | Propagar la opción a ambas versiones. Comparar retornos y excepciones, distinguir corte de inviabilidad y reproducir testigos en CFG cíclicos. Un límite de pasos durante la reproducción no confirma un testigo. Probar precedencia del testigo sobre los cortes pendientes. |
| B2.3 · Reproducción Java y JUnit | A2.4 y B2.2 para integración | `src/testgen/` solo si lo exige una prueba; tests propios | Comprobar que el mismo test generado pasa en v1 y falla por aserción en v2 para un bucle que termina. Mantener timeout y uso de fuente regenerada. Si B2 ya cumple, entregar evidencia de integración sin reescribirlo. |
| B2.4 · Fachada y terminal | APIs de A y B integradas | `src/cli/` | Exponer la cota en comparación y refactorización, conservarla en el informe y explicar corte o presupuesto agotado. Propagarla también al trazado del contraejemplo. |
| B2.5 · Workbench | Informe de B2.4 | `src/ui/` | Selección de cota, ejemplo editable y visualización del camino con visitas repetidas y motivo de corte. Verificar que solo se ofrece JUnit cuando se obtuvo un testigo reproducido. |
| P2-F · Auditoría conjunta | Entregas anteriores | Tests de integración acordados y documentación | Suite completa desde clon limpio, ejecución independiente de ambos ejemplos de abajo y repetición de la demostración de 18 años de Fase 1. |

Los códigos A2.x/B2.x identifican **bloque, fase y encargo** en este plan. Por ejemplo B2.1 amplía el explorador B1a de Fase 1; el generador JUnit original sigue identificado como B2 en el tablero histórico.

## Dos ejemplos que fijan la aceptación

**Cota exacta.** Comparar `int f(){int i=0; while(i<2){i=i+1;} return i;}` con `int f(){return 2;}`. Con `k=1`, esperar `UNKNOWN`. Con `k=2`, la guarda tras el segundo cuerpo resulta falsa y se espera `EQUIVALENT`. Añadir `k=0` con guarda inicialmente falsa (retorno inmediato), verdadera (corte) y que divide por cero (excepción observable).

**Diferencia reproducible.** Comparar una función que ejecuta `for(int i=0; i<2; i=i+1){x=x+1;}` con otra que cambia la guarda a `i<1`; ambas inicializan `int x=0;` y retornan `x`. Con `k=2`, esperar `NON_EQUIVALENT` con entradas vacías y resultados 2 y 1. La misma prueba JUnit debe pasar en la original y fallar en la modificada. Como prueba de anidamiento, ejecutar dos iteraciones exteriores con dos interiores cada una: con `k=2` deben completarse cuatro cuerpos interiores en total.

## Dinámica de trabajo

1. Arquitectura abre P2-0 desde `main`, registra el resultado real de la suite y revisa con ambos desarrolladores dos JSON de ejemplo y la política de cotas antes de congelar el contrato. Los mocks deben incluir expectativas para varias cotas y sobrevivir al ida y vuelta JSON.
2. Tras P2-0, la persona A arranca A2.1 y la persona B arranca B2.1 con los fixtures. La persona A integra primero el recorrido Java → CFG; la B, el recorrido CFG → veredicto. Cada agente recibe la fila que le corresponde, el SHA base, los tests exigidos y las fronteras de escritura.
3. Antes de cada integración, Arquitectura comprueba el diff contra su base, ejecuta las pruebas del módulo y la suite completa y prueba al menos un caso adverso. Ante un fallo devuelve un prompt de corrección al mismo agente. Con auditoría verde se consolida un commit atómico en rama de trabajo y se entrega un comando de prueba manual.
4. La última integración recorre Java → Workbench → JUnit. Documentar el límite usado junto al resultado y publicar evidencia de las regresiones de Fase 1. Las extensiones de Fase 3 se planifican después.
La especificación congelada de P2-0, los oráculos y los encargos iniciales están en [CONTRATO_CFG_V2.md](CONTRATO_CFG_V2.md).
