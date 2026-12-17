# AgentForge 3 · Programa incremental

El panel 2.1 sigue siendo compatible con la observación local. La línea 3 identifica el programa de trabajo. Ninguna regla de producción queda habilitada por el hecho de documentarla.

## Registro de decisiones

| Decisión | Aplicación y prueba necesaria |
|---|---|
| 01 Progresión | Observar, experimentar, validar y solo entonces automatizar con reversión. |
| 02 Equipo | Un coordinador de recursos por máquina, perfiles y prioridades. No suspender aplicaciones ajenas. |
| 03 Experimentos | Alternar cargas comparables, anotar cachés, limitar recursos y presupuesto. |
| 04 Diagnóstico | Conservar el primer resultado y distinguir fallos esperados, funcionales y de infraestructura. |
| 05 Verificación | L0 a L4 por riesgo y coste. Publicar deuda por requisito y revisión del código. |
| 06 Revisiones | R0 a R4 según eficacia. Mantener controles obligatorios, comparar hallazgos posteriores y coste. |
| 07 Equipo de agentes | Comparar el tiempo hasta integración, calidad y consumo por tarea equivalente, incluidos los costes del principal. |
| 08 Contexto | Reutilizar referencias por hash y rol. Invalidar al cambiar fuentes. Distinguir lecturas, duplicación y facturación. |
| 09 Esperas | Modelar dependencias explícitas, notificaciones y camino crítico. Nunca inferir bloqueo de un silencio. |
| 10 Memoria | Conservar ámbito de máquina, herramienta, modelo, versión, tecnología y proyecto. Validar externamente antes de generalizar. |
| 11 Rentabilidad | Medir CPU y memoria del observador, limitar almacenamiento y presupuestos. Restar tiempo y tokens de investigación. |
| 12 Vigilancia | Consultar versiones oficiales, deduplicar novedades, evaluar funciones nativas y preparar propuestas revisables. |
| 13 Manuales | Grafo de requisitos, escenas, locuciones, capturas y versiones. Regeneración opcional, con fuentes editables. |
| 14 Migración | Alta explícita, inventario de solo lectura y validación en copias antes de tocar aplicaciones. |
| 15 Interfaces | CLI, Mod, web local, bandeja y acceso documentado de agentes con datos comunes. |
| 16 Históricos | Separar muestras, agregados y evidencia. Simular limpieza y probar restauración antes de cualquier eliminación. |
| 17 Autonomía | Auditar cada cambio de política, su autorización y reversión. Detención independiente de trabajos en curso. |

## Criterios para el piloto

Comparar el mismo commit, herramientas y selección de pruebas en copias aisladas. Separar cachés frías y calientes. Aleatorizar el orden de las condiciones. Variar una sola dimensión por bloque, incluida concurrencia de compilaciones o cantidad de agentes. Conservar código de salida, duración de pared, tiempo acumulado, repetición, revisión e integración. Detener ante regresión, presupuesto agotado o interferencia con uso interactivo. No promover por diferencias pequeñas sin estimar incertidumbre y revisar los fallos.

Para contrastar saturación en Playwright se necesitan inicio y fin por intento, resultado, categoría y firma del error, versión de código y carga contemporánea. La guardia de Cargo no cubre toda esa información. Una verificación de la guardia es **una orden**, no una suite completa. Evitar extrapolar a proyectos con hardware o dependencias distintas.

## Secuencia de entrega

009 fija la auditoría y prueba en vertical las primeras partes de 010–014. Las demás especificaciones mantienen sus criterios separados. Los módulos de automatización nacen desactivados. La planificación previa no sustituye al registro de evidencia de cada entrega.

- [010-servicio](../specs/010-servicio/spec.md) · Servicio y registro
- [011-muestreo](../specs/011-muestreo/spec.md) · Recursos del equipo
- [012-diagnostico](../specs/012-diagnostico/spec.md) · Fallos y reintentos
- [013-planificador](../specs/013-planificador/spec.md) · Planificación global
- [014-interfaz](../specs/014-interfaz/spec.md) · Dashboard y panel
- [015-experimentos](../specs/015-experimentos/spec.md) · Laboratorio
- [016-agentes](../specs/016-agentes/spec.md) · Coordinación
- [017-contexto](../specs/017-contexto/spec.md) · Contexto común
- [018-revisiones](../specs/018-revisiones/spec.md) · Revisión incremental
- [019-memoria](../specs/019-memoria/spec.md) · Validación cruzada
- [020-vigilancia](../specs/020-vigilancia/spec.md) · Versiones y capacidades
- [021-plantillas](../specs/021-plantillas/spec.md) · Distribución de prompts
- [022-escritorio](../specs/022-escritorio/spec.md) · Bandeja de Windows
- [023-manuales](../specs/023-manuales/spec.md) · Manuales por escenas
- [024-politicas](../specs/024-politicas/spec.md) · Políticas y auditoría
