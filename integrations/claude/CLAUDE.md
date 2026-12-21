# Consulta opcional de AgentForge

Respeta siempre los controles del proyecto. Si el usuario activa asesoramiento, antes de planificar, delegar o verificar consulta solo la parte pertinente de la biblioteca. Sustituye la ruta, el proyecto, la fase y el término según corresponda.

```powershell
python -I -X utf8 F:\Apps\AgentForge\agentforge.py ask "pruebas" --project Proyecto --provider claude --phase implement --bytes 1200
```

Conserva los identificadores aplicados. En las siguientes consultas omite los ya recibidos con `--skip AF-CALIDAD`. No propagues el historial completo al delegar. Si no está instalado, continúa con el arnés del proyecto. Las hipótesis de investigación no autorizan cambios.

Antes de una tarea pesada, si está disponible el observador local, consulta `python -I F:\Apps\AgentForge\agentforge.py resources wait 'ProjectLabel'`. Sustituye la etiqueta por la del proyecto; puedes omitirla para usar la carpeta actual. Si devuelve error, no lances automáticamente la tarea pesada. Mantén las guardias y verificaciones existentes del proyecto.
Para una compilación Rust directa en un proyecto registrado, usa `python -I F:\Apps\AgentForge\agentforge.py rust cargo build` con los argumentos de la tarea. El lanzador incluye la espera y selecciona el paralelismo según memoria y capacidad compartida. Si hay guardia obligatoria usa su integración, sin anidar el lanzador ni saltar controles.
