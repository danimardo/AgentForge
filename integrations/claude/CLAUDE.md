# Consulta opcional de AgentForge

Respeta siempre los controles del proyecto. Si el usuario activa asesoramiento, antes de planificar, delegar o verificar consulta solo la parte pertinente de la biblioteca. Sustituye la ruta, el proyecto, la fase y el término según corresponda.

```powershell
python -I -X utf8 F:\Apps\AgentForge\agentforge.py ask "pruebas" --project Proyecto --provider claude --phase implement --bytes 1200
```

Conserva los identificadores aplicados. En las siguientes consultas omite los ya recibidos con `--skip AF-CALIDAD`. No propagues el historial completo al delegar. Si no está instalado, continúa con el arnés del proyecto. Las hipótesis de investigación no autorizan cambios.
