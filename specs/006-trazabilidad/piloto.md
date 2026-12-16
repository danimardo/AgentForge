# Propuesta reversible para LexVox

**Estado**. Probada en un [worktree aislado](../../integrations/lexvox/README.md). La [observación pasiva](../../integrations/lexvox/OBSERVACION.md) está activa en la raíz principal. El vínculo explícito de intentos sigue en pruebas. No habilitar a la vez en los tres paquetes de prompts.

## Qué se conserva

El registrador de modelos ya mide peticiones y usa una ejecución por sesión y agente. El registrador de resultados puede actualizar ese registro si recibe el identificador de ejecución exacto. Los controles del arnés y la revisión independiente siguen siendo obligatorios. El panel registra pasos observados con otras claves y no constituye una segunda fuente de peticiones para este informe.

## Cambio propuesto para el coordinador

1. Antes de delegar, capturar el commit base completo del worktree, la especificación, la tarea, el número de intento y los controles exigidos. Si hay cambios previos no reproducibles, marcar el ensayo como no comparable. Conservar el identificador de intento emitido por AgentForge.
2. Asignar una sola tarea por ejecución medida. Usar la etiqueta `[T001]` en la descripción o el código OM admitido por el proyecto. El lector local valida la compatibilidad con los metadatos de la base. Una etiqueta repetida en dos especificaciones no basta para atribuir una ejecución.
3. Al concluir cada delegación, obtener el run_id real del registrador. Comprobar sesión, agente, proyecto y tarea. Emitir link una sola vez por ejecución, con padre si está comprobado. Un coordinador compartido queda sin asignar. No repartirlo proporcionalmente. Si el mismo agente cubre varias tareas, omitir el vínculo y conservar el consumo sin atribuir.
4. Si el arnés ya invoca el registro de resultados, pasar el run_id verificado al emitir el veredicto del implementador. Nunca inventar otro ni invocar el escritor para reconstruir el pasado. Para la primera prueba usar una base temporal, conservar la base original intacta y dejar que el coordinador confirme los resultados. El identificador de la ejecución y el del intento son distintos.
5. Cada verificador mide inicio y fin UTC en milisegundos y emite check con un nombre estable. El resultado de un comando lanzado en segundo plano permanece desconocido hasta comprobar su salida final. Un error esperado de TDD permanece visible. La repetición sobre el mismo control usa otro ID y su último resultado decide el cierre. Los controles se invalidan ante cambios de entradas mediante un nuevo intento.
6. Registrar la decisión real de aceptación tras integración y revisión. Una devolución cierra el intento. Abrir otro en el siguiente intento. Un veredicto sobre un agente no sustituye la aceptación de una tarea.
7. Analizar el registro auxiliar junto a una sola base. Archivar el agregado solo después de comprobar el informe. No sumar cortes acumulativos de la misma fuente.

## Contrato de integración

El ejemplo ejecutable está en `audit/trace_demo.py`. Se admite un evento JSON por línea o el diario SQLite privado de `audit.record`. En modo SQLite nativo solo se emiten attempt, link, check y decision. En modo independiente, el adaptador del proveedor aporta también run, request y quality. Los ID de petición son únicos en el origen. Solo se admiten metadatos de la lista cerrada de audit.trace. No introducir comandos, prompts, mensajes, rutas ni códigos de acceso en los identificadores. En cada proyecto se utiliza un diario diferente.

### Secuencia de referencia

Ejecutar desde AgentForge, únicamente en el piloto autorizado. La primera línea de begin devuelve el identificador del intento. El commit se obtiene del repositorio de prueba, sin cambiar de rama. Los valores temporales de los controles deben proceder del verificador. Sustituir las variables por valores contrastados del piloto.

```powershell
$base = git -C $worktree rev-parse HEAD
$intento = python -m audit.record piloto begin lexvox $spec $tarea $base 1 unit integration
python -m audit.record piloto link $intento $runId
python -m audit.record piloto check $intento unit $inicioUnit $finUnit $resultadoUnit --id $idUnit
python -m audit.record piloto check $intento integration $inicioInt $finInt $resultadoInt --id $idInt
python -m audit.record piloto close $intento $decision
$diario = python -m audit.record piloto path
python -m audit.trace $diario --db $baseTemporal
```

Resultados válidos de controles `pass`, `fail`, `unknown`. Decisión `aceptado`, `devuelto` o `rechazado`. El emisor admite escrituras concurrentes en SQLite y deduplica un mismo ID con el mismo contenido. No repetir begin ni close como mecanismo de reintento. Los enlaces se resuelven al analizar. Si un registro está llegando tarde, volver a leer cuando haya terminado de escribirse. No cambiar una identidad para disimular un conflicto.

## Criterios de avance

Exigir coincidencia de las peticiones y categorías de tokens con el registrador, una sola asignación por ejecución, identificación del trabajo compartido y cero modificaciones introducidas por el lector en la fuente. Confirmar que retirar el diario no afecta al desarrollo. Si hay una discrepancia detener la integración y conservar la evidencia privada. No inferir el número óptimo de agentes con una sola tarea.

## Reversión

Desactivar las llamadas al emisor. Retirar únicamente las instrucciones añadidas al worktree de prueba. El registro auxiliar reside en `%LOCALAPPDATA%\AgentForge\traces`. Conservarlo para auditoría o retirarlo tras cerrar los procesos. No restaurar la base del proyecto ni borrar su histórico. El parámetro opcional --archive crea un corte separado en la memoria local. Omitirlo en la prueba de reversión. No modificar bibliotecas originales, instalar hooks globales ni activar automatizaciones.
