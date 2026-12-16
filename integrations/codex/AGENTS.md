# Consulta opcional de AgentForge

En asesoramiento consulta solo las reglas que afecten a la tarea. Adapta ruta, términos, proyecto y tecnología. Conserva los controles propios del proyecto. Si la herramienta falta, continúa sin depender de ella.

```powershell
python -I -X utf8 F:\Apps\AgentForge\agentforge.py ask "agentes" --provider codex --project Proyecto --tech Rust --bytes 1200
```

Menciona qué identificadores se utilizaron y omite los ya leídos con `--skip AF-MEDICION`. No trates hipótesis como instrucciones. No importes sesiones completas ni material confidencial.
