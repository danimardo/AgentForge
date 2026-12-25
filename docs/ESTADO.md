# Estado y decisiones de AgentForge

25 de diciembre de 2026 · Panel 2.6.1. [Progreso común](../specs/026-progreso/spec.md) para todos los proyectos Spec Kit, sin depender de `progreso.ps1`. La cifra sale de la carpeta principal, o de su rama remota si solo va por detrás, y las copias se muestran aparte. La versión 2.6.0 contaba de menos en LexVox. Sustituye la vista combinada, que podía quedar bloqueada sin lectura válida. Contrastado en lectura con Scriba y LexVox. Pendiente confirmar la 2.6.1 en una sesión real.

24 de diciembre de 2026 · Panel 2.5.1. Último recuento combinado válido por proyecto ante fallos de lectura. La vista local se elige manualmente en proyectos compatibles. Ver [manual](../MANUAL.md).

23 de diciembre de 2026 · [Centro de modelos y vigilancia local](politicas/README.md). Inventario diario, pausa y resumen semanal. Los controles de cuota y pilotos se prueban en aislamiento. Las llamadas experimentales a modelos siguen bloqueadas.

22 de diciembre de 2026 · [Matriz de selección candidata](politicas/MATRIZ.md) y [simulador local](politicas/README.md). El 23 de diciembre se aprobó la matriz para experimentación y se verificó la simulación de reversión. Sin despliegues ni gasto experimental.

19 de diciembre de 2026 · [Comparador de modelos](MODELOS.md) en observación. Verificados el archivo privado de dos intentos aislados y el selector de prioridades con datos simulados. Falta evidencia de entregas comparables en producción. La clasificación sugerida por palabras clave requiere revisión. La carga del equipo y el orden de los ensayos pueden sesgar los resultados.

[Contexto por función](CONTEXTO.md) en observación. Probados alias, rangos, retención, recuperación tras bloqueo de escritura y vista con datos simulados. Falta contrastar tamaños en uso real y validar calidad antes de aplicar cambios a los encargos.

El [diagnóstico periódico](DIAGNOSTICO.md) está disponible en el observador local. El registro opcional de intentos se ha probado en un proyecto aislado. Ya existe un instalador reversible para guardias compatibles. Queda medir el coste en ejecuciones reales.

19 de diciembre de 2026 · Panel local 2.5.0 en pruebas · [Especificación 001](../specs/001-linea-base/spec.md) · [Tareas](../specs/001-linea-base/tasks.md)

El dashboard incorpora preferencias persistentes de modo, arranque por usuario, prioridades temporales o permanentes, exploración periódica configurable y alertas locales. El modo inicial en una instalación nueva es observación. La regulación y las esperas dependen de procesos y coordinadores compatibles; no garantizan capacidad reservada.

## Registro multiproyecto

[010](../specs/010-servicio/plan.md) incorpora registro compartido por raíz, inventario bajo demanda, exclusiones y agrupación de eventos nuevos. Se comprobó el dashboard con dos raíces distintas y se probaron altas concurrentes en una base aislada. Quedan fuera de esta entrega la cola común de compilaciones y los adaptadores para arneses que no generan el CSV de Cargo.

## Piloto de rendimiento

[Programa y decisiones](PROGRAMA.md) · [Tareas de la fase de observación](../specs/009-recursos/tasks.md). Pruebas iniciales de la vista web en Edge, validación del plugin y pruebas Python con datos sintéticos. Queda por contrastar el vínculo entre carga, errores de Playwright y ahorro efectivo. Los datos del piloto permanecen fuera del repositorio. La siguiente sección recoge el estado anterior.

## Al retomar

