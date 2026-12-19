<p align="center">
  <img src="docs/figuras/portada.svg" alt="AgentForge · Tiempo, tokens y calidad en el desarrollo asistido con Spec Kit" width="100%">
</p>

<p align="center">
  <strong>Panel 2.5.0</strong>　·　Python 3.11+　·　Claude Code　·　Memoria local　·　Windows
</p>

<p align="center">
  <a href="MANUAL.md">Manual</a>　 /　 <a href="docs/ARQUITECTURA.md">Arquitectura</a>　 /　 <a href="specs/006-trazabilidad/piloto.md">Piloto</a>　 /　 <a href="docs/ESTADO.md">Estado</a>
</p>

# AgentForge

**¿Terminan antes tres agentes que uno cuando también contamos las revisiones y las correcciones?** AgentForge reúne peticiones, tiempos y controles de calidad para evaluar esa pregunta en proyectos con GitHub Spec Kit. Las conclusiones reutilizables se guardan en una biblioteca de conocimiento versionada.

## Un registro para varios proyectos

Desde la raíz de AgentForge ejecuta `.\tools\Install-AgentForgeCli.ps1` una vez en Windows. En cada proyecto usa `agentforge init` o pulsa **Registrar este proyecto** en Recursos. Revisa las raíces con `agentforge projects list`. Los worktrees enlazados comparten el registro. [Explorar carpetas, configurar eventos y revertir el alta](MANUAL.md#varios-proyectos-en-el-mismo-ordenador).

## ¿Compensa usar varios agentes?

El [comparador de modelos y esfuerzo](docs/MODELOS.md) permite priorizar calidad, velocidad o ahorro de tokens. Sus recomendaciones son informativas y requieren entregas comparables.

El complemento incluye un [diagnóstico de lecturas compartidas y mensajes](docs/CONTEXTO.md) con propuestas de contexto por función.

Consulta [Equipo en el panel local](http://127.0.0.1:18743/) y la [guía de comparación](docs/DIAGNOSTICO.md#equipo-y-paralelismo). El monitor separa tokens por función y concurrencia. Las estimaciones de tiempo requieren entregas aceptadas con trazas comparables.

## ¿La máquina está saturada?

Consulta el [diagnóstico periódico por proyecto](docs/DIAGNOSTICO.md) para distinguir esperas, fallos y carga de CPU. El [piloto de Playwright](docs/DIAGNOSTICO.md#avisos-de-selección) avisa de selecciones amplias sin retirar pruebas. AgentForge conserva las observaciones de Playwright en privado y permite comparar periodos.

El [observador opcional](MANUAL.md#rendimiento-del-equipo-y-esperas) registra carga global, procesos Rust y esperas de la guardia de Cargo. Abre **Recursos** en el panel o consulta el dashboard en tu equipo para comparar fallos por carga y revisar los tokens registrados. El dashboard incorpora resumen ordenable, prioridades por proyecto, exploración configurable y arranque con Windows por usuario. El modo elegido persiste; una instalación nueva empieza en observación. Las esperas son cooperativas y no reservan capacidad.

```mermaid
flowchart LR
  A[CPU y memoria] --> D[(SQLite local)]
  B[Historial de Cargo] --> D
  D --> C[Panel Recursos]
  D --> E[Dashboard]
  F[Peticiones observadas] --> E
```

[Simulador y manuales por escenas](docs/ENSAYOS.md) · [Programa de evolución y decisiones](docs/PROGRAMA.md) · [Especificación del piloto](specs/009-recursos/spec.md)

## El panel de un vistazo

El [avance de hoy](MANUAL.md#tareas-hechas-hoy) comparte línea con el total y los pendientes. El tramo cian muestra las nuevas marcas. El signo ≈ señala una estimación.

En proyectos con `progreso.ps1` compatible, [alterna el recuento del script y la carpeta abierta](MANUAL.md#por-qué-hay-varios-recuentos-en-lexvox). En Tareas puedes consultar de qué copia procede cada cifra y comparar el avance con la referencia local de origin/main.

La cabecera distribuye los accesos en varias filas. La pestaña activa se distingue por su marca y subrayado. En **Ajustes** puedes guardar tu diseño o cambiar a alto contraste y monocromo.

```mermaid
flowchart LR
  A["Spec Kit · tasks.md"] --> B["Tareas · 75 de 240"]
  C["Peticiones de Claude"] --> D["Eficiencia · contexto y tokens"]
  E["Lecturas de CCAM"] --> F["Estadísticas · ritmo de cuota"]
  B --> G["General y vistas de detalle"]
  D --> G
  F --> G
  classDef work fill:#164e63,color:#fff,stroke:#22d3ee
  classDef data fill:#4c1d95,color:#fff,stroke:#c4b5fd
  classDef result fill:#065f46,color:#fff,stroke:#34d399
  class A,C,E work
  class B,D,F data
  class G result
```

Ejemplo ilustrativo. El porcentaje de tareas mide casillas marcadas. El contexto mide ocupación. La cuota corresponde a la cuenta completa. Para comparar equipos hay que contrastar trabajos equivalentes, tiempo transcurrido, tokens y calidad.

| Quiero… | Por dónde empezar |
|---|---|
| Ver qué ocurre en mi proyecto | Escribe `/agentforge` en Claude Code. |
| Ver las cuotas de mis cuentas | Abre `/agentforge quotas` con CCAM. |
| Entender el consumo de los agentes | Genera `/agentforge report week` y agrupa por rol o sesión. |
| Consultar lo que hemos aprendido | Prueba `python -m audit.knowledge ask agentes`. |
| Probar el sistema sin usar IA | Ejecuta `python -m audit.trace_demo` desde la raíz de este repositorio. |

## De una tarea a una decisión

```mermaid
flowchart LR
  A["Tarea de Spec Kit"] --> B["Implementación"]
  B --> C["Pruebas y revisión"]
  C --> D{"¿Aceptada?"}
  D -->|Devolución| B
  D -->|Sí| E["Tiempo y tokens"]
  E --> F["Evidencia local"]
  F --> G["Hipótesis"]
  G --> H["Ensayo y aprobación"]
  H -.-> A
  classDef task fill:#153249,color:#effaff,stroke:#83baff
  classDef learn fill:#103c3b,color:#effffb,stroke:#62dbc6
  classDef gate fill:#362957,color:#f4efff,stroke:#b09bfb
  class A,B,C task
  class D,H gate
  class E,F,G learn
```

El **panel lateral** es un **mod** incluido en el **plugin AgentForge**. El plugin se instala y actualiza como una unidad. El mod dibuja el panel y procesa eventos. La *skill* `/agentforge:status` sirve para una consulta puntual. El auditor, el registro de intentos y la biblioteca de conocimiento también se pueden usar desde PowerShell.

## Trazabilidad de una tarea

![Dos controles de dos segundos se solapan durante un segundo, con tres segundos de reloj y cuatro acumulados](docs/figuras/solapamiento.svg)

En la [demostración](audit/trace_demo.py), una tarea tarda nueve segundos desde el inicio hasta la aceptación. Sus dos controles ocupan tres de esos segundos. Cada evento se envía dos veces para comprobar que la repetición no duplica el consumo.

## Piloto de integración en LexVox

**Estado actual · probado en un worktree aislado.** El adaptador enlaza la ejecución de un agente con su intento de tarea. Se probaron el lector real de transcripciones y los registradores del arnés con datos de prueba. La raíz de LexVox ya tiene [observación pasiva](integrations/lexvox/OBSERVACION.md). El enlace explícito de intentos sigue aislado.

![Mediana de 8,55 milisegundos y percentil 95 de 9,92 milisegundos para 100 enlaces nuevos](docs/figuras/latencia.svg)

| Qué se comprobó | Resultado |
|---|---|
| Repetición del evento | Una ejecución, tres peticiones únicas y un veredicto. |
| Desglose de caché incompleto | La tarea conserva su aceptación y el informe avisa de la medición incompleta. |
| Base auxiliar bloqueada | El registrador original conserva su resultado. |
| Retirada del adaptador | El worktree vuelve a su estado limpio. |

El gráfico corresponde a una ejecución local con datos sintéticos. La carga del equipo, el disco y la concurrencia afectan al resultado. Determinar si el paralelismo compensa exige comparar tareas equivalentes hasta su aceptación.

[Protocolo y resultados](integrations/lexvox/README.md) · [Contrato común](specs/006-trazabilidad/spec.md) · [Plan de integración](specs/006-trazabilidad/piloto.md)

## Memoria del desarrollo

El [núcleo de conocimiento](specs/005-conocimiento/spec.md) separa las mediciones de las hipótesis y las instrucciones aprobadas. La consulta normal entrega únicamente reglas aprobadas. Desde esta carpeta puedes probar lo siguiente.

```powershell
python -I -X utf8 agentforge.py ask "agentes" --provider codex
python -I -X utf8 agentforge.py ask "cargo" --tech Rust --phase implement --research
python -I -X utf8 agentforge.py overhead
```

Consulta la sección «Memoria de AgentForge» del [manual](MANUAL.md) para consolidar resultados y revisar hipótesis. [Protocolo comparativo](specs/005-conocimiento/experimento.md) · [Claude Code](integrations/claude/CLAUDE.md) · [Codex](integrations/codex/AGENTS.md). Los datos identificables del piloto se conservan fuera de Git.

## Cuotas, consumo y experimentos

Cada cuenta con datos muestra dos barras de consumo. Las de cinco horas y semana se ven incluso al plegar los detalles. Los nombres, los porcentajes y el estado de conexión siguen legibles sin color. Ejemplo ilustrativo para una terminal de 42 columnas.

```text
★ Cuenta activa
5h ████▏░░░░░░  38%  Sem █▍░░░░░░░░░  12%
+ Cuenta secundaria
5h ░░░░░░░░░░░   0%  Sem ███████████ 100%
+ Otra cuenta · Sin sesión
```


En Claude Code abre **Cuotas** o escribe `/agentforge quotas`. Para priorizar esta vista usa `/agentforge config` y pulsa Acceso hasta que aparezca Cuotas. Las funciones de análisis requieren Python 3.11 o posterior en PATH. Para las cuentas necesitas [CCAM](https://github.com/jhyunwoo/ccam) con soporte para `usage --json`. El panel utiliza la [API de Mods](https://code.claude.com/docs/en/plugins/mods/reference). Se ha probado la integración en Windows.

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

Desde la raíz de AgentForge, registra el complemento local una vez por ordenador.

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
| Panel de Claude Code 2.5.0 | Disponible para pruebas locales |
| Telemetría centralizada y OpenObserve | En diseño |
| Generador de paquetes, migraciones y optimizador de delegación | Planificados |
| Manuales de aplicaciones y vídeo incremental | Módulo opcional planificado |

El auditor Python es independiente del plugin de Claude Code. Para probar el panel sin sesión ni llamadas al modelo usa `claude plugin test plugin`.

## Inicio rápido

La demostración usa la biblioteca estándar de Python y datos ficticios. Se ha probado en Windows con Python 3.12.3 y PowerShell 7. Clona el repositorio público con `git clone https://github.com/danimardo/AgentForge.git`.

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
| [plugin](plugin) | Mod, comandos y consulta de estado en Claude Code |
| [audit/knowledge.py](audit/knowledge.py) | Memoria local y recuperación de aprendizajes |
| [audit/trace.py](audit/trace.py) | Trazabilidad de intentos y verificaciones |
| [integrations](integrations) | Adaptadores y piloto de LexVox |
| [audit/baseline.py](audit/baseline.py) | Adaptador de datos, estadísticas e inventario |
| [audit/report.py](audit/report.py) | Presentación del informe en Markdown |
| [audit/demo.py](audit/demo.py) | Generación de datos ficticios y ejecución del recorrido completo |
| [tests](tests) | Pruebas unitarias y de integración |
| [.specify](.specify) | Plantillas, scripts y flujo de trabajo de Spec Kit |
| [.claude/skills](.claude/skills) | Integración de Spec Kit para Claude Code |
| [specs](specs) | Requisitos, criterios de aceptación, planes y tareas |
| [docs](docs) | Decisiones, arquitectura y seguimiento |
| [CLAUDE.md](CLAUDE.md) | Instrucciones breves para retomar una sesión |

## Desarrollo y mantenimiento

Se utilizará Spec Kit para definir cada incremento y su aceptación. El repositorio incluye la configuración inicial para Claude Code y PowerShell. No es necesario volver a inicializarlo. Antes de actualizar, consultar las capacidades instaladas con `specify version --json` y contrastarlas con las [versiones oficiales de Spec Kit](https://github.com/github/spec-kit/releases).

### Panel del terminal

La [versión 2.0.0](specs/008-panel/spec.md) incorpora navegación adaptable, selección de especificaciones, roles, modelo y esfuerzo, controles reconocidos, consumo observado y señales locales optativas. Escribe `/agentforge` sin pulsar Intro para descubrir opciones. Selecciona con las flechas y completa con Tab. Abre `/agentforge config` para cambiar la presentación. El historial de agentes es local a la sesión. La etiqueta de configuración no garantiza el esfuerzo aplicado a cada petición.

Se ha comprobado el arranque en LexVox. Las pruebas del complemento simulan delegaciones y respuestas sin consultar un modelo externo. Sigue pendiente validar la concurrencia entre cuentas en uso real. [API de Mods](https://code.claude.com/docs/en/plugins/mods/overview).

### Optimización de trabajo y verificación

El coordinador podrá agrupar encargos pequeños y reservar capacidad si delegar añade demasiado trabajo. Se estudiarán coste del contexto, revisiones y retrabajo. Las verificaciones lentas podrán agruparse cuando las dependencias y el riesgo lo permitan. Se deberá identificar el código verificado y descartar evidencias obsoletas. Los controles de calidad obligatorios siguen vigentes.

### Biblioteca común y distribución

La fuente maestra prevista reúne políticas y plantillas comunes. Los paquetes generados conservarán las particularidades de las tres tecnologías y podrán utilizarse independientemente. Las migraciones tendrán simulación, comparación y reversión. Las aplicaciones actuales no se han migrado.

### Documentación adaptativa

Cada proyecto podrá activar solo los formatos necesarios. La propuesta relaciona pasos, componentes, requisitos y traducciones con escenas y pistas audiovisuales. Detectar cambios será independiente de regenerar medios. Toda regeneración se solicitará expresamente y los servicios de pago requerirán autorización.

## Hoja de ruta histórica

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

Repositorio público de danimardo desde diciembre de 2026. Para contribuir, utiliza datos ficticios en las pruebas y evita publicar perfiles, rutas de trabajo, trazas o informes reales.
