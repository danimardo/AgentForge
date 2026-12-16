# AgentForge

**Herramientas para medir y mejorar el desarrollo con GitHub Spec Kit y Claude Code.**

AgentForge nace de una pregunta práctica. Si delegamos una funcionalidad en varios agentes, ¿terminamos antes con la misma calidad? Para responder hay que conocer el tiempo hasta aceptar el trabajo, cuánto contexto se reutiliza, qué se repite y cuánto cuesta integrar, revisar y corregir el resultado.

La primera entrega permite auditar registros existentes y localizar reglas repetidas en una biblioteca de prompts. El objetivo a largo plazo es convertir esas mediciones en decisiones operativas reversibles para proyectos Tauri y Capacitor, SvelteKit y Wails.

[Manual paso a paso](MANUAL.md) · [Estado y decisiones](docs/ESTADO.md) · [Diseño propuesto](docs/ARQUITECTURA.md) · [Especificación 001](specs/001-linea-base/spec.md) · [Tareas](specs/001-linea-base/tasks.md)

## Trazabilidad de una tarea

Prueba `python -m audit.trace_demo` para ver cómo se enlazan delegaciones, peticiones, controles y aceptación en un entorno temporal. El [contrato común](specs/006-trazabilidad/spec.md) admite un origen independiente o una base compatible de solo lectura. La [propuesta de integración](specs/006-trazabilidad/piloto.md) está pendiente de autorización para el primer proyecto. Este módulo no requiere actualizar el complemento.

## Memoria del desarrollo

El [núcleo de conocimiento](specs/005-conocimiento/spec.md) separa las mediciones de las hipótesis y las instrucciones aprobadas. La consulta normal entrega únicamente reglas aprobadas. Desde esta carpeta puedes probar lo siguiente.

```powershell
python -I -X utf8 agentforge.py ask "agentes" --provider codex
python -I -X utf8 agentforge.py ask "cargo" --tech Rust --phase implement --research
python -I -X utf8 agentforge.py overhead
```

Consulta la sección «Memoria de AgentForge» del [manual](MANUAL.md) para consolidar resultados y revisar hipótesis. [Protocolo comparativo](specs/005-conocimiento/experimento.md) · [Claude Code](integrations/claude/CLAUDE.md) · [Codex](integrations/codex/AGENTS.md). Los datos identificables del piloto se conservan fuera de Git.

## Cuotas, consumo y experimentos