La [integración aislada](../integrations/lexvox/README.md) ya está preparada en un worktree con HEAD separado. La raíz principal tiene activado el [observador local](../integrations/lexvox/OBSERVACION.md). Los vínculos explícitos del ensayo siguen separados. Pasaron 32 pruebas Python con ambos ensayos opcionales y 41 pruebas seleccionadas del arnés antes y después. Se midieron enlaces nuevos y reintentos por separado. El primer corte con ejecuciones reales confirmó los recuentos y dejó abierta la atribución por tarea. La evidencia identificable se mantiene en la memoria privada. Las bibliotecas de prompts permanecen fuera del despliegue.

La [instrumentación 006](../specs/006-trazabilidad/piloto.md) pasó el ensayo con registradores copiados en un entorno temporal, una petición sintética y repetición de ingestión y veredicto. Se simuló el lector de transcripciones, sin tráfico de IA. El lector comprobó identidad de los bytes de la base temporal antes y después y la retirada del diario. La fuente real se consultó en modo de solo lectura. Pendiente comprobar la asociación de delegaciones con actividad real. Ejecutar `python -m unittest discover -s tests` con AF_HARNESS_TEST apuntando al directorio scripts/arnes para incluir la prueba opcional de compatibilidad. Verificar el origen del código antes de ejecutar la prueba opcional.

La especificación 005 amplía la interfaz con una memoria independiente. La auditoría encontró metadatos de aceptación insuficientes para atribuir ahorros. El piloto conserva observaciones privadas y una hipótesis sobre esperas de Cargo. El siguiente paso experimental requiere elegir tareas equivalentes, presupuesto y autorización. No hay conclusión validada sobre un número óptimo de agentes.

La vigilancia contrasta publicaciones y mantiene ETag bajo demanda. El análisis semántico de compatibilidad requiere revisión humana. Los adaptadores son optativos, sin despliegue global ni cambios de proyectos. El lector de Codex consulta instrucciones y no mide peticiones. El índice de fichas se reconstruye al consultar. El procesado retrospectivo local hace un barrido completo y deduplica al guardar. No hay atribución automática de coordinación ni ahorro neto demostrado.

La línea base se ha ejecutado sobre las fuentes locales y sobre una muestra de prueba. Consultar MANUAL.md. Los informes privados no se sincronizan. No instalar nada en las aplicaciones existentes. El propietario aprobó la hoja de ruta y la investigación inicial. La decisión 004 autoriza el historial local, los informes bajo demanda y las herramientas supervisadas.

**Próximo paso:** revisar el [diseño propuesto](ARQUITECTURA.md). El [panel](../specs/002-panel/spec.md) está instalado para el usuario local. La versión 2.0.0 está habilitada en la instalación convencional y en los seis perfiles CCAM. Se validaron 19 escenarios del complemento y 32 pruebas Python con la prueba de compatibilidad. Comprobar el comportamiento de ventanas estrechas y eventos de autorización sin intervenir en decisiones. Completar la comparación semántica de la biblioteca antes de generar paquetes.

## Decisiones de la entrevista

| Decisiones | Alcance acordado |
|---|---|
| 1–5 | Medición pasiva, piloto con presupuesto separado, equilibrio adaptativo, aprendizaje global etiquetado, almacenamiento local y OpenObserve, detalle permanente y diagnóstico forense bajo demanda |
| 6–9 | Solo Claude Code. Autonomía operativa supervisada. Compartir referencias y limitar contexto por encargo. Agrupar tareas y permitir plazas libres |
| 10–12 | Verificar por riesgo e impacto. Continuar trabajo independiente. Invalidar entradas cambiadas. Recuperación escalonada y medida |
| 13–14 | Pruebas sin foco cuando sean fiables. Agrupar las visibles. Inactividad orientativa de 10 minutos, sesión interactiva apta y pausa segura al regresar |
| 15–17 | Vigilancia tecnológica por fuente y versión. Caché compartida, comparación reversible y aprobación de sustituciones |
| 18–24 | Manuales opcionales multiformato. Vídeo por escenas y pistas. Voz profesional externa. Detección continua y regeneración exclusivamente bajo demanda. Medios externos y originales protegidos |
| 25–30 | Fuente maestra modular, contexto progresivo y tres paquetes autónomos. Distribución híbrida, herramientas versionadas y migraciones simulables y reversibles. Repositorio independiente |
| 31–35 | Adopción progresiva con Spec Kit. Hitos de supervisión, interfaz gráfica futura y panel de terminal. Nombre interno AgentForge |
| 36–42 | Panel de lectura primero. Controles progresivos, presentación adaptable, avisos escalonados, progreso multidimensional, detección de anomalías y camino crítico |
| 43–44 | La decisión posterior 004 autoriza cuotas CCAM locales. Persistencia por proyecto, especificación e intento, reconciliada con Git y evidencias |
| 47 | Claude Code como entrada habitual, PowerShell para automatizar y prompts manuales disponibles. Primer lector local de casillas, sin instalación global |
| 45–46 | Revisión crítica y hoja de ruta revisada. Investigación de referencia antes de cualquier intervención |

