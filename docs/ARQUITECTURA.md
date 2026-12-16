# Arquitectura de AgentForge

La [decisión 006](../specs/006-trazabilidad/plan.md) incorpora un diario de correlación independiente para los intentos y la aceptación. Un informe utiliza una sola fuente de peticiones.

La [decisión 005](../specs/005-conocimiento/plan.md) y el [plan del panel](../specs/004-cuotas/plan.md) describen la implementación actual. El documento inicial que sigue conserva opciones de diseño pendientes de validación. El monitor mantiene los agregados diarios y la memoria conserva las instantáneas por fuente y las revisiones de conocimiento. Las reglas operativas de los proyectos se mantienen independientes.

## Primera decisión

Mantener el auditor separado del motor operativo. Reutilizar el esquema y los hooks existentes donde permitan correlación verificable. Probar primero un lector local de estado. Incorporar acciones y exportadores después de probar la observación.

```text
Spec Kit, Git, hooks y verificadores
                 ↓
Adaptadores de lectura con filtrado local
                 ↓
Eventos versionados → registro local → proyección de estado
                              ↓                  ↓
                     agregados opcionales     CLI y Mod
                              ↓                  ↓
                         OpenObserve        futura GUI
```

No se fija todavía lenguaje de producción o protocolo de distribución. El auditor Python no requiere un servicio. Evaluar la API TypeScript oficial para el Mod sin añadir un servidor por defecto.

## Contrato de eventos propuesto

| Dimensión | Campos y criterio |
|---|---|
| Identidad | schema_version, event_id, source, occurred_at UTC y reloj monotónico para duración local |
| Alcance | project_id seudónimo, spec_id, session_id, run_id, attempt_id, parent_run_id y task_ids |
| Actividad | role, model, phase, kind, state, reason y recurso ocupado |
| Verificación | base_commit, huella de entradas incluidas las locales, configuración, artefactos, veredicto y vigencia |
| Uso | request_key, entrada nueva, lectura, escritura por duración, salida, categoría, fuente y calidad de atribución |
| Coste | real y equivalente separados, moneda, tarifa y fecha. Campos nulos si no hay evidencia |

Una petición se contabiliza una vez. Un lote enlaza varias tareas sin multiplicar su consumo. Si la atribución es ambigua queda como compartida. Los intentos reanudados tienen identidad diferente. Un evento repetido debe dejar el mismo estado.

## Reglas de decisión

- Comparar trabajo similar con una línea base secuencial. Estimar tiempo desde el inicio hasta la aceptación con retrabajo. Separar espera humana, servidor, cola, ejecución y ociosidad. La suma de tiempos de agentes no mide ahorro.
- Calcular el ahorro relativo como (tiempo de referencia menos tiempo candidato) dividido por tiempo de referencia positivo. Para consumo, comparar cada categoría por trabajo aceptado y coste equivalente solo con tarifa conocida. Repetir con orden alternado, mismo punto inicial, cachés documentadas, mismo modelo y controles. No gastar presupuesto sin acuerdo previo.
- Observar antes de recomendar y recomendar antes de actuar. Una pérdida de calidad invalida el supuesto ahorro. Medir también la sobrecarga con y sin instrumentación. No extrapolar un histórico de una tecnología a otra sin segmentación.
- Solo continuar tareas independientes si el conjunto verificado es identificable. Una prueba puede estar pendiente, en curso, válida, fallida, invalidada o sin evidencia suficiente. Revalidar la huella al terminar y antes de aceptar. Nunca suprimir un control obligatorio. Las ramas dependientes se bloquean selectivamente.
- Preferir Playwright sin ventana para comprobaciones web compatibles. En Tauri y Wails, probar foco, renderizado y captura con una ventana visible de referencia. La capacidad de minimizar no demuestra equivalencia. Agrupar el resto y evitar interrupciones al usuario.
- El panel lee eventos sin invocar modelos. Separar permisos nativos y controles propios. Una sesión suspendida o sin señales no implica fallo. La recuperación automática requiere evidencia, presupuesto y reversibilidad. No medir límites de suscripción.
- Exportar únicamente datos agregados permitidos. Mantener el sistema utilizable sin red, sin proveedor de voz y sin panel. Proteger pistas editadas, regenerar solo bajo petición y conservar los materiales válidos.

## Capacidades oficiales que condicionan el diseño

- [Spec Kit 1.4](https://github.com/github/spec-kit/releases/tag/v1.4.0) incluye filtros de workflows y configuración de esfuerzo y contexto. [Spec Kit 1.5.1](https://github.com/github/spec-kit/releases/tag/v1.5.1) anuncia la retirada progresiva de PowerShell 5.1. Comprobar capacidades instaladas antes de diseñar sustituciones.
- [Subagentes de Claude Code](https://code.claude.com/docs/en/sub-agents) y [hooks](https://code.claude.com/docs/en/hooks) permiten distinguir identidades y eventos. Consolidar solicitudes de forma independiente de las notificaciones de cierre.
- [Mods](https://code.claude.com/docs/en/plugins/mods/overview) y [paneles](https://code.claude.com/docs/en/plugins/mods/interface) documentan terminal 2.1.287 o posterior y restricciones de apertura automática. Probar 144 columnas, 110 tras apertura manual, terminal estrecha, cambio de tamaño y convivencia con /diff en Claude Code 2.1.348. No sustituir el diálogo AskUserQuestion.
- [Playwright](https://playwright.dev/docs/debug), [Tauri WebDriver](https://v2.tauri.app/develop/tests/webdriver/) y [Selenium](https://www.selenium.dev/documentation/webdriver/browser/windows/) delimitan las capacidades a ensayar. Documentar expresamente los casos que requieren una sesión gráfica interactiva.
