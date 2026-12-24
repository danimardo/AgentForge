# Manual de uso de AgentForge

**Panel 2.5.1 · Piloto de trazabilidad · 24 de diciembre de 2026**

Carpeta de Daniel en Windows: `F:\Apps\AgentForge`

## Varios proyectos en el mismo ordenador

En este equipo ya está disponible `agentforge` en la carpeta de usuario `.local\bin`. Para instalarlo en otro equipo con Python 3.11 o superior, ejecuta `.\tools\Install-AgentForgeCli.ps1` desde la raíz de AgentForge. Reutiliza una carpeta de PATH si ya existe y no sobrescribe lanzadores distintos. Como alternativa usa `python -I "F:\Apps\AgentForge\agentforge.py"` seguido de los mismos argumentos.

### Dar de alta un proyecto

Abre una terminal en una carpeta del proyecto. El primer comando solo inspecciona, el segundo confirma el alta y el tercero enumera lo registrado.

```powershell
agentforge projects inspect
agentforge init
agentforge projects list
```

El registro se guarda en la base de recursos de tu usuario. La detección comprueba marcadores de tecnologías y arneses sin ejecutar scripts del proyecto. Los worktrees enlazados de Git comparten la identidad de su raíz principal. Dos raíces del mismo nombre reciben etiquetas distintas. Un clon independiente cuenta como otra raíz. Si mueves una carpeta, retírala antes de moverla. No se reasigna el histórico previo por coincidencias dudosas de nombres.

En Claude Code abre `/agentforge` y entra en **Recursos**. Si es candidato, pulsa **Registrar este proyecto**. En proyectos con Spec Kit o ya registrados el panel puede abrirse automáticamente. Si lo desactivaste para esa carpeta, usa `/agentforge on`. En Codex usa la CLI desde la terminal del proyecto. El alta no instala hooks en Codex ni activa la captura de peticiones de otros proveedores.

### Descubrir, pausar o retirar

```powershell
agentforge projects scan "D:\MisProyectos" --depth 2
agentforge init "D:\MisProyectos\MiApp"
agentforge projects config "D:\MisProyectos\MiApp" --events off
agentforge projects config "D:\MisProyectos\MiApp" --events on
agentforge projects remove "D:\MisProyectos\MiApp"
agentforge projects exclude "D:\MisProyectos\MiApp"
agentforge projects enable "D:\MisProyectos\MiApp"
```

