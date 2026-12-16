# 002 · Panel de observación de Claude Code

**Alcance aprobado en las decisiones 47 a 52.** El usuario abre Claude Code desde su aplicación. Conserva los prompts manuales y el lector de PowerShell. No es necesario instalar componentes en cada aplicación.

## Aceptación

- Abrir una sesión interactiva en una raíz Spec Kit o una subcarpeta y pedir la colocación del panel sin solicitar foco. No abrirlo automáticamente en una carpeta vacía sin preferencias.
- Resolver la rama y reconocer worktrees por el directorio Git común. Limitar el recuento al árbol local. Identificar las especificaciones sin tareas y los errores de lectura.
- Responder a cambios de pestaña y a /agentforge refresh. Permitir off y on persistentes por raíz en el almacén del plugin.
- Mostrar llamadas activas de Agent y AskUserQuestion y el estado de comandos reconocibles. Conservar respuesta y permisos nativos. No enviar prompts, respuestas ni contenido de herramientas a servicios externos.
- Distinguir llamadas de subagente de procesos reales y marcas de tareas de pruebas superadas. Tratar resultados indirectos o en segundo plano como señales incompletas.
- No invocar modelos para pintar el panel. El comando anterior /agentforge:status es una skill con un recorrido diferente.

## Diseño

El Mod recibe eventos de la terminal y usa fs, process, store, clock y ui de Claude Code. La lectura diferida evita esperar al inventario completo antes de recibir el primer prompt. El único comando externo del Mod es git rev-parse con parámetros fijos y ruta de trabajo. El almacén conserva la preferencia por ruta. La actividad no se persiste. El panel no contiene instrucciones de migración automática.

La biblioteca y las reglas de L1 a L4 siguen bajo revisión. Esta fase cubre desactivación y visualización. No instrumenta los arneses de los proyectos ni actualiza sus políticas.

## Verificación

- [x] Probar llamadas interactivas y sin interfaz, apertura automática y navegación con claude plugin test.
- [x] Simular preguntas, llamadas a subagentes, prueba correcta y error en ancho reducido.
- [x] Comprobar preferencias de encendido y apagado en el almacén simulado.
- [x] Contrastar el lector del Mod mediante adaptadores locales con las dos aplicaciones de referencia.
- [x] Instalar a nivel de usuario desde agentforge-local y validar la copia instalada.
- [ ] Confirmar posición, redimensionado, interacción con /diff y señales de herramientas en la terminal real del usuario. La primera sesión de prueba pidió confianza en la carpeta y no se aceptó automáticamente.