## Integración local aprobada (48–52)

Plugin de usuario, detección por raíz, preferencia local y visualización inicial sin migrar proyectos. El catálogo local apunta al repositorio de AgentForge. Los niveles avanzados, la telemetría compartida y las migraciones permanecen pendientes.

## Supervisión del equipo (53–66)

Consulta el [alcance comprobado y pendiente](../specs/003-supervision/spec.md). Se verificó el arranque real en LexVox. Los datos de agentes concurrentes se probaron con eventos simulados. Falta validar dos sesiones independientes de CCAM que acepten compartir sus señales y medir sobrecarga.

## Autocompletado 0.3.1

Comprobado en una terminal de Claude Code con LexVox. La pista enumera las cuatro opciones y las sugerencias se filtran al escribir. Se comprobó completar config con flecha abajo y Tab sin enviarlo.

## Riesgos abiertos

- La telemetría histórica no vincula de forma fiable los resultados a tareas y commits. No existe aún una estimación defendible de ahorro.
- La instalación inicial de Spec Kit fue 1.4.9.dev0. Validar sus diferencias frente a la estable antes de proponer una actualización. PowerShell 7 es la referencia prevista.
- La presencia de API de Mods no acredita la disponibilidad de todas las señales en el equipo. Falta el ensayo visual.
- El inventario es mecánico. Faltan validación funcional, revisión por tecnología y pruebas de migración antes de publicar paquetes.
- AgentForge es el nombre interno. Examinar posibles colisiones antes de distribuir un paquete a terceros.

## Entrega 1 · Cuotas interactivas de CCAM

Abre `/agentforge quotas` o pulsa Cuotas. Pulsa una cuenta para ver el consumo, las ventanas por modelo y los reinicios locales. ★ señala el perfil CCAM activo. Orden alterna seis criterios y se guarda por proyecto. Combinado utiliza el mayor consumo de ambas ventanas. El guion indica dato ausente. Actualizar reintenta la consulta. Renovar pide confirmación durante 30 segundos y afecta a todas las sesiones compatibles con `ccam usage --refresh`. Requiere Python 3.11+ y CCAM en PATH. Nunca cambia de perfil.

## Entrega 2 · Historial y muestreo compartido

Desde F:\Apps\AgentForge ejecuta `python -I plugin/monitor.py settings` para ver los valores. Añade `days 30` para la retención, `visible 60`, `active 300` o `idle 900` para los segundos de cada estado. `days 0` suspende el histórico y purga las muestras. `clear` borra el historial compartido, que volverá a crecer si sigue activo. Cierra las sesiones antes de borrar. La caché operativa es independiente. Los datos se guardan en `%LOCALAPPDATA%\AgentForge\monitor.sqlite`. El panel consulta tras el arranque y deja de programar consultas al cerrar Claude. No hay servicio residente.

## Entrega 3 · Estadísticas e informes locales