**Exploración**. Sustituye la ruta de ejemplo por el directorio que autorizas. La orden CLI explora bajo demanda hasta cuatro niveles y se detiene al encontrar un proyecto. El dashboard también explora sus raíces configuradas al arrancar y cada seis horas, con profundidad dos, sin seguir enlaces y evitando cargas altas. Las raíces iniciales son `Z:\` y `F:\Apps`; puedes editarlas y lanzar una exploración manual. Puedes dejar de monitorizar un proyecto, ignorarlo o restaurarlo desde el panel.

**Privacidad**. La opción `--events off` desactiva la persistencia de nuevos lotes de eventos de Claude para esa raíz en el complemento 2.3. La importación de CSV y el muestreo global del equipo son independientes. Retirar quita el proyecto del dashboard y conserva su historial. Excluir también oculta el proyecto de las búsquedas y evita la apertura automática en sesiones nuevas hasta que se use `enable`. En sesiones abiertas usa `/agentforge off` para cerrar el panel y recarga el complemento tras actualizarlo. Las preferencias de presentación siguen siendo propias de cada carpeta.

**Cobertura**. Abre [el dashboard local](http://127.0.0.1:18743/) con el observador en marcha. Hay un único muestreo del ordenador. Las órdenes por proyecto necesitan un registro compatible. Si falta, el dashboard lo indica y conserva los datos de peticiones disponibles. Registrar un proyecto no instala la guardia ni coordina sus compilaciones con las de otras aplicaciones.

## Qué es el panel lateral

**Es un mod de Claude Code que viene dentro del plugin AgentForge.** Si quieres verlo, escribe `/agentforge` en la terminal de Claude Code. Si necesitas actualizarlo, recarga el plugin con `/reload-plugins --force` y vuelve a abrir el panel.

| Pieza | Para qué sirve |
|---|---|
| Plugin AgentForge | Paquete que instalas y actualizas en Claude Code. |
| Mod | Dibuja el panel lateral, sus pestañas y la banda de actividad. |
| Hooks | Comunican al mod eventos de la sesión, las herramientas y los agentes. |
| Skill `/agentforge:status` | Consulta puntual del estado de Spec Kit. |
| CLI de AgentForge | Consulta la memoria y analiza mediciones desde PowerShell. |

## Comprobar la observación en LexVox

La raíz de LexVox registra una huella por subagente cuando su registrador habitual termina de procesarlo. No se han cambiado el reparto de agentes, los modelos, la estrategia de pruebas ni las bibliotecas de prompts. Cada worktree utiliza sus propios archivos. La copia de desarrollo spec-012 solo se consulta para contrastar las casillas de Spec Kit.

```powershell
Set-Location F:\Apps\AgentForge
python -m audit.observe Z:\LexVox --worktree Z:\LexVox\.claude\worktrees\spec-012 --spec 012-pdf-avanzado --archive
```

Si `observed` está vacío, todavía no hay ejecuciones registradas por este observador. Comprueba los campos de [cobertura y reversión](integrations/lexvox/OBSERVACION.md) antes de sacar conclusiones. Puedes suspender la observación con `python integrations/lexvox/deploy.py Z:\LexVox off`.

## Dónde está el piloto de LexVox

El piloto está preparado en `F:\Apps\AgentForge\.local\pilot-lexvox-006`. El directorio principal `Z:\LexVox` tiene activada la observación pasiva. Puedes seguir trabajando con normalidad. No tienes que recargar Claude ni activar variables para consultar los resultados.

**Para ver el último ensayo**, ejecuta este bloque desde PowerShell. Primero analiza la muestra original y luego la variante sintética completa.

```powershell
Set-Location F:\Apps\AgentForge
$wt = (Resolve-Path .local\pilot-lexvox-006).Path
$ultimo = Get-ChildItem "$wt\.local\agentforge-*\benchmark.json" |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($ultimo) {
    $ensayo = Get-Content -Raw -LiteralPath $ultimo.FullName | ConvertFrom-Json
    $ensayo.fresh
    python -m audit.trace $ensayo.journal --db $ensayo.db
    python -m audit.trace $ensayo.fullJournal --db $ensayo.fullDb
}
```

En la primera muestra verás tres peticiones, una ejecución y una decisión de aceptación. `complete` será falso porque faltan datos de la caché. En la segunda será verdadero porque el ensayo proporciona todos los campos. Ninguna de las dos es una medición de productividad del usuario.

![Tiempo medido en el ensayo de escritura de enlaces](docs/figuras/latencia.svg)

Puedes [repetir el piloto o revertir la integración](integrations/lexvox/README.md). El siguiente paso en una aplicación real exige asociar cada delegación al intento correcto. No establezcas un único identificador de intento en todas las pestañas de Claude Code.

## Descubrir las opciones mientras escribes

En la caja de Claude Code escribe `/agentforge` **sin pulsar Intro**. Las sugerencias aparecen debajo de los comandos nativos. Si la lista es corta, añade un espacio para ver la pista `[stats | report | quotas | refresh | config | on | off]`. Al escribir letras se filtran las opciones.

- `/agentforge c` sugiere `config` para abrir los ajustes.
- `/agentforge r` permite elegir entre `report` para generar un informe y `refresh` para releer las tareas.
- `/agentforge o` permite elegir entre `on` y `off` para activar o desactivar en esta raíz.

Usa las flechas ↑ y ↓ para seleccionar una opción y Tab para completarla. Revisa el texto y pulsa Intro cuando quieras ejecutarlo. La sugerencia por sí sola no cambia la configuración. La entrada `/agentforge:status` es una skill independiente.

## Si inicias Claude Code mediante CCAM

CCAM separa los perfiles mediante `CLAUDE_CONFIG_DIR`. El comando `claude` sin CCAM puede abrir una configuración diferente de la que usas normalmente. En el equipo de referencia los perfiles del grupo default comparten extensiones, pero cada uno conserva su activación en settings.json. El complemento se registró en el grupo y se habilitó individualmente en los perfiles existentes.

**Sesión abierta en LexVox.** Espera a que termine el turno. Dentro de Claude Code ejecuta `/reload-plugins` y luego `/agentforge`. Si ya aparece pero indica que está desactivado, usa `/agentforge on`. Si sigue sin reconocer el comando, sal de esa conversación con `/exit`. En PowerShell, desde la misma carpeta, recupera la conversación con el mismo perfil que utilizabas. Por ejemplo, si usabas tecnologia:

```powershell
Set-Location 'Z:\LexVox'
ccam tecnologia --resume
```

El atajo equivalente en ese equipo es `cctecnologia --resume`. Elige tu conversación en el selector. Si CCAM advierte de otra instancia que comparte historial, localiza esa pestaña antes de continuar. Evita abrir dos veces la misma conversación. Para una sesión completamente nueva usa el mismo comando sin `--resume`.

**Diagnóstico desde PowerShell.** Sustituye tecnologia por el nombre del perfil que estés utilizando.

```powershell
ccam group list
ccam ext tecnologia | Select-String 'agentforge'
```

Debe aparecer `agentforge@agentforge-local`. Comprueba también `/plugin` dentro de esa sesión. Al añadir perfiles nuevos, revisa su activación individual. No copies credenciales, historiales ni el settings.json de otro perfil. Si actualizas el complemento, comprueba tanto la copia convencional como la de CCAM. [Documentación de CCAM](https://github.com/jhyunwoo/ccam).

## Si ya tienes Claude Code abierto

En **cada pestaña de Claude Code** que quieras actualizar, espera a que termine el turno en curso. Escribe estas órdenes dentro de Claude Code, una cada vez. No las pegues en PowerShell.

1. Ejecuta `/reload-plugins` para aplicar los cambios de los complementos activos sin cerrar la conversación. Comprueba el resumen de carga.
2. Ejecuta `/agentforge` para abrir o enfocar el panel. Si antes lo desactivaste en esta carpeta, usa `/agentforge on`.
3. Si el panel ya funciona y solo quieres releer la rama y las casillas, usa `/agentforge refresh`. Esta orden no recarga el código del complemento.

**Si Claude avisa de que cambiarían las herramientas MCP**, la recarga puede quedar aplazada para conservar la caché del prompt. Puedes esperar al siguiente inicio. Si necesitas aplicar el cambio ya, `/reload-plugins --force` invalida esa caché y la siguiente petición no aprovechará la entrada almacenada. Evita forzarlo por defecto.

**Si el comando no aparece**, abre `/plugin` y busca agentforge@agentforge-local en los instalados. Comprueba que esté habilitado y revisa los errores de carga. Si necesitas reiniciar, espera a que termine el trabajo, sal con `/exit` y ejecuta `claude --resume` en PowerShell desde la misma carpeta. Elige la conversación concreta, especialmente cuando tengas varias sesiones del mismo proyecto.

[Referencia oficial de los comandos de Claude Code](https://code.claude.com/docs/en/commands) · [Recarga de complementos](https://code.claude.com/docs/en/plugins/install)

## Empieza aquí · RealTime-Translate

**AgentForge 2.5.1 está instalado en Claude Code para el usuario danimardo de este equipo.** No vuelvas a instalar nada en RealTime-Translate ni copies el repositorio. Abre una pestaña nueva de PowerShell en Windows Terminal.

```powershell
Set-Location 'Z:\RealTime-Translate'
claude
```

Si Claude Code pregunta por la confianza de la carpeta, comprueba la ruta y decide si la reconoces. En una terminal ancha el complemento pide mostrar el panel automáticamente. Si no lo ves, escribe dentro de Claude Code:

```text
/agentforge
```

El lanzador local `F:\Apps\AgentForge\.local\Abrir-RealTime-Translate.cmd` abre esa misma sesión. Puedes seguir utilizando tus instrucciones habituales para desarrollar la aplicación. Si ya tienes Claude Code abierto, usa la recarga del apartado anterior.

### Cómo utilizar el panel 2.5.1

**Lectura rápida**. Busca la fase pendiente en amarillo y el porcentaje en negrita. La parte tenue de la barra representa las casillas pendientes. El color de acento identifica la pestaña seleccionada, los agentes que trabajan y la actividad actual. El coordinador lleva el color de Claude. El magenta destaca esfuerzos altos (`high`, `xhigh` o `max`).

En **Tests**, el acento indica que el comando sigue en curso, el verde indica `OK`, el rojo señala error o denegación y el amarillo indica interrupción o resultado sin confirmar. Los tonos dependen del tema. Las etiquetas siguen disponibles sin color.

En sesiones abiertas ejecuta `/reload-plugins --force` y después `/agentforge`. Si sigue cargada la versión anterior, reabre Claude con el mismo perfil y recupera la conversación con `claude --resume`. El panel se distribuye como Mod dentro del plugin AgentForge. El repositorio es público. Mantén en local las bases, capturas e informes con información real.

### Por qué hay varios recuentos en LexVox

**Vista · progreso.ps1** aparece de forma predeterminada al detectar el script compatible de la raíz principal, incluso si estás en un worktree. El complemento reproduce su criterio sin ejecutar el script ni escribir en el historial. Cuenta líneas con guion, casilla e identificador T de dos a cuatro dígitos y sufijo opcional. Para cada especificación toma la copia con más marcas entre raíz, worktrees de Claude y ramas del mismo nombre locales o de origin. En un empate conserva la primera. Una tarea reabierta en una rama puede seguir marcada en otra.

Si falla la lectura combinada, el panel mantiene la última cifra válida y muestra **Combinada · datos desactualizados** con fecha y hora. La sesión conserva el detalle. Entre sesiones solo se guardan las dos cifras y la fecha por carpeta de proyecto. El avance de hoy queda sin determinar hasta recuperar la lectura. Si todavía no hay una lectura válida, el panel lo indica y permite reintentar con **Actualizar**. Una actualización correcta puede reducir el total.

Pulsa **Vista · progreso.ps1** para alternar con **Vista · carpeta local**, que cuenta las casillas de tu carpeta abierta fuera de bloques de código. En **Tareas** abre una especificación para ver la fuente. La línea **origin/main** muestra por separado las tareas T de la referencia local del remoto. El panel no descarga cambios ni modifica Git.

**Actualizar** en General o Tareas vuelve a leer los archivos y muestra la hora de la consulta. Si pone **Mismas cifras** se ha completado la lectura y el recuento no ha cambiado. En estos proyectos se comprueba cada minuto mientras está visible una de esas vistas. Si falla la combinación se indica la vista local. Las marcas no reflejan código aún sin marcar ni garantizan verificaciones superadas.

### Tareas hechas hoy

En General, el ejemplo `✓ 410/600 · 190 pendientes · Hoy ≈+12` indica doce tareas que hoy están marcadas y que figuraban sin marcar o no existían al inicio del día. La barra colorea las anteriores en verde y el avance diario en cian. La resolución de cada segmento depende del ancho y el porcentaje corresponde al total. Una tarea reabierta se muestra aparte en Tareas si estaba marcada en la referencia y ahora está pendiente. Las eliminadas no se tratan como reabiertas.

AgentForge compara identificadores T dentro de cada especificación. Cuenta una sola vez cada identificador. En la vista combinada las sesiones y worktrees de un mismo proyecto comparten la referencia. La vista local guarda una referencia distinta por carpeta para evitar mezclar ramas. Se conservan las huellas de los identificadores y sus estados en `%LOCALAPPDATA%\AgentForge\daily.sqlite`, sin descripciones. Se actualizan al leer las tareas, no se requiere un servicio a medianoche.

La referencia preferida es la última lectura compatible de las 24 horas previas a medianoche local. Si la más reciente es de progreso.ps1 se buscan marcas posteriores en hasta 100 commits anteriores a medianoche. Es una reconstrucción aproximada que puede incluir otras ramas. **≈** avisa si la base se aleja más de un minuto de medianoche. Sin historial previo se cuentan los cambios desde la primera lectura. **—** indica que faltan datos o que todavía no se ha observado avance en un día parcial. Si el histórico solo contenía identificadores completados, la cantidad de tareas nuevas queda sin determinar. Los cambios intermedios entre dos lecturas no se pueden reconstruir con certeza.

### Primer recorrido

1. **Cabecera**. Pulsa directamente el nombre de la vista. Se reparten en varias filas. Solo el menú compacto de Ajustes necesita **Más**. Para recuperar el foco escribe `/agentforge`.
2. **Tareas**. Prueba el filtro Pendientes y el orden por cantidad pendiente. Cada barra mide casillas marcadas. Por ejemplo, 75 de 240 equivalen a un 31,3 % redondeado y quedan 165. Abre la carpeta y después una fase para leer las tareas.
3. **Eficiencia**. El contexto es la ocupación actual. Pulsa Comparar para alternar salida, entrada nueva, lectura, escritura y tiempo. Si A1 figura con 60 % en Salida, generó seis de cada diez tokens de salida observados. Abre A1 para ver los valores. Reutilización es la fracción de lectura sobre entrada nueva más lecturas y escrituras. Los tiempos se solapan y el porcentaje por sí solo no demuestra ahorro.
4. **Cuotas y Estadísticas**. Cambia consumo por disponible en Cuotas. En Estadísticas elige periodo y ventana de cinco horas o semanal. La barra refleja la última lectura y la curva resume hasta 16 muestras, con separación variable. Si el uso subió del 20 al 25 % en media hora, el ritmo fue de 10 puntos por hora. Tras un reinicio hacen falta otras dos lecturas comparables separadas al menos diez minutos. El contador solo incluye reinicios observados. Actualizar relee el historial local.
5. **Tests y Actividad**. Filtra por estado o duración. El porcentaje OK usa los controles u operaciones terminados del listado antes del filtro. Alertas permite ajustar el umbral de contexto. Las preguntas se responden en Claude.
6. **Conocimiento**. Desde la raíz de AgentForge ejecuta `python agentforge.py index` y pulsa Actualizar fichas. Se consultan metadatos de hasta 50 fichas por nombre exacto de carpeta. Dos carpetas homónimas pueden coincidir. No se muestran los textos privados ni se aprueban cambios desde la vista.
7. **Ajustes**. Elige tema, orden, visibilidad y ayuda. Guarda el diseño en el ámbito general, de proyecto o de cuenta del almacén local. En otro proyecto selecciona el mismo ámbito y pulsa Aplicar guardado. Restaurar diseño inicial conserva la privacidad. Deshacer recupera el diseño anterior a la última carga o restauración.

Para ocultarlo usa `/agentforge off`. Para probar la versión anterior sin cambiar el repositorio principal, crea desde AgentForge una copia con `git worktree add --detach ..\AgentForge-anterior 85f4821`. Desde esa copia ejecuta `claude --plugin-dir ./plugin` en un perfil de prueba sin otra instalación activa de AgentForge.

**Ejemplo en LexVox.** Entra en Tareas, recorre las páginas con las flechas y abre una especificación. Pulsa **Seleccionar en General**. Volverás a General con sus cifras y su primera sección pendiente. El indicador porcentual inferior sigue contando todo el proyecto. Si estás en main y no has elegido nada, el panel no adivina la especificación. Una rama cuyo último componente coincide exactamente con el nombre de una carpeta permite elegirla automáticamente.

| Vista | Qué mirar |
|---|---|
| General | Proyecto, perfil CCAM si está disponible, rama, especificación, progreso de casillas y equipo. El botón Actualizar relee las tareas |
| Agentes | Selecciona A1, A2, etc. para ver detalles. A1 › A2 indica que A1 delegó en A2. Abre Historial para consultar los últimos agentes terminados o sin confirmar |
| Tareas | Selecciona una especificación y consulta el total local. Las casillas anidadas cuentan y los ejemplos delimitados por bloques de código se omiten |
| Tests | Comprueba si hay una ejecución de Nextest, Cargo, Playwright, Vitest u otro comando reconocido, su duración y su estado |
| Actividad | Operaciones en curso y las últimas 60 operaciones observadas. No se copian las órdenes completas ni sus resultados |
| Cuotas | `/agentforge quotas` muestra cuentas, ventanas y reinicios. Selecciona la cuenta para desplegarla |
| Estadísticas | `/agentforge stats` permite elegir hoy, 7 o 30 días. Genera un informe con `/agentforge report week` |
| Eficiencia | Tokens observados desde la carga del Mod y contexto cuando llega la señal. La sesión puede incluir trabajo anterior a la carga que aquí no se cuenta |
| Sesiones | Estado local reciente de otros participantes que comparten el mismo almacén. Las señales con 20 segundos de antigüedad dejan de mostrarse |
| Alertas | Preguntas, esperas, errores recientes y problemas de lectura. Responde en el diálogo nativo de Claude |
| Ajustes | Mostrar u ocultar bloques, compactar el equipo, recordar pestaña, elegir un acceso prioritario y configurar la visibilidad de sesión |

**Modelo y esfuerzo.** La sesión principal recibe la etiqueta Coordinador. Para los subagentes se utiliza su tipo declarado, por ejemplo implementador o revisor. La ficha distingue la última petición de la configuración. Si ves «solicitado», solo está confirmada la orden de delegación. «Esfuerzo sin confirmar» significa que no ha llegado un nivel explícito. No equivale a low. Contrasta los datos con `/tasks` y `/effort`. Una reanudación puede cambiar los identificadores cortos.

**Cuándo esperar.** Si hay un control en curso, la banda encima del prompt lo indica incluso con el panel cerrado. La línea de Claude HUD se conserva. OK solo indica que la llamada devolvió éxito. Un trabajo en segundo plano necesita confirmación independiente. El panel no sabe todavía si el escritorio está libre, si el coordinador está bloqueado o si ya ha terminado la compilación. No se muestran tiempos restantes ni porcentajes de ejecución inventados. Las órdenes compuestas se clasifican de forma aproximada.

**Personalización.** Escribe `/agentforge config`. Pulsa Acceso para rotar la pestaña prioritaria. Recordar pestaña se aplica a nuevas sesiones. Las preferencias se asocian a la ruta del proyecto en el almacén del plugin, que puede estar compartido por los perfiles de CCAM. El cambio no obliga a las sesiones ya abiertas a recargar sus ajustes.

**Privacidad.** El intercambio de estados se inicia desactivado. Para probarlo, habilita Compartir estado en las sesiones participantes. Se guarda una señal local con hora, proyecto, perfil, estado y número de agentes, bajo una clave asociada a la sesión. No incluye texto del encargo, conversación, código ni respuestas. El listado oculta señales antiguas y el cierre normal intenta retirar la señal. Un cierre abrupto puede dejar datos en el almacén. Para no publicar la señal, vuelve a privado en cada sesión abierta. La instalación convencional y los perfiles CCAM pueden usar almacenes separados.


| Dentro de Claude Code | Resultado |
|---|---|
| `/agentforge` | Abrir o enfocar el panel |
| `/agentforge refresh` | Releer la rama y las casillas tras cambios externos |
| `/agentforge config` | Abrir los ajustes de visualización y privacidad |
| `/agentforge off` | Cerrar y guardar desactivación para esta raíz |
| `/agentforge on` | Volver a activarlo en esta raíz |
| Esc con el panel enfocado | Cerrar la vista sin desactivarla para el futuro |
| `/plugin` | Comprobar que agentforge figura instalado y habilitado |

### Probarlo en otra aplicación

Para LexVox ejecuta `Set-Location 'Z:\LexVox'` y después `claude`. Para otro worktree entra en su propia carpeta. La preferencia se guarda por ruta en el almacén privado de Claude Code, sin escribir en la aplicación. Una carpeta con .specify o specs solicita apertura automática. En carpetas nuevas sin estos indicadores puedes abrir el panel manualmente. El asistente de creación y la migración de arneses siguen pendientes.

El panel de la derecha depende del modo fullscreen de Claude Code y del ancho disponible. La [documentación de Anthropic](https://code.claude.com/docs/en/plugins/mods/interface) indica 144 columnas para la apertura automática inicial y 110 tras abrirlo manualmente. Si falta espacio, llama a /agentforge para verlo encima del prompt. Ensancha la ventana o reduce el tamaño de letra si prefieres tenerlo al lado.

### Alternativa sin Claude ni consumo de tokens

```powershell
python -B 'F:\Apps\AgentForge\plugin\status.py' 'Z:\RealTime-Translate'
```

La skill anterior `/agentforge:status` puede consumir tokens. Para ver el panel basta el comando nativo del Mod `/agentforge`.

### Instalación en otro equipo y mantenimiento

Solo tras clonar AgentForge y revisar su código, desde la raíz de la copia:

```powershell
claude plugin marketplace add . --scope user
claude plugin install agentforge@agentforge-local --scope user
claude plugin list
```

En este equipo ya está instalado. Claude mantiene una copia en caché. Los cambios en el código fuente se distribuyen incrementando la versión y ejecutando `claude plugin update agentforge@agentforge-local` desde la copia actualizada. Ejecuta `/reload-plugins` en cada sesión abierta para activar la nueva versión. No mezcles la instalación global con --plugin-dir.

Para desactivar el complemento en todo el equipo usa `claude plugin disable agentforge@agentforge-local`. Para reactivarlo usa `claude plugin enable agentforge@agentforge-local`. Para desinstalarlo usa `claude plugin uninstall agentforge@agentforge-local`. Ninguna de estas acciones migra el código de las aplicaciones.

## 1. Qué puedes hacer hoy

Puedes leer el diagnóstico de LexVox, repetir las mediciones, localizar reglas duplicadas en los prompts y probar el auditor con datos inventados. El auditor de datos se ejecuta a petición. Puedes cerrar la terminal al terminar. No hay un servicio en segundo plano ni se han registrado hooks en tus otras aplicaciones.

Si únicamente quieres consultar el trabajo realizado, abre la carpeta con el Explorador de Windows y entra en estos archivos, en orden.

| Archivo | Qué encontrarás |
|---|---|
| `docs\interno\LEXVOX.md` | Diagnóstico de tu equipo, problemas de medición y recomendaciones |
| `docs\evidencia\resumen.md` | Tablas de la medición real |
| `docs\ESTADO.md` | Decisiones, fase actual y siguiente paso |
| `docs\ARQUITECTURA.md` | Propuesta técnica pendiente de validación |
| `specs\001-linea-base\tasks.md` | Tareas y estado de la primera especificación |

Los dos primeros solo existen en el ordenador donde se realizó la investigación. Una clonación nueva no los trae. El resumen se puede volver a calcular. El análisis narrativo es un documento local independiente. Consérvalo en una copia de seguridad privada si cambias de ordenador.

Los .md se leen como texto. En VS Code usa Ctrl+Mayús+V para previsualizarlos con formato.

## 2. Primer contacto en dos minutos

Abre **PowerShell 7** en Windows Terminal. Copia las órdenes de cada bloque. No hacen falta permisos de administrador.

```powershell
Set-Location 'F:\Apps\AgentForge'
python --version
git status --short --branch
```

La versión comprobada de Python es 3.12.3. No necesitas instalar paquetes con pip, abrir Claude ni entrar en OpenObserve para esta prueba.

```powershell
python -m audit.demo
Get-Content .\.local\demo\resumen.md
```

La demo usa datos ficticios en un directorio temporal. Debes ver cuatro archivos inventariados y dos peticiones. El acumulado pasa de una a dos peticiones, por eso sumar las dos filas daría tres incorrectamente. El primer ejemplo de verificación espera 90 segundos y se ejecuta durante 30. Los 20 de compilación ya están incluidos en esos 30.

Para abrir el informe con el programa asociado a Markdown:

```powershell
Invoke-Item .\.local\demo\resumen.md
```

## 3. Consultar el informe original de LexVox

```powershell
Set-Location 'F:\Apps\AgentForge'
Get-Content .\docs\interno\LEXVOX.md
Get-Content .\docs\evidencia\resumen.md
```

**Qué mirar primero.** Comprueba si cuadran las peticiones de subagentes de SQLite y las últimas instantáneas. Después revisa la disponibilidad de tarea y resultado. Si faltan, todavía no puedes atribuir el gasto a una funcionalidad. En las tablas de comandos empieza por la fila total y compara las fases. No sumes las filas de fase, orden y éxito entre sí.

## 4. Actualizar los datos sin pisar la primera medición

Solo necesitas este paso cuando quieras un corte nuevo. Comprueba que tienes acceso a las dos unidades desde la terminal actual.

```powershell
Set-Location 'F:\Apps\AgentForge'
Test-Path 'Z:\LexVox\.local\telemetria\modelos.sqlite'
Test-Path 'S:\Manuales\Spec Kit\_comun'
```

Si ambos resultados son True, ejecuta el siguiente bloque. Cada nuevo corte se guarda en una carpeta con su fecha y hora. Usa una carpeta distinta si repites el comando en el mismo segundo.

```powershell
$destino = Join-Path '.local\cortes' (Get-Date -Format 'yyyyMMdd-HHmmss')
python -m audit.baseline --lexvox 'Z:\LexVox' --library 'S:\Manuales\Spec Kit' --out $destino
if ($LASTEXITCODE -eq 0) {
    Get-Content (Join-Path $destino 'resumen.md')
}
```

El auditor consulta SQLite en modo de lectura. Los CSV y JSONL pueden seguir cambiando mientras se leen. Para comparar cortes con precisión, aprovecha un momento sin escrituras. No edites la base ni borres archivos WAL para corregir un desfase.

| Salida | Uso |
|---|---|
| resumen.md | Lectura cotidiana |
| baseline.json | Agregados numéricos y cobertura para comparar cortes |
| inventory.json | Archivo relativo, tamaño, SHA-256 y líneas que coinciden con reglas |

Ejemplo para ver dónde siguen apareciendo referencias a tres entregas en Tauri, después del bloque anterior:

```powershell
$inventario = Get-Content (Join-Path $destino 'inventory.json') -Raw | ConvertFrom-Json
$inventario | Where-Object { $_.package -eq 'Tauri' -and $_.three.Count -gt 0 } |
    Select-Object file, three
