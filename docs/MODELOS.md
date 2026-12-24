# Modelos y esfuerzo

22 de diciembre de 2026 · [Matriz de selección candidata](politicas/MATRIZ.md) y [simulador local](politicas/README.md). El 23 de diciembre se aprobó la matriz para experimentación y se verificó la simulación de reversión. Sin despliegues ni gasto experimental.

En [Rendimiento](http://127.0.0.1:18743/) elige el proyecto y un periodo. **Modelos y esfuerzo** muestra qué intentos tienen clasificación, las devoluciones o rechazos conocidos y los pares comparables. Si hay pares aparece un selector de prioridad. Cada proyecto conserva su elección mientras la página esté abierta. Las opciones no cambian modelos ni ejecutan agentes.

## Instrucción para el coordinador

Antes de empezar, clasifica la tarea por tecnología, tipo de trabajo, dificultad y riesgo. Usa el mismo vocabulario para tareas equivalentes. Conserva los controles y la revisión base. Vincula cada ejecución con el intento correspondiente, incluidos los revisores. Al cerrar, registra el veredicto real y el número de rondas de corrección solicitadas. Registra cero solo si sabes que no hubo ninguna. Omite el dato si lo desconoces. Archiva también las devoluciones y los rechazos.

### Ejemplo de registro

Desde la raíz de AgentForge, con un proyecto que ya emite trazas compatibles, puedes solicitar una propuesta local para un título. La sugerencia usa palabras clave. Revisa la clasificación antes de aplicarla. El título no se guarda en la base de AgentForge.

```powershell
'Actualizar el manual de instalación' | python -m audit.models
```

Para iniciar un intento usa el nombre registrado del proyecto, la especificación, el identificador de tarea, el hash completo de la revisión inicial, el número de intento y los controles exigidos. Este ejemplo presupone que has definido las variables de PowerShell de tu proyecto.

```powershell
$base = git -C $raiz rev-parse HEAD
$id = python -m audit.record piloto begin $proyecto $spec T001 $base 1 unit integration --technology Tauri --work interfaz --difficulty media --risk medio
```

Durante el trabajo usa las operaciones link y check del [registro de intentos](../MANUAL.md). Las órdenes siguientes solo son apropiadas si la entrega fue aceptada tras una ronda de corrección. La base de modelos debe contener las ejecuciones y peticiones vinculadas al diario.

```powershell
python -m audit.record piloto close $id aceptado --rework 1
$diario = python -m audit.record piloto path
python -m audit.trace $diario --db $baseModelos --archive
agentforge resources analyze
```

El último comando adelanta el corte periódico de todos los proyectos. El panel por sí solo no genera esta trazabilidad. Los intentos históricos sin etiquetas siguen disponibles para las métricas anteriores.

## Qué significa la recomendación

Cada par compara la misma tarea, proyecto, especificación y revisión. Se mantienen los requisitos, nombres de controles ejecutados, tamaño del equipo, pico de concurrencia y perfiles de los demás participantes. Cambia el modelo, proveedor o esfuerzo de una función. A y B siguen un orden estable, sin jerarquía implícita. Si cambian varias propiedades a la vez, la comparación describe el perfil completo.

Se excluyen grupos con intentos rechazados o incompletos conocidos en la ventana. Se exige duración, aceptación, medición completa, perfiles identificados y rondas declaradas. El corte archivado y el cierre deben estar dentro del periodo. Se cuenta un par por tarea y base para cada combinación. Los proyectos registrados aportan evidencia solo después de formar los pares dentro de cada proyecto y cuando hay al menos un par local compatible. Se agrupan por clasificación, equipo, pico y controles requeridos.

| Prioridad | Cuándo se propone ensayar una opción |
|---|---|
| Calidad, predeterminada | Menos controles fallidos o rondas de corrección |
| Velocidad | Menor tiempo hasta la aceptación |
| Ahorro de tokens | Baja alguna categoría y ninguna aumenta |

Ninguna prioridad admite un empeoramiento de fallos o correcciones en la comparación favorable. Se exigen medianas favorables y coincidencia en al menos dos tercios de los pares, con un mínimo de tres pares y dos locales. Son umbrales iniciales de exploración, sin garantía estadística. Para riesgo alto se mantiene el perfil actual. Las cifras muestran medianas de B menos A. El tiempo incluye esperas. Los tokens no se convierten en dinero. La prioridad de calidad no detecta defectos posteriores a la entrega.

Antes de cambiar una regla, contrasta la señal en el laboratorio con presupuesto acordado y el mismo criterio de aceptación. No repitas trabajo de producción solo para alimentar el panel.

## Controles repetidos

El diagnóstico agrupa verificaciones correctas con la misma huella de rama y orden. Muestra las cinco familias con más ejecuciones en grupos de tres o más. Pueden corresponder a revisiones distintas o estar ya automatizadas. Examina si un script puede ejecutar y resumir el procedimiento conservando el código de salida, la guardia, los controles y la revisión de fallos. La repetición por sí sola no acredita gasto de IA.
