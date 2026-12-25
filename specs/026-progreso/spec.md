# 026 · Progreso común para proyectos Spec Kit

25 de diciembre de 2026. Alcance aprobado por el propietario.

## Decisión

El panel deja de depender de `progreso.ps1`. Lee `specs/<especificación>/tasks.md` con las mismas reglas en todos los proyectos. Sustituye la vista combinada, que solo reconocía el script de LexVox y elegía la copia con más marcas.

## Aceptación

1. Contar todas las casillas fuera de bloques de código, con o sin identificador T. La presencia o el contenido de `progreso.ps1` no altera el resultado.
2. La cifra procede de la carpeta principal del repositorio, también si la sesión está abierta en un worktree. Sin Git legible se cuenta la carpeta abierta.
3. Mostrar aparte las tareas marcadas en worktrees que no han llegado a la principal. Contar cada tarea una sola vez. Excluir las que ya estaban marcadas en el antepasado común, porque indican una reapertura en la principal.
4. Mostrar las especificaciones sin `tasks.md` como «Sin tareas todavía», sin alterar el porcentaje ni avisar de error.
5. Un fallo de Python o de Git no oculta el recuento. Las copias y el avance de hoy quedan sin confirmar.
6. No ejecutar ni modificar scripts de los proyectos. No escribir en ellos.

7. Si la carpeta principal no tiene commits propios y va por detrás de su rama remota ya descargada, contar esa rama e indicarlo. Leer de la carpeta los `tasks.md` con cambios sin commit. Ante un fallo pasajero conservar la cifra anterior. No ejecutar `git fetch` ni `git pull`. Añadido tras observar LexVox: 896 de 1542 en la carpeta y 1961 de 2118 en `origin/main`.

## Alternativas descartadas

- Copia con más marcas: puede dar por hecha una tarea reabierta.
- Ampliar la detección a más variantes del script: mantiene la dependencia.

## Riesgos y reversión

Sin identificador T, cambiar el texto de una tarea la convierte en otra para el avance de hoy y las copias. Las ramas sin worktree no se consultan. La rama remota solo está tan al día como su última descarga. Se retiran la línea comparativa de origin/main y la referencia diaria tomada de `history.jsonl`. Para revertir, recuperar la versión 2.5.2 con Git y recargar el plugin.
