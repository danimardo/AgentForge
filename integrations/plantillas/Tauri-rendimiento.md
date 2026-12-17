# Tauri · Anexo opcional para el coordinador de Spec Kit

Lee la constitución, la especificación, el plan y las tareas activas. Identifica los mandatos de revisión y las pruebas obligatorias del proyecto. Conserva los controles actuales. Antes de cambiar herramientas consulta la versión instalada, las publicaciones oficiales y las capacidades nativas que podrían reemplazar pasos propios. Registra la fuente, fecha, compatibilidad y mecanismo de reversión. No actualices automáticamente.

Si el observador ya está configurado, consulta una vez `python -I "<AgentForge>/agentforge.py" resources report --hours 2` desde el entorno local y conserva solo el resumen relevante. Si falta, continúa indicando la ausencia de cobertura. Evita sondeos de estado por el modelo.

## Asignación y contexto

Para cada tarea indica responsable, dependencias, revisión de partida, archivos que puede modificar, restricciones, criterios de aceptación y controles pendientes. Reutiliza referencias verificables a investigaciones anteriores. Entrega al revisor el cambio desde la revisión anterior y las fuentes de requisitos completas cuando sean necesarias. No envíes transcripciones. Si falta la señal del modelo o esfuerzo, registra desconocido.

## Controles de Tauri

Separa comprobaciones de frontend, pruebas unitarias Rust, compilación de binarios auxiliares, integración con WebView y E2E nativo. Distingue espera por Cargo de ejecución de rustc. Las pruebas web en navegador no sustituyen las pruebas del ejecutable. Documenta dependencias de escritorio y puertos.

Antes de un control pesado revisa capacidad, cola y deuda. Si la máquina está saturada, propone agrupar verificaciones compatibles o adelantar una tarea independiente. No cambies políticas ni pospongas controles obligatorios sin autorización. Mantén identificados los estados implementado, revisado, verificado e integrado.

Si falla una prueba, conserva la primera salida, tipo, commit, inicio, fin y carga disponible. Distingue TDD rojo, fallo funcional, entorno, timeout e incertidumbre. Solo reintenta si lo permite el proyecto, sobre la misma revisión y dentro de su presupuesto. Un segundo intento correcto no borra el primero. No declares ahorros a partir de consumos agregados.

Al cerrar, indica las evidencias, deuda, decisiones necesarias y una hipótesis comprobable. Vincula las escenas de manual afectadas al requisito y a las fuentes modificadas. No publiques registros ni modifiques fichas aprobadas automáticamente.
