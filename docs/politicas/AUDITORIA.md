# Auditoría de políticas y evidencia

22 de diciembre de 2026. Inspección documental de solo lectura de seis raíces. No se consultaron archivos `.env`, historiales privados ni contenido de usuarios. Las reglas de proyecto son independientes y no demuestran disponibilidad real de proveedores o cuotas.

## Hallazgos por proyecto

| Proyecto | Evidencia y límites observados |
|---|---|
| AgentForge | `CLAUDE.md`, `.specify/memory/constitution.md`, `docs/ESTADO.md`, `audit/models.py`: observación local, adaptadores explícitos, exportación desactivada. Nuevas políticas y experimentos requieren autorización. La comparación exige tareas, base, calidad y controles equivalentes, con una única diferencia de configuración. No hay ahorro validado en producción. |
| LexVox | `CLAUDE.md`, `docs/arnes/regla-de-modelos.md`: Sonnet coordina. Haiku high implementa tareas pequeñas de contrato cerrado. Sonnet medium cubre integración y ámbitos ambiguos. Opus revisa zonas críticas y cierres. Se exige modelo y esfuerzo explícitos. Hay una excepción de escalado documentada para Opus tras fallos. |
| Diagramas | `CLAUDE.md`, `AGENTS.md`, `docs/governance/agent-orchestration.md`: escritores aislados, integración por coordinador, sin delegación anidada y una validación pesada simultánea. No se verificó aquí una equivalencia completa entre proveedores. |
| RealTime-Translate | `CLAUDE.md`, `AGENTS.md`: Sonnet coordina, Haiku ejecuta tareas cerradas y Opus revisa lo crítico. Hasta cuatro escritores y dos lectores. Codex está limitado a lectura y propuestas. Agy tiene encargos acotados, sin revisión ni integración. GLM figura retirado. |
| Documentalia | `CLAUDE.md`, `AGENTS.md`, `docs/arnes/modelos/politica.md`, `docs/equivalencias-modelos.md`: modelo y esfuerzo explícitos, hasta cuatro escritores y dos lectores. Agy no debe lanzarse antes de adaptar el lanzador a Go. Gobierno y controles requieren autorización humana. |
| license-server | `CLAUDE.md`, `AGENTS.md`, `docs/agentes/matriz-cli.md`: Sonnet coordina, Haiku high se limita a contratos cerrados y Opus revisa lo crítico. Revisión de seguridad humana. Modelo y esfuerzo explícitos, worktrees fijos y una validación pesada simultánea. |

## Disponibilidad, históricos y comparabilidad

Las seis raíces estaban accesibles y sus instrucciones principales pudieron leerse: 6/6. Esto mide acceso a archivos, no disponibilidad de modelos, capacidad, cuotas ni funcionalidad de arneses. Los nombres de modelos son políticas documentadas, no garantía de equivalencia entre CLI o proveedores.

### Corte local del 22 de diciembre de 2026

Consulta agregada de solo lectura a las 16:51, hora de Madrid. En los 30 días anteriores, monitor.sqlite registró 7.174 turnos en Diagramas, 4.586 en Documentalia, 20.192 en LexVox, 2.543 en RealTime-Translate y 1.192 en license-server. No había turnos identificados de AgentForge. Un turno puede ser solo una parte de un intento.

En todo el histórico de resources.sqlite, Documentalia tenía 11 verificaciones con 4 salidas distintas de cero y LexVox 1.297 con 370. Una salida de proceso por sí sola no determina la calidad de una entrega ni permite atribuir errores al modelo.

En knowledge.sqlite había cero cierres trace/v1. Para los seis proyectos hay cero pares comparables. Falta registrar tareas equivalentes hasta su aceptación, con base, perfil, controles, calidad y coste de revisión. No es posible cuantificar ahorro. El panel calcula los últimos 30 días en cada consulta y distingue un archivo inaccesible de un recuento cero.
