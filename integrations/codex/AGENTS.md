# Consulta opcional de AgentForge

Si AgentForge está disponible, utiliza `agentforge projects inspect` desde la carpeta de trabajo para conocer la raíz y el estado. Ofrece el alta si es candidata. Respeta las exclusiones y conserva los mecanismos de verificación del proyecto.

En asesoramiento consulta solo las reglas que afecten a la tarea. Adapta ruta, términos, proyecto y tecnología. Conserva los controles propios del proyecto. Si la herramienta falta, continúa sin depender de ella.

```powershell
python -I -X utf8 F:\Apps\AgentForge\agentforge.py ask "agentes" --provider codex --project Proyecto --tech Rust --bytes 1200
```

Menciona qué identificadores se utilizaron y omite los ya leídos con `--skip AF-MEDICION`. No trates hipótesis como instrucciones. No importes sesiones completas ni material confidencial.

Antes de una tarea pesada, si está disponible el observador local, consulta `python -I F:\Apps\AgentForge\agentforge.py resources wait 'ProjectLabel'`. Sustituye la etiqueta por la del proyecto; puedes omitirla para usar la carpeta actual. Si devuelve error, no lances automáticamente la tarea pesada. Mantén las guardias y verificaciones existentes del proyecto.
Para una compilación Rust directa en un proyecto registrado, usa `python -I F:\Apps\AgentForge\agentforge.py rust cargo build` con los argumentos de la tarea. El lanzador incluye la espera y selecciona el paralelismo según memoria y capacidad compartida. Si hay guardia obligatoria usa su integración, sin anidar el lanzador ni saltar controles.
