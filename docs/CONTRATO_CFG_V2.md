# P2-0 · Contrato congelado de bucles

Base de trabajo para [el plan de Fase 2](PLAN_FASE_2.md). Esta entrega valida estructura y serialización. Los resultados de ejecución de la tabla inferior son oráculos para los siguientes agentes.

## Intercambio

Usar el lector público `ControlFlowGraph.from_json` o `.from_dict`. V1 conserva campos, tipo Python y JSON. V2 devuelve `ControlFlowGraphV2`, subtipo inmutable del contrato original, con `schema_version=2` y dos campos JSON obligatorios, incluso cuando son listas vacías:

- `loops`: arreglo de `LoopRegion(loop_id, header_id, member_block_ids, parent_loop_id)`. Los IDs son opacos y únicos en el grafo. Los miembros incluyen la cabecera y los miembros de todos los descendientes. El padre es el contenedor estricto inmediato, o null. Los hermanos son disjuntos. Una cabecera vacía contiene solo la decisión representada por sus aristas TRUE/FALSE con la misma guarda.
- `unreachable_block_ids`: terminales vacíos, sin sucesores, para finales de método cuya inalcanzabilidad normal estableció A2. No son retornos ni pertenecen a `exit_block_ids`. Ejemplo: salida FALSE de `while(true){}`. La validación estructural no demuestra inviabilidad. Si se alcanza uno bajo condiciones no descartadas, B debe informar análisis inconcluso con motivo, nunca inventar un retorno.
- Todas las entradas externas a una región pasan por su cabecera. TRUE entra al cuerpo; en cuerpo vacío puede regresar directamente a la cabecera. FALSE sale. Un retorno temprano termina sin aristas salientes. Un salto desde un miembro a su cabecera continúa la activación. Al retirar esos saltos, el grafo debe ser acíclico. Todos los bloques son alcanzables estructuralmente desde la entrada (sin resolver guardas).
- A seguirá produciendo v1 para métodos sin bucles. El constructor v2 admite regiones vacías para interoperabilidad. La compatibilidad garantizada es la del lector nuevo con datos v1. B1a de Fase 1 no es un consumidor de ejecución v2.

## Política de análisis

`LoopBound(max_loop_iterations=k)` es un modelo de configuración independiente del CFG. JSON: `{"max_loop_iterations":2}`. Las APIs incorporarán el argumento opcional por nombre `max_loop_iterations=None`. Null mantiene el uso acíclico; solicitar explorar un grafo con bucles sin cota explícita da UNSUPPORTED con diagnóstico. Un valor válido es un entero no negativo, excluidos booleanos.

Al entrar desde fuera (incluida la entrada inicial del método) crear un contador en cero. En la cabecera, evaluar la guarda una vez, incluso si ya se alcanzó k. Si lanza, conservar la excepción. FALSE sale y descarta el contador. TRUE con contador menor que k entra al cuerpo y lo incrementa; TRUE con contador igual a k produce `TruncatedOutcome("LOOP_LIMIT:<loop_id>:<k>")` en la cabecera y conserva las restricciones y los enlaces SSA del camino. El límite no consume una escritura ni ejecuta el cuerpo adicional. Podar solo alternativas demostradas inviables. Mantener el contador por camino y activación, reiniciar el hijo cada vez que se reentra desde el padre y conservar versiones SSA independientes de los contadores. Un retorno o excepción termina la ruta completa.

Un testigo reproducido permite NON_EQUIVALENT incluso con cortes pendientes. Sin testigo, una continuación factible o no resuelta fuera de la cota da UNKNOWN. EQUIVALENT exige cobertura completa y ausencia demostrada de diferencias. El límite de consultas y el de pasos del replay concreto son presupuestos distintos.

## Mocks y oráculos

En [tests/mocks/loops](../tests/mocks/loops/) cada JSON válido es un método sin parámetros; las coordenadas son sintéticas.

| Archivo | Cota | Resultado esperado de B2.1 |
| --- | --- | --- |
| zero.json | 0 | Guarda falsa, retorno 0 |
| guard_exception.json | 0 | La guarda lanza java.lang.ArithmeticException |
| early_return.json | 0 / 1 | Corte L / retorno 7 en el primer cuerpo |
| forever.json | 0 / 2 | Corte L en ambos casos; jamás un retorno |
| count1.json | 0 / 1 | Corte L / retorno 1 |
| count2.json | 1 / 2 | Corte L / retorno 2 tras comprobar la guarda final |
| nested.json | 1 / 2 | Corte en inner / retorno 4; dos activaciones interiores independientes |
| invalid/undeclared_cycle.json | cualquiera | El lector debe rechazarlo antes de explorar |

Para el comparador posterior: count1 contra count2, con k=1, debe dar UNKNOWN y con k=2, NON_EQUIVALENT con entradas vacías y resultados 1 y 2. count2 contra sí mismo con k=2 debe dar EQUIVALENT.

## Encargos paralelos

**A2.1 · Parser.** Lee este contrato, LANGUAGE_SUBSET.md, src/contracts/ast_nodes.py y los tests de A1. Trabaja en src/parser/, tus tests/unit/test_parser_loops.py y tu fila de PROGRESS. Acepta while y for con bloques y cláusulas opcionales según el subconjunto. Normaliza for a un bloque exterior con inicialización y WhileStmtNode; dentro del while conserva el bloque léxico del cuerpo y agrega la actualización como hermana posterior. Usa true para la guarda omitida. Conserva posiciones de origen y documenta las sintéticas. Prueba cláusulas vacías, anidamiento, límites de ámbito en la forma del árbol, retorno antes de actualización, rechazo de break, continue y ++, ida y vuelta JSON y regresiones A1. Regenera ANTLR desde la gramática. Semántica y CFG quedan a sus respectivos agentes.

**B2.1 · Explorador.** Lee este contrato, src/contracts/cfg_models.py, symbolic_models.py, src/symbolic/ y los oráculos. Trabaja en src/symbolic/, tests/unit/test_symbolic_loops.py y tu fila de PROGRESS. Extiende explore_cfg con la opción documentada. Reconoce v2 por tipo y metadatos, conserva el comportamiento v1 y su rechazo de ciclos. Implementa evaluación de guarda con cota, contadores dinámicos por camino, SSA y trazas con visitas repetidas. Usa la factibilidad inyectada; conserva el desacoplamiento de Z3. Prueba todos los oráculos y la serialización del informe. Añade un caso de guarda simbólica al llegar a k con dos alternativas (salida y corte), y uno de retorno o excepción que omite la actualización. Mantén las APIs de solver, CLI y UI para sus entregas posteriores.

Cada agente parte del commit que publica P2-0 en su propia rama. Ejecuta sus tests y la suite completa, documenta evidencia y entrega para auditoría antes de integrar.
