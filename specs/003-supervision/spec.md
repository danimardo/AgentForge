# 003 · Supervisión del equipo desde el terminal

Decisiones 53–66. Versión 0.3.0 del complemento. La versión del complemento es independiente del calendario del framework.

## Criterios de la primera entrega

- [x] Identificar el coordinador, consultar el registro nativo de subagentes y distinguir el estado observado de una solicitud de delegación. Priorizar lastRequest para modelo y esfuerzo. No inferir el esfuerzo de la política del proyecto.
- [x] Indicar el agente superior cuando exista una relación observable, el identificador de tarea si está en la descripción y un historial local acotado. Permitir abrir una ficha sin publicar el encargo.
- [x] Separar el progreso de casillas global de una especificación seleccionada. Hacer coincidir ramas por nombre exacto. Mostrar la primera sección incompleta como pendiente.
- [x] Mostrar un control reconocido, su estado y su duración. No asignar una disponibilidad de escritorio ni porcentaje sin fuente.
- [x] Mantener una banda informativa durante actividad observable sin reemplazar la configuración de Claude HUD.
- [x] Contar entrada, salida, lectura y escritura de caché por emisor desde la carga si llegan señales de turn.step. Conservar el flujo de respuestas intacto.
- [x] Adaptar el menú al ancho. Ofrecer un acceso prioritario, ocultación de bloques y última pestaña opcional. Conservar ajustes por raíz.
- [x] Probar señales recientes voluntarias dentro de un mismo almacén de complementos. Verificar que la vista privada no escriba estas señales.
- [x] Validar el registro del Mod, las instalaciones convencional y CCAM, el arranque en LexVox y las pruebas sintéticas con Claude Code.

## Contrato de lectura

El estado de cada agente procede de agent.list. Una llamada Agent y un agente activo tienen vidas diferentes. El identificador corto solo es local. Cuando el registro deja de observar una fila activa se marca sin confirmar. Los valores durante una prueba simulada acreditan el comportamiento del lector, no que todos los entornos entreguen las mismas señales.

Se realiza una lectura de agentes cada cinco segundos y aproximadamente cada dos durante actividad observable. La interfaz actualiza duraciones localmente. Los cambios detectables de tasks.md o rama solicitan una actualización agrupada. Los cambios realizados fuera de esta sesión requieren Actualizar. No se envían datos a OpenObserve. La vista de sesiones utiliza el almacén local del plugin y su disponibilidad depende de los perfiles que comparten ese almacén.

## Trabajo pendiente

- [ ] Probar con dos sesiones reales concurrentes de CCAM y tareas delegadas con reanudación. Validar permisos de cada superficie. No duplicar conversaciones abiertas para simular paralelismo.
- [ ] Vincular el arnés de verificaciones para distinguir cola, compilación, ejecución, reintentos, foco y validez. No automatizar la interacción con el escritorio con estos indicios.
- [ ] Desarrollar el colector compartido, retención y niveles de confidencialidad por cuenta y sesión. Medir su propia sobrecarga antes de automatizar optimizaciones.
- [ ] Incorporar comparación causal de eficiencia, contexto duplicado, fases verificadas y dependencias con instrumentación suficiente.
- [ ] Evaluar títulos de terminal, recursos, comandos operativos supervisados, perfiles visuales avanzados e integración más profunda con Claude HUD. No reemplazar los permisos nativos ni controlar otros agentes desde esta entrega.
