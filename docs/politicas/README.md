# Revisar la política de selección

Abrir [la matriz](MATRIZ.md) y consultar los [límites de cada proyecto](AUDITORIA.md). En la raíz de AgentForge, ejecutar lo siguiente para abrir un servidor temporal exclusivo de simulación. Copiar en el navegador la dirección que imprime y cerrar con Ctrl+C.

    python -I agentforge.py recommend --preview

Cuando el observador habitual cargue la nueva versión, se podrá acceder desde Rendimiento → Centro de modelos. Para reproducir propuestas en la terminal y regenerar la matriz se pueden usar estos comandos.

    python -I agentforge.py recommend --project Documentalia --task implementacion --tech Go
    python -I agentforge.py recommend --project Documentalia --title "Revisar migración de permisos"
    python -I agentforge.py recommend --project AgentForge --task interfaz --provider OpenAI
    python -m audit.policy --render

La sugerencia por título estima tarea, dificultad y riesgo mediante palabras clave. No incluir contenido privado en la línea de comandos. Las demás condiciones se declaran manualmente. El primer valor de cada dimensión en el JSON es el supuesto inicial. La capacidad suficiente es una hipótesis de simulación. Laboratorio es ficticio. Los proyectos no tienen una versión activa de esta política.

## Cómo interpretar las opciones

El orden propone qué estudiar primero entre las opciones permitidas. Las tareas pequeñas de documentación y pruebas requieren alcance puntual, dificultad baja, riesgo bajo o trivial, contexto acotado y prueba automática. En caso contrario se usa el perfil de integración o el complejo. Una reversión difícil eleva el riesgo a alto y una irreversible a crítico. Arquitectura y trabajo de riesgo alto o crítico llevan revisión independiente, salvo cuando ya se está simulando la propia revisión. La misma familia puede aparecer en dos sesiones. Para RealTime-Translate, OpenAI se limita en este borrador al diagnóstico de lectura. La actuación real sigue bajo las normas de cada proyecto.

## Operación local

El observador actualizado sirve [Centro de modelos](http://127.0.0.1:18743/models). Mientras siga en ejecución una versión anterior, el comando siguiente ofrece un [centro temporal](http://127.0.0.1:18744/models) que se cierra cuando detecta la parada o actualización del observador. No instala nada.

    python -I agentforge.py model-center

La vista previa aleatoria sirve para pruebas de interfaz. No programa trabajo. Todos los paneles comparten la pausa real de Experimentos. La pausa persiste al reiniciar y no afecta a la monitorización de rendimiento. La vigilancia se ejecuta en un proceso de prioridad inferior a la normal, una vez al día cuando hay una muestra reciente, sin retención del gobernador, compilación ni presión de memoria. Como límites conservadores iniciales se usan CPU inferior al 30 % (45 % entre medianoche y las siete), RAM inferior al 75 % y disco por debajo de 40 MiB/s. La vigilancia se aplaza si falta información. En el centro temporal se exige además que no haya procesos bajo intervención del gobernador.

El inventario compara identificadores mencionados en el [historial oficial de Claude Code](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md), los [modelos de OpenAI](https://developers.openai.com/api/docs/models) y la [CLI de Antigravity](https://antigravity.google/docs/cli/headless/). Solo se consultan URL públicas fijas y versiones locales. La primera lectura establece la referencia. Los listados pueden incluir identificadores antiguos y omitir lanzamientos. Un error de red no se interpreta como una retirada. Una ausencia de un identificador conocido genera un aviso para investigar. No se descargan modelos ni se instala software.

El apartado Histórico conserva a la vista ocho informes. La primera ejecución de cada semana resume los últimos siete días. El almacenamiento privado usa experiments.sqlite en la carpeta local del monitor. Windows recibe un aviso semanal y puede silenciarlo. Experimentos conserva por proyecto y familia el último recuento positivo de verificaciones fallidas con su fecha. Las propuestas se generan mediante plantillas, sin transcripciones ni comandos. No demuestran un defecto. Las cuatro prepruebas validan ocho respuestas de referencia y controles negativos. No sustituyen la ejecución de los ensayos de ingeniería.

## Límites y controles pendientes

1. Matriz aprobada para experimentación el 23 de diciembre. Antes de probar un perfil confirmar el ID real, esfuerzo, permisos y cuota. Las tarifas públicas no determinan el coste de suscripción.
2. Preparar copias aisladas y casos repetibles para los cuatro ensayos. Fijar base, herramientas, oráculo y contrato. Alternar el orden de los intentos y cegar la revisión. Registrar cierres según [el comparador](../MODELOS.md). Rechazar cualquier regresión crítica. Conservar el perfil anterior si la evidencia es insuficiente.
3. La detección de identificadores es automática. Quedan pendientes el contraste autónomo de evaluaciones independientes, los adaptadores de cuota con garantía de límite, la integración de resultados reales y la aplicación de pilotos. El catálogo aprobado permanece separado de las novedades. No hay ejecución de agentes ni gasto desde esta interfaz.
4. Antes de adoptar, presentar por proyecto la versión previa, versión candidata, excepciones, evidencia, coste total y condiciones de retorno. Aplicar solo con aprobación explícita, conservar sesiones abiertas y restaurar la versión fijada ante regresiones. Para deshabilitar la simulación cambiar el campo simulate a false. La caducidad de un mes es provisional.


## Simular la vigilancia de un piloto

Desde PowerShell, en la raíz del repositorio, este caso devuelve la recomendación de revertir.

    '{"risk":"medio","pairs":10,"acceptance_drop_pp":11}' | python -m audit.pilot

Usar solo pares comparables. Los mínimos de 3, 5, 10, 20 y 30 pares son provisionales y no constituyen una prueba de significación. El evaluador requiere que quien prepara los datos indique si hay contradicciones y si el aumento del consumo es sostenido. Expresar consumo como variación porcentual por entrega aceptada, incluidos reintentos y revisiones. Un ahorro se introduce con signo negativo. El descenso de aceptación se expresa en puntos positivos. Los fallos graves y críticos deben ser atribuibles al cambio. Un incidente de infraestructura se investiga por separado. La respuesta es una simulación sin efectos sobre ningún arnés.


## Reservas y comparación hasta aceptación

El motor de reservas distingue unidades de una ventana conocida y tokens diarios con cuota desconocida. Las reservas abiertas retienen su importe completo y bloquean nuevas ejecuciones del proveedor. Una reserva debe incluir entrada, salida, revisión y todos los reintentos. Para cuota desconocida se propone aumentar un escalón por cada siete días saludables verificados hasta el máximo autorizado. El 5 % exige excedente confirmado. Si no puede garantizarse el consumo máximo de antemano, el adaptador debe permanecer bloqueado. Ninguna CLI de modelo está conectada al ejecutor.

Para probar el comparador se puede ejecutar desde la raíz la suite aislada.

    python -m unittest discover -s tests -p test_experiments.py
    python -X utf8 tests/models_browser.py

El comando python -m audit.trials lee JSON por entrada estándar. Recibe risk y rows en orden temporal. Cada fila identifica project, task, base, category, unit y controls. baseline y candidate incluyen profile, checks, accepted, quality, units, seconds y attempts. Las unidades y tiempos cubren todo el trabajo hasta la aceptación. No mezclar proveedores con unidades distintas ni filtrar entregas desfavorables. El comparador rechaza muestras abiertas y duplicados. Se propone considerar sostenido un aumento superior al 20 % en los tres últimos pares y en el agregado, con muestra suficiente. El módulo permite ensayar cambios de fase, sin persistir aprobaciones ni escribir en arneses.