`/agentforge stats` resume siete días. `/agentforge report today`, `week` o `month` genera bajo demanda una carpeta en `%LOCALAPPDATA%\AgentForge\reports` con index.html interactivo, CSV y JSON. Sin argumento usa siete días. Abre el HTML en tu navegador y selecciona la cuenta. Las exportaciones conservan nombres reales y debes borrarlas aparte. El ritmo exige diez minutos de la misma ventana con reinicio conocido. No extrapoles a través de un reinicio.

## Entrega 4 · Eficiencia multidimensional

El informe incluye actividad.csv y una tabla interactiva. Agrupa por proyecto, tecnología inferida por archivos raíz, sesión, cuenta, especificación de la rama, índice de fase pendiente, agente, rol, modelo, esfuerzo, paralelismo al finalizar o control. Las etiquetas de fase y simultaneidad son aproximaciones. El tiempo de petición incluye espera. Coordinador incluye implementación y coordinación. Los tokens de caché no demuestran duplicación. Se guardan metadatos cada 30 segundos y al salir normalmente. Un cierre forzado puede perder el último lote. El historial es común al usuario incluso en modo de señales privadas.

## Entrega 5 · Recomendaciones locales con evidencias

Busca al pie del informe las señales por proyecto, tecnología y especificación. `python -I plugin/monitor.py limits` muestra los umbrales. Añade por ejemplo `repeat 5` para fijar cinco controles iguales o `turns 30` para exigir treinta peticiones. `coord` y `cache` son porcentajes. `parallel` divide los grupos de simultaneidad. Controles con igual etiqueta pueden examinar entradas diferentes. Las reglas proponen revisiones y experimentos, nunca eliminan pruebas.

## Entrega 6 · Experimentos supervisados y aislados

En la raíz de AgentForge crea un plan con `python -m audit.lab plan RUTA "objetivo" "criterios de calidad" 3600 100000`. Son segundos y tokens máximos por intento. Guarda el identificador de estudio. Ejecuta `python -m audit.lab prepare ESTUDIO sonnet medium 3 "pruebas por bloques"`. Tras tu autorización crea un worktree separado del mismo commit sin cambios locales. Anota el identificador de ensayo. No lanza modelos ni configura la sesión. Abre esa carpeta y ejecuta el perfil indicado solo si tienes presupuesto. Controla el límite durante el trabajo y detente al alcanzarlo. Registra el tiempo real, tokens comparables, errores, retrabajos, calidad y referencia con `python -m audit.lab record ESTUDIO ENSAYO 1200 80000 2 1 pass "informe A"`. Usa fail o unknown si procede. Repite con otro perfil y usa `python -m audit.lab compare ESTUDIO`. Solo compara resultados declarados dentro del presupuesto con calidad aprobada. No interrumpe procesos externos ni valida por sí mismo la evidencia. Para retirar un entorno limpio usa `git worktree remove RUTA` desde el repositorio de origen. Los metadatos quedan en experiments junto a la base local.

## Entrega 7 · Propuestas supervisadas y reversión

La versión identifica el panel y sus utilidades. Para revisar una recomendación del HTML ejecuta desde la raíz `python -m audit.proposals new RUTA_DATOS_JSON 1 RUTA_PROMPT_MD`. El número empieza en 1. Selecciona un original Markdown de las tres bibliotecas autorizadas. Se prepara un añadido de plantilla y se muestra la diferencia. Revisa si duplica una instrucción existente. Usa `python -m audit.proposals show ID`, `discard ID`, `apply ID` o `revert ID` con el mismo prefijo. Aplicar y revertir exigen confirmación y coincidencia de la versión original. Las versiones completas se guardan en la carpeta privada proposals. Para evaluar, usa `python -m audit.proposals evaluate ID ESTUDIO ENSAYO_ANTES ENSAYO_DESPUÉS` con dos ensayos comparables, uno anterior y otro posterior a la aplicación. Comprueba manualmente qué versión se utilizó. El informe no garantiza causalidad.