En Claude Code abre **Más → Cuotas** o escribe `/agentforge quotas`. Para priorizar esta vista usa `/agentforge config` y pulsa Acceso hasta que aparezca Cuotas. Las funciones de análisis requieren Python 3.11 o posterior en PATH. Para las cuentas necesitas [CCAM](https://github.com/jhyunwoo/ccam) con soporte para `usage --json`. El panel utiliza la [API de Mods](https://code.claude.com/docs/en/plugins/mods/reference). Se ha probado la integración en Windows.

| Pregunta | Herramienta |
|---|---|
| ¿Qué margen tengo en cada cuenta? | Cuotas, con desglose por modelo cuando esté disponible |
| ¿Qué ha cambiado esta semana? | `/agentforge stats` |
| ¿Dónde se han consumido los tokens? | Eficiencia para la sesión y `/agentforge report week` para el historial |
| ¿Qué convendría revisar? | Evidencias y recomendaciones al final del informe HTML |
| ¿Compensa delegar más? | `python -m audit.lab --help` para ensayos supervisados |
| ¿Cómo revisar una mejora del prompt? | `python -m audit.proposals --help` para comparar, aprobar y revertir |

El historial del usuario de Windows se guarda en `%LOCALAPPDATA%\AgentForge`. Retiene 30 días por defecto, con nombres reales. Las muestras incluyen actividad de los proyectos donde se activa el panel. Las cuotas se consultan mediante CCAM. Informes, ensayos y copias de propuestas permanecen en el equipo hasta que los elimines. Los datos no se envían a un modelo. Consulta el [manual](MANUAL.md) antes de compartir informes. [Alcance aprobado](specs/004-cuotas/spec.md) · [Plan técnico](specs/004-cuotas/plan.md).

## Consultar una aplicación sin migrarla

Desde la raíz de AgentForge, registra el complemento privado una vez por ordenador.

```powershell
claude plugin marketplace add . --scope user
claude plugin install agentforge@agentforge-local --scope user
```

En la carpeta de la aplicación ejecuta `claude`. Si ya tienes sesiones abiertas, escribe `/reload-plugins` dentro de cada una para cargar los cambios. Si el panel no se abre automáticamente escribe `/agentforge`. Usa `/agentforge off` y `/agentforge on` para cambiar la preferencia por raíz. [Manual de uso](MANUAL.md) · [Especificación del panel](specs/002-panel/spec.md).

## Estado del proyecto

| Capacidad | Estado |
|---|---|
| Repositorio Git, integración local de Spec Kit con Claude y PowerShell | Inicializados |
| Auditoría en modo de lectura de un esquema de telemetría existente | Disponible |
| Reconciliación de peticiones con instantáneas de consumo | Disponible |
| Análisis de espera, ejecución y compilación por fase | Disponible |
| Inventario de prompts y biblioteca común con huellas y líneas | Disponible |
| Demostración sintética y pruebas automatizadas | Disponibles |
| Panel de Claude Code 1.0.1 | Disponible para pruebas locales |
| Telemetría centralizada y OpenObserve | En diseño |
| Generador de paquetes, migraciones y optimizador de delegación | Planificados |
| Manuales de aplicaciones y vídeo incremental | Módulo opcional planificado |

El auditor Python es independiente del plugin de Claude Code. Para probar el panel sin sesión ni llamadas al modelo usa `claude plugin test plugin`.

## Inicio rápido

La demostración usa la biblioteca estándar de Python y datos ficticios. Se ha probado en Windows con Python 3.12.3 y PowerShell 7. Para clonar el repositorio privado hace falta GitHub CLI autenticada con acceso a él.

```powershell
gh repo clone danimardo/AgentForge
Set-Location .\AgentForge
python -m audit.demo
Get-Content .\.local\demo\resumen.md
python -m unittest discover -s tests -v
```

Si ya estás en el repositorio, empieza por la tercera línea. El ejemplo funciona sin Claude Code, claves de API, acceso a las aplicaciones de referencia ni conexión a un servicio de métricas.

### Qué demuestra

La demo construye temporalmente una base SQLite con dos solicitudes y dos instantáneas acumuladas. Una indica una petición y la siguiente dos. El informe contrasta el último acumulado con las claves individuales. Sumarlas produciría tres peticiones y distorsionaría la evaluación.

También simula una orden que tarda 90 segundos en obtener capacidad y 30 segundos en ejecutarse. Veinte de esos 30 segundos corresponden a compilación. Reducir el tiempo de prueba no soluciona la cola de 90 segundos. Esta separación es la base de las primeras recomendaciones.

## Auditoría sobre datos locales

El primer adaptador reconoce el formato histórico de LexVox. Para otro proyecto es necesario comprobar el esquema antes de usarlo. El siguiente ejemplo muestra la disposición esperada. Las carpetas de entrada y salida deben estar separadas.

```text
Proyecto/
└── .local/
    ├── telemetria/
    │   ├── modelos.sqlite       Tablas run y request
    │   ├── errores.jsonl        Avisos del colector
    │   └── sombra.jsonl         Decisiones observadas
    ├── verification/
    │   └── modelos.jsonl        Instantáneas por agente y sesión
    └── arnes/
        ├── ejecuciones.csv      Histórico de primera generación
        └── ejecuciones-v2.csv   Fases y mediciones de compilación

Biblioteca/
├── Capacitor-Tauri/Prompts/
├── SvelteKit/Prompts/
├── Wails/prompts/
└── _comun/
```

Desde la raíz, sustituye las rutas de ejemplo por las de tu entorno. El [manual](MANUAL.md) recoge el procedimiento del equipo de referencia.

```powershell
python -m audit.baseline --help
$salida = Join-Path '.local\cortes' (Get-Date -Format 'yyyyMMdd-HHmmss')
python -m audit.baseline --lexvox 'D:\Proyecto' --library 'D:\Biblioteca' --out $salida
```

El auditor genera tres archivos. Si se reutiliza el mismo destino se reemplazan los informes anteriores.

| Archivo | Contenido |
|---|---|
| resumen.md | Tablas de lectura humana, cobertura, advertencias y percentiles |
| baseline.json | Agregados por responsabilidad, ventanas de actividad y estadísticas de comandos |
| inventory.json | Nombre relativo, tamaño, SHA-256 y líneas que coinciden con patrones concretos |

### Cómo interpretar los resultados

1. **Comprueba la cobertura.** Revisa cuántas ejecuciones tienen tarea, padre, versión de partida y resultado. Una petición sin contexto suficiente sigue siendo válida para contar actividad, pero no para atribuir un ahorro a una tarea.
2. **Contrasta las dos fuentes.** La base contiene peticiones individuales. El JSONL registra acumulados. Una discrepancia puede indicar una captura incompleta, un reintento o ventanas diferentes.
3. **Separa consumo y precio.** Entrada nueva, caché leída, caché escrita y salida se registran por separado. El coste real exige evidencia de facturación. No inferimos gasto económico desde un contador agregado.
4. **Distingue cola y ejecución.** Una orden puede estar esperando capacidad, retenida por un bloqueo interno o ejecutando trabajo. El P95 señala la cola larga de la distribución. Una salida distinta de cero durante la fase roja puede ser esperada.
5. **Compara trabajo equivalente.** El solapamiento de transcripciones solo describe intervalos. Para medir ahorro se necesita una referencia secuencial, condiciones comparables y aceptación de calidad equivalente.

La lectura de SQLite se realiza dentro de una transacción de consulta. Los archivos auxiliares se leen de manera independiente. El auditor no detiene los escritores. La coincidencia de patrones del inventario ayuda a encontrar instrucciones candidatas y requiere revisión humana. Se recorren Markdown, PowerShell, shell, JSON, SQL y módulos JavaScript, omitiendo rutas ocultas.

## Estructura del repositorio

| Ruta | Función |
|---|---|
| [audit/baseline.py](audit/baseline.py) | Adaptador de datos, estadísticas e inventario |
| [audit/report.py](audit/report.py) | Presentación del informe en Markdown |
| [audit/demo.py](audit/demo.py) | Generación de datos ficticios y ejecución del recorrido completo |
| [tests](tests) | Pruebas unitarias y de integración |
| [.specify](.specify) | Plantillas, scripts y flujo de trabajo de Spec Kit |
| [.claude/skills](.claude/skills) | Integración de Spec Kit para Claude Code |
| [specs](specs) | Requisitos, criterios de aceptación, planes y tareas |
| [docs](docs) | Decisiones, arquitectura y seguimiento |
| [CLAUDE.md](CLAUDE.md) | Instrucciones breves para retomar una sesión |

## Cómo se desarrollará AgentForge

Se utilizará Spec Kit para definir cada incremento y su aceptación. El repositorio incluye la configuración inicial para Claude Code y PowerShell. No es necesario volver a inicializarlo. Antes de actualizar, consultar las capacidades instaladas con `specify version --json` y contrastarlas con las [versiones oficiales de Spec Kit](https://github.com/github/spec-kit/releases).

### Panel del terminal

La [versión 1.0.1](specs/003-supervision/spec.md) incorpora navegación adaptable, selección de especificaciones, roles, modelo y esfuerzo, controles reconocidos, consumo observado y señales locales optativas. Escribe `/agentforge` sin pulsar Intro para descubrir opciones. Selecciona con las flechas y completa con Tab. Abre `/agentforge config` para cambiar la presentación. El historial de agentes es local a la sesión. La etiqueta de configuración no garantiza el esfuerzo aplicado a cada petición.

Se ha comprobado el arranque en LexVox. Las pruebas del complemento simulan delegaciones y respuestas sin consultar un modelo externo. Sigue pendiente validar la concurrencia entre cuentas en uso real. [API de Mods](https://code.claude.com/docs/en/plugins/mods/overview).

### Optimización de trabajo y verificación

El coordinador podrá agrupar encargos pequeños y reservar capacidad si delegar añade demasiado trabajo. Se estudiarán coste del contexto, revisiones y retrabajo. Las verificaciones lentas podrán agruparse cuando las dependencias y el riesgo lo permitan. Se deberá identificar el código verificado y descartar evidencias obsoletas. Los controles de calidad obligatorios siguen vigentes.

### Biblioteca común y distribución

La fuente maestra prevista reúne políticas y plantillas comunes. Los paquetes generados conservarán las particularidades de las tres tecnologías y podrán utilizarse independientemente. Las migraciones tendrán simulación, comparación y reversión. Las aplicaciones actuales no se han migrado.

### Documentación adaptativa

Cada proyecto podrá activar solo los formatos necesarios. La propuesta relaciona pasos, componentes, requisitos y traducciones con escenas y pistas audiovisuales. Detectar cambios será independiente de regenerar medios. Toda regeneración se solicitará expresamente y los servicios de pago requerirán autorización.

## Hoja de ruta

| Etapa prevista | Criterio de avance |
|---|---|
| 0.1 · Fundamentos | Línea base reproducible, revisión de arquitectura y prueba de viabilidad del panel |
| 0.2 · Observabilidad | Eventos conciliados, estado local, primeras vistas y exportación opcional |
| 0.3 · Prompts | Paquetes generados con equivalencia comprobada y contexto progresivo |
| 0.4 · Eficiencia | Verificación por impacto, trabajo independiente y protección del escritorio |
| 0.5 · Aprendizaje | Recomendaciones observadas y pilotos comparables con presupuesto acordado |
| 0.6 · Mantenimiento | Diagnóstico, vigilancia tecnológica y migración reversible |
| 1.0 · Distribución | Instalación, actualización y recuperación probadas en proyectos de ensayo |

Los hitos no son versiones publicadas. El módulo audiovisual tendrá su propio ensayo de tres escenas antes de extenderse a otros formatos.

## Privacidad y mantenimiento

Los resultados privados viven en `.local/`, `docs/interno/` y `docs/evidencia/`. Git ignora estos directorios, las bases, los registros y los archivos de entorno. No guardes informes en otras carpetas del repositorio sin revisar su contenido. El inventario puede revelar nombres internos aunque no copie el texto de los prompts.

Antes de proponer un cambio, ejecuta las pruebas y la demo, revisa `git diff` y actualiza especificación, estado y manual. Documenta qué se ha medido y qué requiere confirmación. Las políticas permanentes y la sustitución de paquetes necesitan aprobación del propietario.

Repositorio privado de danimardo. AgentForge es el nombre interno del proyecto.
