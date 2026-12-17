# Ensayos locales sin llamadas a modelos

Ejecuta estos ejemplos desde la raíz de AgentForge. Usan entradas sintéticas y solo escriben en la salida de la terminal.

```powershell
python -m audit.simulate compare examples/compare.json
python -m audit.simulate schedule examples/schedule.json
python -m audit.simulate impact examples/impact.json --root .
```

## Comparar estrategias

Duplica el ejemplo fuera del repositorio. Usa un par A y B por bloque con igual trabajo, revisión de partida, máquina, estado de caché, controles, proveedor y modelo. Mide segundos transcurridos hasta la aceptación de cada variante y separa entrada nueva, salida, lecturas y escrituras. Usa solo tiempos completos de bloques no solapados. Si cambia un control, falta una pareja, hay defectos pendientes o falta aceptación, no se emite un ahorro.

La mediana es A menos B por categoría. El balance se calcula sumando diferencias y restando la inversión del ensayo. El ejemplo ahorra 5 segundos netos pero consume 40 tokens nuevos adicionales al incluir el estudio. Las lecturas y escrituras quedan separadas. Un par no establece causalidad, equivalencia económica ni validación estadística. Indica los costes de los ensayos adicionales completos en los campos study si no sustituyen trabajo productivo.

## Simular la cola

Introduce trabajos con identificadores únicos, prioridad, espera en segundos, requisitos y estado. Se ordenan por prioridad y por tramos de cinco minutos de espera. Los trabajos pendientes requieren que sus dependencias estén superadas. El prototipo reserva un único turno pesado para Rust, E2E o verificación completa. Con datos antiguos, CPU o RAM al 90 % aplaza nuevos trabajos pesados. Estos umbrales son hipótesis. Las tareas ligeras independientes siguen siendo candidatas. La pausa evita nuevas admisiones. La deuda conserva los identificadores obligatorios sin superar. La simulación no lanza ni cancela procesos.

## Invalidar fragmentos

Para probar el tutorial, guarda el resultado de la primera ejecución en un archivo privado. Copia el objeto hashes al campo previous del manifiesto. Vuelve a ejecutar después de un cambio. Los identificadores de changed deben revisarse. Los de reused mantienen fuentes y dependencias idénticas. Los de removed han desaparecido.

Cada unidad admite archivos de guion, locución, subtítulos, captura, recorrido, plantilla o requisitos en sources. Incluye sus dependencias en requires y registra la versión del generador en la unidad. Si cambia solo el guion de una escena, se invalidan ella y el montaje que la utiliza. La utilidad identifica cambios en archivos, no diferencias semánticas ni variaciones externas de una aplicación. Todavía no graba, narra ni exporta vídeo.