```

El resultado contiene números de línea. Abre el original solo para consultarlo. El inventario nunca modifica los prompts.

## 5. Interpretar correctamente las métricas

- **Espera** mide tiempo antes de iniciar una orden. **Ejecución** mide el comando, que puede incluir esperas internas. La duración acumulada de varias órdenes solapadas puede superar la jornada.
- **P95** es el valor que cubre al menos el 95 % de las observaciones ordenadas. Una mediana baja y un P95 alto indican que merece la pena investigar los casos largos.
- **Compilación** solo se compara con el tiempo total de las filas que tienen una medición coherente. Un dato ausente no vale cero.
- **Rojo** es una fase de TDD. Confirma la causa del fallo antes de contarlo como regresión.
- **Lectura de caché** indica reutilización de contexto. Evita identificarla automáticamente con desperdicio o con coste facturado.
- **Rol** describe quién ejecutó una petición. Para saber por qué se gastó hacen falta datos de tarea, actividad y resultado.
- Los cortes históricos pueden contener las mismas peticiones. No sumes dos cortes ni interpretes una diferencia como ahorro sin controlar la carga de trabajo.

## 6. Retomar el proyecto con Claude Code

```powershell
Set-Location 'F:\Apps\AgentForge'
claude
```

Dentro de Claude Code puedes pegar este encargo:

> Lee CLAUDE.md, docs/ESTADO.md y las tareas de la especificación 001. Resume qué está disponible, qué falta por validar y cuál es la siguiente decisión. No cambies otras aplicaciones ni publiques datos privados. Si necesitas aclaraciones, pregúntame de una en una con una recomendación.

Para consultar una medición concreta, indica el nombre del archivo local y solicita solo las secciones necesarias. Antes de compartir datos con un proveedor externo, revisa qué contiene el archivo. No compartas transcripciones ni credenciales.

No ejecutes de nuevo specify init sobre esta carpeta. El proyecto ya contiene la configuración de Spec Kit. El comando del panel se escribe dentro de Claude Code con la barra inicial.

## 7. Verificar y actualizar una copia

```powershell
python -m unittest discover -s tests -v
git status --short --branch
```

La suite incluye el auditor y el lector de estado. El resultado esperado es OK. Si tienes una copia limpia y deseas descargar versiones que ya se hayan publicado en la rama principal:

```powershell
git pull --ff-only
```

Si tienes cambios propios o Git señala divergencias, detente y revisa el estado. No fuerces una restauración. Para instalar una segunda copia desde una carpeta que aún no contenga AgentForge:

```powershell
gh auth status
gh repo clone danimardo/AgentForge
Set-Location .\AgentForge
python -m audit.demo
```

## 8. Problemas frecuentes

| Problema | Qué hacer |
|---|---|
| Python no se encuentra | Comprueba si dispones de py -3.12 y sustituye python por ese lanzador |
| No module named audit | Sitúate en la carpeta que contiene README.md y audit |
| S: o Z: no aparece | Comprueba el montaje de las unidades con la misma cuenta. La demo sigue disponible |
| Falta un CSV, JSONL o una tabla | Este adaptador necesita la estructura completa descrita en README.md. No inventes un archivo vacío |
| SQLite ocupado o JSON incompleto | Espera a que termine el escritor y repite en otro destino |
| Los recuentos difieren | Revisa la ventana temporal y las fuentes antes de interpretar el resultado |
| GitHub no contiene el informe de LexVox | Es intencionado por privacidad. Consulta la copia local |
| No aparece un panel en Claude Code | Abre una sesión nueva, consulta /plugin y prueba /agentforge on |

## 9. Qué conservar

Conserva el repositorio y una copia privada de docs/interno y docs/evidencia. La carpeta .local/demo es reproducible. Los cortes de .local/cortes son históricos y pueden contener información de tu trabajo. No uses git add -f para subirlos. El manual se actualizará conforme se habiliten nuevas funciones.

## Medir una tarea completa

Desde PowerShell, prueba el recorrido con datos ficticios. El directorio temporal se retira al terminar.

```powershell
Set-Location F:\Apps\AgentForge
python -m audit.trace_demo
```

El ejemplo emite dos veces los mismos eventos. Debe quedar una petición, un intento de 9 segundos y dos controles que suman 4 segundos pero ocupan 3 segundos de reloj. El campo `complete` confirma la cobertura del contrato para ese intento. No certifica que las pruebas sean suficientes ni que haya ahorro. El tiempo de los agentes mide intervalos de ejecución, incluidas posibles pausas. Los tokens del coordinador no equivalen a coste de coordinación.

Para comprobar la cobertura actual de una base compatible sin modificarla ejecuta `python -m audit.trace --db RUTA_MODELOS_SQLITE`. Sin diario auxiliar, las ejecuciones aparecen en `unlinked_runs` y los tokens en `unlinked_usage`. No se atribuyen por proximidad temporal. `analysis_ms` mide lectura y cálculo, sin el arranque de Python ni el tiempo de ejecución de los agentes. El parámetro opcional `--archive` guarda una instantánea privada deduplicada en la memoria común. No sumar informes consecutivos.

Consulta el [piloto reversible](specs/006-trazabilidad/piloto.md) antes de utilizar el emisor real. Está preparado únicamente en el worktree de prueba. El registro auxiliar no depende del panel. Para usarlo no hace falta recargar Claude Code.

## Memoria de AgentForge y piloto de LexVox

**Qué ocurre solo.** En los proyectos donde está activo, el complemento registra eventos locales y acumula estadísticas por día UTC, proyecto, tecnología, rol, modelo, esfuerzo, tipo de evento, simultaneidad y control. Los totales no incluyen texto del encargo, comandos ni identificadores de sesión. El histórico detallado caduca según la retención. Los agregados diarios permanecen en monitor.sqlite. `settings days 0` suspende la captura histórica y elimina el detalle. `settings clear` elimina también los agregados diarios del monitor. Las fichas y los cortes consolidados en knowledge.sqlite son independientes.

**Qué haces tú.** Para ver las conclusiones de la auditoría inicial abre `F:\Apps\AgentForge\.local\pilot\lectura.md`. Si quieres consultar los aprendizajes desde cualquier proyecto, ejecuta en PowerShell lo siguiente.

```powershell
$af = 'F:\Apps\AgentForge\agentforge.py'
python -I -X utf8 $af ask "agentes" --project LexVox --provider claude
python -I -X utf8 $af ask --project LexVox --research
python -I -X utf8 $af ask "cargo" --tech Rust --phase implement --research
```

La primera consulta recupera reglas aprobadas. La segunda incluye observaciones e hipótesis privadas de LexVox junto con conocimiento común. La tercera busca un ensayo para Rust. Los ejemplos no ejecutan experimentos. Cada ficha identifica su estado, versión y código. La consulta busca coincidencias de palabras e incluye el ámbito general y los ámbitos que coincidan. Usa `--tech`, `--provider`, `--version`, `--role`, `--model`, `--effort`, `--phase` o `--project` para especificar el contexto. Una ficha restringida requiere indicar su ámbito. Usa `--skip AF-CALIDAD AF-MEDICION` para evitar repetir contenido y `--bytes 1200` para acotar la respuesta en bytes UTF-8. No es una medición de tokens. Si una ficha entera no cabe se omite. Ante conflictos declarados se solicita revisión.

**Al terminar una sesión.** Genera `/agentforge report week` en Claude Code. En PowerShell ejecuta los comandos siguientes, sustituyendo la ruta por la de tu informe local.

```powershell
python -I -X utf8 $af ingest "RUTA\datos.json"
python -I -X utf8 $af panel
python -I -X utf8 $af cuts
python -I -X utf8 $af overhead
```

`ingest` vuelve a calcular recomendaciones a partir de los eventos del informe y crea hipótesis privadas cuando hay indicios suficientes. No envíes informes de terceros. `panel` toma una instantánea de los totales. `cuts --id IDENTIFICADOR` recupera una evidencia. Las instantáneas son acumulativas y las idénticas se deduplican por origen y contenido. Nunca sumes instantáneas ni combines las peticiones del auditor y el panel como si fueran independientes. `overhead` mide tiempo de indexación y selección de fichas y tamaño del texto, sin incluir arranque de Python, inferencia ni el coste completo del arnés.

**Volver a auditar.** `python -I -X utf8 $af pilot` vuelve a leer las fuentes originales de LexVox y las bibliotecas de prompts de S:. Requiere el esquema de telemetría y los dos CSV de Cargo del piloto. El inventario se recalcula y los cortes nuevos quedan separados. Las primeras fichas conservan el corte que las originó. La herramienta no reescribe hipótesis revisadas. Para volver a generar los archivos privados de auditoría en otra carpeta usa `python -m audit.baseline --lexvox Z:\LexVox --library "S:\Manuales\Spec Kit" --out .local/otro-corte` desde la raíz de AgentForge.

**Revisión y políticas.** Guarda reglas reutilizables en knowledge y fichas privadas bajo `%LOCALAPPDATA%\AgentForge\private`. Copia el formato de una ficha AF-*.md, usa un identificador nuevo, empieza por observación, especifica evidencias y añade project si es privada. Declara incompatibilidades en el array conflicts. Ejecuta `python -I -X utf8 $af index`. Para solicitar una transición usa `python -I -X utf8 $af review RUTA_FICHA hipótesis "referencia"`. Cada paso solicita confirmación. El paso a validado exige una referencia con prefijo ensayo:. El revisor debe verificar la calidad del ensayo. La CLI registra la referencia y no certifica el ensayo. Una regla aprobada se puede marcar obsoleta. Las versiones anteriores permanecen en revisions. Para recuperar contenido antiguo crea una nueva revisión con número superior. Haz copia privada de la carpeta de datos y de los informes fuera del repositorio. Los permisos corresponden al usuario de Windows. El filtrado por proyecto organiza las consultas, no constituye aislamiento de seguridad.

**Herramientas.** Los ejemplos en integrations/claude y integrations/codex permiten activar el asesoramiento expresamente sin cambiar proyectos por defecto. Ambos consultan la CLI. La medición directa de peticiones corresponde al complemento de Claude Code. Codex todavía no aporta telemetría equivalente. La observación no instala reglas en los proyectos. La optimización requiere aprobación y validación de resultados.

**Vigilancia.** Ejecuta `python -I -X utf8 $af watch speckit claude codex ccam` para consultar publicaciones oficiales en GitHub. También admite tauri, capacitor, wails, sveltekit, playwright, webdriverio y selenium. Comprueba los cambios de forma condicional con ETag. Un repositorio con varios paquetes puede devolver una publicación de otro componente. Verifica siempre el paquete, la versión y los cambios relevantes. La consulta es bajo demanda, no hay tarea programada ni actualización automática de herramientas.

## Guía de cuotas y análisis

Empieza en la terminal de tu proyecto, por ejemplo LexVox. Tras recargar el complemento, escribe `/agentforge quotas`. Si usas Claude sin CCAM, el panel puede listar las cuentas sin saber cuál está activa. Para tener Cuotas junto a General usa `/agentforge config` y pulsa Acceso hasta ver Cuotas. Para abrir el informe usa la ruta que imprime Claude Code. En otra PowerShell puedes abrir la última exportación local así.

```powershell
$ultimo = Get-ChildItem "$env:LOCALAPPDATA\AgentForge\reports" -Directory |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($ultimo) { Invoke-Item (Join-Path $ultimo.FullName 'index.html') }
```

Las utilidades Python de los apartados siguientes se ejecutan en PowerShell desde `F:\Apps\AgentForge`. Las preferencias de señales privadas solo afectan a Sesiones. El historial nuevo comparte los datos entre tus perfiles de Windows del mismo usuario. Para suspenderlo y purgarlo usa `python -I plugin/monitor.py settings days 0`. La consulta de cuotas mantiene la última caché. Los informes exportados, ensayos y propuestas tienen ciclos de vida independientes. Para desactivar todo el panel en el proyecto usa `/agentforge off`.

## Entrega 1 · Cuotas interactivas de CCAM

**Barras de consumo.** Desde el panel 2.0.0, cada cuenta con datos muestra una barra de cinco horas (`5h`) y otra semanal (`Sem`). La parte rellena indica el porcentaje consumido. La parte tenue representa el margen restante. En una terminal estrecha se colocan en filas independientes. Pulsa el nombre para mostrar los reinicios y los límites por modelo.

| Consumo | Aspecto |
|---|---|
| 0 a menos de 60 % | Verde |
| 60 a menos de 80 % | Amarillo |
| 80 a menos de 95 % | Acento de Claude, normalmente naranja |
| 95 a 100 % | Rojo |
| Desconocido | Guion, sin fingir un consumo del 0 % |

Para ver las barras en una sesión ya abierta, ejecuta `/reload-plugins --force` y luego `/agentforge quotas`. Si sigue cargada la versión anterior, reabre la sesión con el mismo perfil de CCAM.


Abre `/agentforge quotas` o pulsa Cuotas. Pulsa una cuenta para ver el consumo, las ventanas por modelo y los reinicios locales. ★ señala el perfil CCAM activo. Orden alterna seis criterios y se guarda por proyecto. Combinado utiliza el mayor consumo de ambas ventanas. El guion indica dato ausente. Actualizar reintenta la consulta. Renovar pide confirmación durante 30 segundos y afecta a todas las sesiones compatibles con `ccam usage --refresh`. Requiere Python 3.11+ y CCAM en PATH. Nunca cambia de perfil.

## Entrega 2 · Historial y muestreo compartido

Desde F:\Apps\AgentForge ejecuta `python -I plugin/monitor.py settings` para ver los valores. Añade `days 30` para la retención, `visible 60`, `active 300` o `idle 900` para los segundos de cada estado. `days 0` suspende el histórico y purga las muestras. `clear` borra el historial compartido, que volverá a crecer si sigue activo. Cierra las sesiones antes de borrar. La caché operativa es independiente. Los datos se guardan en `%LOCALAPPDATA%\AgentForge\monitor.sqlite`. El panel consulta tras el arranque y deja de programar consultas al cerrar Claude. No hay servicio residente.

## Entrega 3 · Estadísticas e informes locales

`/agentforge stats` resume siete días. `/agentforge report today`, `week` o `month` genera bajo demanda una carpeta en `%LOCALAPPDATA%\AgentForge\reports` con index.html interactivo, CSV y JSON. Sin argumento usa siete días. Abre el HTML en tu navegador y selecciona la cuenta. Las exportaciones conservan nombres reales y debes borrarlas aparte. El ritmo exige diez minutos de la misma ventana con reinicio conocido. No extrapoles a través de un reinicio.

## Entrega 4 · Eficiencia multidimensional

El informe incluye actividad.csv y una tabla interactiva. Agrupa por proyecto, tecnología inferida por archivos raíz, sesión, cuenta, especificación de la rama, índice de fase pendiente, agente, rol, modelo, esfuerzo, paralelismo al finalizar o control. Las etiquetas de fase y simultaneidad son aproximaciones. El tiempo de petición incluye espera. Coordinador incluye implementación y coordinación. Los tokens de caché no demuestran duplicación. Se guardan metadatos cada 30 segundos y al salir normalmente. Un cierre forzado puede perder el último lote. El historial es común al usuario incluso en modo de señales privadas.

## Entrega 5 · Recomendaciones locales con evidencias

Busca al pie del informe las señales por proyecto, tecnología y especificación. `python -I plugin/monitor.py limits` muestra los umbrales. Añade por ejemplo `repeat 5` para fijar cinco controles iguales o `turns 30` para exigir treinta peticiones. `coord` y `cache` son porcentajes. `parallel` divide los grupos de simultaneidad. Controles con igual etiqueta pueden examinar entradas diferentes. Las reglas proponen revisiones y experimentos, nunca eliminan pruebas.

## Entrega 6 · Experimentos supervisados y aislados

En la raíz de AgentForge crea un plan con `python -m audit.lab plan RUTA "objetivo" "criterios de calidad" 3600 100000`. Son segundos y tokens máximos por intento. Guarda el identificador de estudio. Ejecuta `python -m audit.lab prepare ESTUDIO sonnet medium 3 "pruebas por bloques"`. Tras tu autorización crea un worktree separado del mismo commit sin cambios locales. Anota el identificador de ensayo. No lanza modelos ni configura la sesión. Abre esa carpeta y ejecuta el perfil indicado solo si tienes presupuesto. Controla el límite durante el trabajo y detente al alcanzarlo. Registra el tiempo real, tokens comparables, errores, retrabajos, calidad y referencia con `python -m audit.lab record ESTUDIO ENSAYO 1200 80000 2 1 pass "informe A"`. Usa fail o unknown si procede. Repite con otro perfil y usa `python -m audit.lab compare ESTUDIO`. Solo compara resultados declarados dentro del presupuesto con calidad aprobada. No interrumpe procesos externos ni valida por sí mismo la evidencia. Para retirar un entorno limpio usa `git worktree remove RUTA` desde el repositorio de origen. Los metadatos quedan en experiments junto a la base local.

## Entrega 7 · Propuestas supervisadas y reversión

La versión identifica el panel y sus utilidades. Para revisar una recomendación del HTML ejecuta desde la raíz `python -m audit.proposals new RUTA_DATOS_JSON 1 RUTA_PROMPT_MD`. El número empieza en 1. Selecciona un original Markdown de las tres bibliotecas autorizadas. Se prepara un añadido de plantilla y se muestra la diferencia. Revisa si duplica una instrucción existente. Usa `python -m audit.proposals show ID`, `discard ID`, `apply ID` o `revert ID` con el mismo prefijo. Aplicar y revertir exigen confirmación y coincidencia de la versión original. Las versiones completas se guardan en la carpeta privada proposals. Para evaluar, usa `python -m audit.proposals evaluate ID ESTUDIO ENSAYO_ANTES ENSAYO_DESPUÉS` con dos ensayos comparables, uno anterior y otro posterior a la aplicación. Comprueba manualmente qué versión se utilizó. El informe no garantiza causalidad.

## Medir contexto y mensajes

Consulta [cómo activar la captura, interpretar los tamaños y preparar encargos por función](docs/CONTEXTO.md). La sección aparece en Rendimiento cuando haya actividad compatible desde la recarga del complemento.

## Elegir modelo y esfuerzo

En [Rendimiento](http://127.0.0.1:18743/) elige el proyecto y busca **Modelos y esfuerzo**. Para empezar prueba 7 días. Si hay pares comparables, cambia la prioridad entre calidad, velocidad y ahorro de tokens. Los resultados son propuestas de ensayo. El selector no cambia las sesiones.

La [guía de modelos y esfuerzo](docs/MODELOS.md) incluye el encargo para el coordinador, los comandos para clasificar y registrar intentos y los límites de la comparación. Los controles repetidos son candidatos a automatización, sin prescindir de la verificación.

## Comparar equipos

Abre [Rendimiento](http://127.0.0.1:18743/), busca el proyecto y selecciona 24 horas o 7 días. En **Equipo** lee primero los tokens por función, después las peticiones solapadas y por último los pares aceptados. Si faltan pares, mantén la configuración. Para consultar la primera observación diaria usa `agentforge ask paralelismo --project MiProyecto --research`.

La [guía de comparación](docs/DIAGNOSTICO.md#equipo-y-paralelismo) explica las condiciones para medir diferencias y las limitaciones de los datos.

## Diagnóstico periódico

Con `agentforge resources serve` activo, abre [Rendimiento del equipo](http://127.0.0.1:18743/) y elige el periodo dentro de cada proyecto. Prueba 30 minutos para investigar un fallo reciente y 7 días para comparar con la semana anterior. Si la página ya estaba abierta, recárgala.

Para proyectos con guardia local compatible hay un [piloto reversible de Playwright](docs/DIAGNOSTICO.md#piloto-reversible-con-guardia-local). Se activa por proyecto. Los [avisos de selección](docs/DIAGNOSTICO.md#avisos-de-selección) incluyen una instrucción reutilizable para los agentes.

Consulta [cómo leer los resultados, pausar el análisis y activar el registro opcional de intentos](docs/DIAGNOSTICO.md). Una orden fallida puede contener muchas pruebas. Las observaciones diarias quedan en el equipo y requieren revisión antes de cambiar el arnés.

## Rendimiento del equipo y esperas

El observador es opcional, funciona independientemente del Mod y no necesita una cuenta de IA. El panel 2.1 sigue funcionando sin él. Abre PowerShell en la carpeta de AgentForge. Comprueba con `python -I -c "import psutil"` que el intérprete ve la dependencia. Si falta, instala `python -m pip install -r requirements-observer.txt` en tu entorno de proyecto.

```powershell
python -I agentforge.py resources add 'Z:\LexVox'
python -I agentforge.py resources list
python -I agentforge.py resources serve
```

Abre [Rendimiento del equipo](http://127.0.0.1:18743/). Si ya está activo solo tienes que abrir el enlace. Para revisar otro proyecto, repite el alta cambiando la ruta. Se distinguen carpetas homónimas mediante etiquetas. Si falta `.local/arnes/ejecuciones-v2.csv` no habrá historial de Cargo. Las nuevas peticiones observadas por el complemento 2.3 en Claude Code se agrupan por la raíz registrada. Los datos antiguos conservan su etiqueta.

En Claude Code ejecuta `/reload-plugins --force` y luego `/agentforge`. Si conservas la versión anterior, vuelve a abrir Claude con el mismo perfil. Pulsa **Recursos** y **Actualizar lectura**. Se lee SQLite al entrar y al pulsar el botón. El dashboard se actualiza cada diez segundos mientras está a la vista.

**Para investigar una espera** elige la ventana de dos horas. Compara los minutos de espera acumulados de todas las órdenes con los minutos en los que al menos una esperaba. Un agente pudo hacer otro trabajo durante ese tiempo. El filtro utiliza la hora de inicio de la ejecución y conserva su espera previa entera. Solo se importan órdenes ya registradas al terminar.

El panel de carga separa CPU, memoria y tráfico de disco en MiB/s. Cargo y rustc son cantidades de procesos globales distintas. Un Cargo puede ejecutar pruebas sin estar compilando. El umbral del 90 % sirve para comparar grupos. En observación el sistema no interviene ni repite pruebas. Consulta Gestión de recursos en Windows para la regulación opcional. Una salida distinta de cero requiere diagnóstico. Una repetición con el mismo texto truncado puede corresponder a otro commit.

Para consultar desde otra terminal, actualizar manualmente o detener el observador usa los siguientes comandos según necesites.

```powershell
python -I agentforge.py resources refresh
python -I agentforge.py resources report --hours 2
python -I agentforge.py resources report --start 2026-12-17T10:24 --hours 2
python -I agentforge.py resources stop
```

La parada conserva el histórico y no interrumpe agentes. Para reanudar, vuelve a ejecutar `resources serve`. El inicio automático se gestiona en Configuración. Para apartar una carpeta de futuras lecturas usa `python -I agentforge.py resources remove 'Z:\LexVox'`. Los datos históricos quedan locales. No reutilices el mismo nombre para otra carpeta.

**Privacidad y límites.** El dashboard escucha únicamente en 127.0.0.1, sin autenticación entre usuarios locales. No lo compartas mediante un proxy. Los registros y rutas se guardan en `%LOCALAPPDATA%\AgentForge\resources.sqlite`. No se guardan las órdenes completas. La huella de la orden no constituye anonimización. El observador comprueba cada 30 segundos un límite preventivo de 128 MiB para los archivos de esta base y se detiene sin borrar históricos. No realices importaciones manuales masivas. La monitorización ordinaria no solicita inferencias de IA.

## Herramientas opcionales de la línea 3

Desde la raíz del repositorio puedes ejecutar `pwsh -STA -File .\tools\AgentForge-Tray.ps1`. El icono indica si responde el servicio, muestra la dirección local y permite detener la observación. Salir del icono mantiene el servicio existente. El inicio del observador sigue siendo explícito.

Consulta los [ensayos reproducibles](docs/ENSAYOS.md) para simular una cola, comparar estrategias por pares e identificar escenas afectadas por un cambio. Todos los ejemplos son ficticios.

Con GitHub CLI configurada, `python -m audit.releases spec-kit playwright tauri` consulta la última publicación estable marcada por cada repositorio. Usa `--ack` para recordar esas etiquetas como vistas tras revisarlas. La comparación es con la etiqueta reconocida localmente. En repositorios de varios paquetes hay que verificar el componente afectado. No se actualizan herramientas ni se programa una tarea periódica.

Los anexos de observación para [Tauri](integrations/plantillas/Tauri-rendimiento.md), [SvelteKit](integrations/plantillas/SvelteKit-rendimiento.md) y [Wails](integrations/plantillas/Wails-rendimiento.md) son propuestas para revisar antes de incorporarlas al flujo del proyecto. Sustituye el marcador de ruta por la carpeta de AgentForge. Las plantillas originales siguen intactas.

## Gestión de recursos en Windows

Abre [Rendimiento](http://127.0.0.1:18743/) y selecciona el modo. Se guarda por usuario y se recupera tras reiniciar. Una instalación nueva empieza en **Observación**, que simula el modo equilibrado. El interruptor de inicio con Windows permite activar o desactivar el arranque del observador para este usuario sin administrador. **Máximo rendimiento** desactiva la regulación y devuelve a normal las prioridades que cambió el observador. Ningún modo aumenta la prioridad por encima de normal.

La tabla describe proyectos con prioridad normal.

| Modo | Bajar prioridad desde CPU | Aplazar por CPU | RAM usada | Disco MiB/s |
|---|---:|---:|---:|---:|
| Equilibrado | 80 % | 90 % | 90 % | 300 |
| Interactivo | 65 % | 90 % | 85 % | 200 |
| Conservador | 50 % | 70 % | 80 % | 100 |

En Interactivo, los proyectos en segundo plano pasan a prioridad inferior al 50 % de CPU, baja al 65 % y espera al 80 %. Para los normales los umbrales son 65, 80 y 90 %. Los preferentes bajan al 80 % y pasan a baja y espera al 95 %. RAM y disco afectan a todos los niveles.

La presión debe mantenerse al menos 6 segundos entre muestras. La recuperación exige 15 segundos por debajo del umbral con margen de 5 puntos de CPU, 3 de RAM y 20 % del caudal de disco. El tráfico de disco es una aproximación y puede ser alto en una unidad rápida sin que esté saturada.

Se reduce la prioridad de normal a inferior a normal o baja para Cargo, rustc y tareas reconocidas de compilación o pruebas del usuario del observador, con directorio de trabajo dentro de un proyecto registrado y un antecesor claude.exe o codex.exe del mismo usuario. La identificación por nombre y carpeta es heurística. Puede omitir agentes lanzados mediante otros intérpretes y procesos breves entre muestras. El panel muestra los candidatos actuales. La prioridad depende de la CPU global y no limita el porcentaje que puede consumir un proceso.

Al recuperar margen, cambiar a observación o detener con `python -I agentforge.py resources stop`, el observador intenta restaurar cada proceso que siga vivo con la prioridad asignada. Si se fuerza el cierre del observador, pueden conservarla hasta salir. No se termina ninguna compilación.

En **Resumen** puedes ordenar los proyectos por tokens totales de entrada y salida, llamadas, fallos de verificación y última actividad. El punto verde indica actividad de hasta 30 minutos; naranja, una verificación sin resolver; rojo, repetición del mismo comando en la misma rama durante 24 horas; gris, ausencia de actividad. Los proyectos sin actividad durante 14 días se consideran inactivos salvo que estén fijados. La pestaña y el periodo se recuerdan en el navegador.

Cada proyecto admite prioridad **preferida**, **normal** o **segundo plano**, permanente o durante 1, 2, 4 u 8 horas. Cuatro horas es la duración inicial. Puedes restablecerla y marcar varios proyectos como preferidos. Estos controles son cooperativos y solo afectan a procesos o esperas compatibles y no reservan capacidad.

Las alertas locales avisan de CPU alta sostenida, memoria crítica, errores sin resolver repetidos o fallo detectable del observador. Se agrupan por incidente hasta su recuperación. No sustituyen la supervisión ni detectan todos los fallos.

### Espera opcional antes de lanzar una tarea pesada

Desde la carpeta del proyecto, con el observador en marcha, el coordinador puede ejecutar en PowerShell lo siguiente.

```powershell
python -I F:\Apps\AgentForge\agentforge.py resources wait 'ProjectLabel'
if ($LASTEXITCODE -eq 0) { cargo build }
```

La etiqueta es opcional. Sin ella se usa la carpeta actual. La espera se aplica si se alcanza cualquiera de los tres umbrales de aplazamiento. Devuelve error tras 120 segundos de espera o si falta el observador o una muestra reciente. En observación deja pasar la tarea con una lectura válida. Los comandos que no consultan esta señal arrancan como siempre. No reserva capacidad entre lanzamientos simultáneos. Mantén las guardias y verificaciones existentes.

### Procesos de Windows por proyecto

Abre la pestaña individual para consultar la última muestra, independiente del periodo histórico. El PID permite localizar la fila en Detalles del Administrador de tareas y comparar la columna Prioridad base. La CPU se calcula entre dos lecturas del mismo proceso respecto al total de procesadores lógicos. La primera lectura muestra un guion. La RAM corresponde al conjunto de trabajo en MiB y puede incluir memoria compartida.

Se muestran procesos del usuario cuya carpeta de trabajo pertenece al proyecto. Si hay raíces anidadas se toma la más específica. Deno, Java y esbuild se muestran en solo lectura. Una carpeta coincidente no demuestra que un agente haya iniciado el proceso. Solo se regulan procesos con agente verificado. La prioridad inicial es la primera observada durante el seguimiento o la anterior al cambio de AgentForge. Estos datos se mantienen en memoria y no se guardan argumentos ni rutas en la tabla.

### Tareas adicionales y protección de memoria

El observador distingue órdenes explícitas de compilación y pruebas de Node (Vite, Tauri, Next, TypeScript, Vitest, Jest, Playwright y node --test), Python (-m pytest, unittest y build), Go, dotnet y Bun. Solo reconoce algunas formas de invocación. En estos ejecutables, los servidores de desarrollo detectados, las sesiones de vigilancia y las órdenes desconocidas quedan en solo lectura. Los argumentos se examinan localmente sin registrarlos.

Cada proyecto muestra la duración acumulada y la espera de verificaciones fallidas por familia. Una repetición fallida requiere un fallo anterior de la misma rama y orden registrada sin éxito intermedio en la ventana. No mide tiempo ahorrable ni identifica la causa.

Con tres lecturas ascendentes separadas por un máximo de seis segundos cada una, al menos tres segundos de historial, un aumento mínimo de seis puntos y uso del 70 % o mayor, se proyecta la tendencia ocho segundos. Si alcanza el 95 %, se activa la espera preventiva. Se activa también de inmediato al alcanzar el 95 % real o quedar como máximo 1 GiB disponible. Se recupera tras 15 segundos con margen de tres puntos por debajo del umbral del modo y al menos 1,5 GiB disponible. La alerta de Windows se reserva para una lectura crítica real. El panel muestra también la anticipación.

La espera afecta a coordinadores que usan resources wait, incluidos proyectos preferentes. Observación simula y Máximo rendimiento solo informa. No se suspenden procesos ni se libera memoria de aplicaciones en marcha.

### Paralelismo de Cargo

El panel muestra el número de procesos rustc del ordenador, las reservas vivas y el máximo estimado para la siguiente invocación. Desde la carpeta de un proyecto registrado puedes consultar la estimación y lanzar una compilación con su entorno limitado.

```powershell
python -I F:\Apps\AgentForge\agentforge.py rust --plan
python -I F:\Apps\AgentForge\agentforge.py rust cargo build
```

El lanzador conserva la salida y el código de la orden. También admite un ejecutable que inicie Cargo, por ejemplo `agentforge rust node scripts/verify.mjs`. No anides lanzadores ni sustituyas guardias obligatorias. En LexVox utiliza la guardia habitual una vez instalado el adaptador. Las órdenes ordinarias de Cargo y los procesos ya iniciados mantienen su configuración.

En modo Interactivo, AgentForge dedica como máximo la mitad de los procesadores lógicos a los trabajos gestionados, con un máximo de cuatro por lanzamiento. Equilibrado dedica dos tercios, hasta seis, y Conservador un tercio, hasta dos. En equipos pequeños se admite al menos un trabajo si hay memoria suficiente. Observación simula y Máximo rendimiento deja la orden sin ajuste.

El cálculo reserva el 18 % de la RAM en Interactivo, el 15 % en Equilibrado y el 22 % en Conservador, con un mínimo de 2 GiB en equipos de 8 GiB o más. Estima hasta 2 GiB por trabajo. Es una heurística, no un límite físico de RAM. Para evitar asignaciones simultáneas descuenta tanto los rustc activos como las reservas de procesos vivos, aunque puedan solaparse. Se comprueba PID y hora de creación y se ignoran las reservas de procesos terminados.

Si no hay capacidad o el proyecto está en espera, el lanzador vuelve a comprobar cada dos segundos y devuelve 4 al agotar 120 segundos. Selecciona CARGO_BUILD_JOBS al iniciar el proceso hijo sin modificar el entorno global. Respeta valores inferiores del entorno y de build.jobs en las configuraciones locales habituales. Los argumentos explícitos -j o --jobs y herramientas que sustituyan el entorno pueden prevalecer. El límite se aplica a una invocación de Cargo. No controla los hilos de las pruebas ni suma automáticamente varios Cargo paralelos iniciados por un único script.

### Adaptador local de LexVox

Desde AgentForge, el siguiente par de órdenes permite activar o revertir la integración de la guardia local v3. Ejecuta solo la que corresponda.

```powershell
python -I integrations/lexvox/cargo_jobs.py Z:\LexVox
python -I integrations/lexvox/cargo_jobs.py Z:\LexVox --undo
```

La primera conserva una copia .ps1.pre-agentforge-jobs junto a la guardia. El instalador comprueba que Git ignore el archivo y evita sobrescribir cambios externos al revertir. Cada guardia debe ejecutarse en su propio pwsh -File. Para órdenes directas de compilación o pruebas de Cargo, el adaptador consulta el presupuesto después de adquirir el turno local. Si el observador no responde, usa un trabajo. Se mantienen los controles de disco, slots y registro. Playwright y las demás órdenes no solicitan reserva.

### Lectura de las gráficas y navegación

En Rendimiento, coloca el puntero sobre una barra del historial de CPU o pulsa sobre ella. El recuadro muestra el porcentaje y la fecha y hora locales de la muestra, incluidos los segundos. La posición corresponde a la muestra registrada, aunque los intervalos entre barras varíen. Usa Tab para enfocar el gráfico, las flechas para recorrerlo, Inicio y Fin para ir a los extremos y Escape para cerrar el recuadro. Las barras de CPU y RAM de las tarjetas muestran la lectura más reciente.

Al elegir Resumen o cualquier pestaña de proyecto se cierra Configuración. El filtro de carpetas permanece disponible al volver a abrirla y no restringe las pestañas.

### Documentalia

Para el proyecto registrado como Documentalia se lee el historial de la raíz en `.local/verification/runs.jsonl`. Solo se incorporan los resultados PASA y FALLA del benchmark completo y de sus variantes conocidas. Las entradas EN_CURSO y los controles documentales independientes no cuentan como ejecuciones. La familia benchmark agrupa la puerta completa. AgentForge muestra su duración redondeada al segundo, el resultado y la espera anterior al comienzo, sin importar textos de tareas ni salidas de herramientas. Los registros antiguos sin waitSeconds figuran con espera cero por falta de medición. La comparación de recuperaciones usa la misma variante de la orden, sin exigir que el código sea idéntico.

Para previsualizar la puerta de Documentalia usa `wails3 task benchmark:plan` en la raíz correspondiente. Al ejecutar la puerta real, el arnés consulta el observador y serializa las ejecuciones entre los worktrees que incorporan el cambio.

23 de diciembre de 2026 · [Centro de modelos y vigilancia local](docs/politicas/README.md). Inventario diario, pausa y resumen semanal. Los controles de cuota y pilotos se prueban en aislamiento. Las llamadas experimentales a modelos siguen bloqueadas.
