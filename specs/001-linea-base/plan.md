# Plan técnico de la línea base

Usar Python 3.12 y su biblioteca estándar como herramienta de investigación. Esta elección no fija el lenguaje del motor futuro. Aislar el renderizado Markdown de las consultas. SQLite proporciona un corte transaccional de run y request. Los ficheros JSONL y CSV se leen de manera independiente. Las consultas y agregaciones son locales.

| Entrada | Qué aporta | Riesgo |
|---|---|---|
| request y run | Petición, rol y cobertura | Identificador de tarea ausente |
| modelos.jsonl | Contraste del último acumulado | Doble recuento |
| errores y sombra | Salud del colector y comparación | Reintentos y casos sin clasificar |
| ejecuciones CSV | Tiempos y fases | Espera concurrente y comandos truncados |
| Biblioteca | Huellas y referencias | Una coincidencia literal exige revisión |

La salida contiene baseline.json, inventory.json y resumen.md. Para conservar un corte, usar otra carpeta de salida. No intentar corregir la fuente. La demo crea una base efímera en un directorio temporal, pasa por el CLI real y conserva solo los agregados en .local/demo.

Comprobar el flujo con unittest, ejecución de ejemplo y reconciliación local. La retirada consiste en dejar de ejecutar el auditor. No hay procesos residentes. El siguiente paso requiere diseñar la relación entre intentos, varios encargos por tarea y varios trabajos por encargo.
