# Diagnóstico periódico por proyecto

Abre [Rendimiento del equipo](http://127.0.0.1:18743/) con el observador en marcha. Recarga la página si estaba abierta antes de actualizar AgentForge. El selector de cada proyecto cambia el corte de diagnóstico. El selector superior sigue controlando el gráfico y la actividad reciente.

| Ventana y frecuencia | Qué consultar |
|---|---|
| 30 minutos | Fallos recientes, colas y contextos disponibles |
| 2 horas | Esperas y ejecuciones por familia de verificación |
| 24 horas | Observación privada de Playwright si hubo órdenes fallidas |
| 7 días y 30 días | Resultados por familia junto al periodo anterior, si existen registros |

El observador revisa cada minuto los cortes vencidos y conserva el último de cada ventana en resources.sqlite. Los plazos se cuentan desde el último corte. Son ventanas móviles, sin reconstrucción de todos los intervalos perdidos al apagar. El diagnóstico trabaja en el ordenador, sin consultas a modelos. Requiere que esté activo `agentforge resources serve`. No instala un inicio automático, no envía mensajes y no modifica las aplicaciones. Si falta el CSV compatible, se indica ausencia de verificaciones. Los intentos instrumentados se cuentan aparte.

## Operación

- `agentforge resources analyze` recalcula los cinco periodos y muestra JSON. Reinicia las fechas de los cortes, incluso si se pidió una pausa periódica.
- `agentforge resources pause-analysis` suspende los siguientes análisis y mantiene el muestreo. `agentforge resources resume-analysis` los reanuda.
- `agentforge resources stop` detiene el observador, no las verificaciones.
- `agentforge ask playwright --project MiProyecto --research` permite consultar las fichas experimentales. El corte diario crea como máximo una observación privada de Playwright por proyecto y fecha local. Los nuevos cortes del día no sobrescriben esa primera evidencia. No es una regla aprobada.

## Piloto reversible con guardia local

Para proyectos registrados con eventos activos y una guardia compatible en `.local/arnes/guardia-e2e.ps1` ignorada por Git, desde la raíz del proyecto ejecuta en PowerShell la operación deseada.

```powershell
$pilot = 'F:\Apps\AgentForge\integrations\playwright\pilot.ps1'
pwsh -NoProfile -File $pilot enable
pwsh -NoProfile -File $pilot status
# Para retirar la instrumentación
pwsh -NoProfile -File $pilot disable
```

El instalador reconoce la guardia que delega en guardia-cargo.ps1 con PwArgs. Guarda una copia local en cada cambio. Ejecuta cada guardia con pwsh -NoProfile -File en un proceso independiente. El estado indica que está instalado el bloque. Comprueba los intentos en el próximo corte para confirmar la recepción.

Se usa PW_TEST_REPORTER, un mecanismo interno comprobado en Playwright 1.65.2. Revalida al cambiar de versión. Las órdenes directas, --list, una variable PW_TEST_REPORTER ya definida o AGENTFORGE_PW_OFF=1 omiten el registro auxiliar. Mantén disponible la carpeta de AgentForge. Antes de extenderlo a otro proyecto compara duraciones de órdenes equivalentes con y sin instrumentación. Los intentos se identifican por huella y no revelan nombres de pruebas.

## Avisos de selección

Al comenzar la batería, el reporter compara los nombres base con los filtros de archivo simples. Si al menos un nombre coincide directamente, señala también los casos seleccionados en otros nombres. Sin filtros, con rutas complejas o sin coincidencia directa puede no haber aviso. El sistema no interpreta la intención del agente. Una coincidencia parcial intencionada también puede disparar el aviso.

El panel de rendimiento muestra el número de ejecuciones afectadas y la suma de duraciones de intentos finalizados fuera de nombres directos, incluidos reintentos. Los casos paralelos pueden solaparse. Las dependencias pueden ser imprescindibles. La cifra no mide tiempo recuperable. La ficha privada diaria conserva esta señal incluso si las órdenes tuvieron éxito. El panel se actualiza al siguiente corte. Para proyectos nuevos añade esta instrucción al encargo de verificación.

### Instrucción para el agente de verificación

En pruebas dirigidas de Playwright usa la guardia del proyecto. Identifica los archivos previstos, prefiere nombres completos y conserva las dependencias obligatorias. Si AgentForge avisa de casos adicionales, deja terminar la ejecución. Antes de repetirla compara la selección con --list en la guardia y comprueba proyectos, dependencias y filtros. Indica en la entrega qué casos adicionales son necesarios, cuáles requieren revisión y qué ajuste propones. No elimines pruebas, cambies reintentos ni sustituyas verificaciones completas por parciales. Si no hay evidencia suficiente, deja la decisión pendiente.

## Interpretar errores

Una orden con salida no nula puede incluir miles de pruebas. Los grupos de CPU muestran cuántas órdenes fallaron entre las que tienen cobertura. Se exige duración mínima de 10 segundos, dos lecturas y cobertura mínima del 80 %. Se tolera hasta un segundo de retraso en el periodo nominal de diez segundos. No se cuenta tiempo solapado dos veces. Una media inferior al 90 % puede ocultar un pico.

El lector busca error-context.md en test-results de la raíz y de worktrees convencionales de Claude y .local. Solo lee los primeros 4096 bytes y clasifica la sección del error mediante patrones locales. Agrupa firmas por ubicación y categoría. Descarta asociaciones con varias órdenes fallidas simultáneas. Correlacionar por hora es aproximado. No se conservan nombres de casos, mensajes, capturas, trazas ni documentos. Los archivos que Playwright haya sobrescrito no son recuperables por este método.

## Registrar intentos de Playwright de forma opcional

El reporter complementario en [integrations/playwright/agentforge.cjs](../integrations/playwright/agentforge.cjs) se usa explícitamente en un proyecto dado de alta con eventos activos. Conserva los reporters obligatorios del proyecto. Si ya hay un reporter definido en la configuración, añadir el nuevo a esa lista evita sustituirlo mediante la CLI. No se instala automáticamente. Para un entorno de ensayo en Windows que usa el formato line, desde la raíz y con las herramientas del proyecto disponibles, el ejemplo de selección es:

```powershell
pnpm exec playwright test --list --reporter="line,F:\Apps\AgentForge\integrations\playwright\agentforge.cjs"
```

La previsualización no ejecuta la batería. En una ejecución autorizada, aplica las opciones de reporte al comando de la guardia del proyecto. Utiliza rutas completas de pruebas para evitar coincidencias con otras suites. Comprueba [cómo Playwright selecciona las dependencias](https://playwright.dev/docs/test-projects#test-filtering). No desactives dependencias obligatorias para reducir tiempos.

El reporter recoge al finalizar la ejecución un identificador aleatorio, la revisión de inicio si existe, estado limpio al principio y al final, total seleccionado, huellas de casos, intento, hora, duración, estado esperado, estado real y categoría cerrada. Necesita Python en PATH o AGENTFORGE_PYTHON. Si se interrumpe antes del cierre, puede faltar el lote. Una recuperación exige un intento inesperado seguido de un aprobado del mismo caso en la misma ejecución dentro del periodo. El estado limpio no demuestra que el entorno fuera idéntico. No se añaden reintentos y se mantiene el fallo original. No se atribuyen tokens ni ahorros a un error sin trazabilidad suficiente.
