# Observación local de LexVox

**Instalación actual.** En la raíz principal se añade `scripts/arnes/agentforge-observe.mjs` y una llamada condicional en `scripts/arnes/registrar-modelos.mjs`. La marca `.local/agentforge/observe.enabled` habilita el observador después de la ingesta. El registrador de SubagentStop se inicia en cada evento. No hace falta recargar el panel. Las sesiones que ejecuten el registrador de otro worktree no heredan esta modificación. El worktree aislado mantiene la variante experimental y el de desarrollo queda intacto.

## Comprobar el estado

Desde la raíz de AgentForge ejecuta lo siguiente.

```powershell
python -m audit.observe Z:\LexVox
python -m audit.observe Z:\LexVox --worktree Z:\LexVox\.claude\worktrees\spec-012 --spec 012-pdf-avanzado --archive
```

El segundo comando también compara el último commit de la lista de tareas con su padre y la copia de trabajo con HEAD. Registra una instantánea privada en la memoria. Repetir el mismo corte no multiplica las cifras. No suma al consumo de Claude Code.

| Campo | Qué comprobar |
|---|---|
| enabled | La marca está presente. Confirmar además que los dos archivos del observador siguen instalados al cambiar de rama. |
| native | Total histórico de ejecuciones que no son del coordinador en la base principal. |
| observed.native | La tarea aparece en la base y coincide con la observación. |
| observed.candidate | Referencia única pendiente de confirmar. |
| observed.ambiguous | Referencias múltiples o incompatibles. |
| observed.unknown | Falta una referencia fiable. |
| checks.same_counts | Recuento de peticiones y de mediciones completas coincidente con la lectura actual. |
| checks.unverified_counts | Faltan recuentos iniciales o han cambiado. Investigar antes de comparar. |
| checks.missing_usage | Hay ejecuciones sin peticiones o con datos parciales. Puede coincidir con same_counts. |
| unresolved | Huellas sin ejecución en la fuente actual. |
| native_tasks | Metadatos de tareas con referencia nativa. Un veredicto ausente sigue siendo desconocido. |
| spec_kit | Casillas marcadas, reabiertas y pendientes de confirmar en Git, separadas de las métricas. |

Un objeto vacío indica ausencia de observaciones para esa categoría. No demuestra que la aplicación estuviera inactiva. El diario se crea en el primer evento compatible. Si la fuente crece sin observaciones, comprobar raíz de la sesión, marca, captura nativa y versión del registrador. Si la política del proyecto desactiva la captura, el observador también deja de recibir información.

## Desactivación y retirada

```powershell
python integrations/lexvox/deploy.py Z:\LexVox off
```

Para reactivarlo usa `on`. Para retirar la modificación sobre una copia que conserva el registrador inicial usa `revert`. Si el original o la integración han cambiado la retirada se detiene. No uses restore ni reset sobre el trabajo del usuario. Mantén juntos los dos archivos cuando actualices el proyecto. El diario privado se conserva en `.local/agentforge/observation.sqlite` y no se purga al desactivar.

## Prueba opcional

En otro worktree de prueba limpio con HEAD separado y el arnés de confianza, ejecuta `python integrations/lexvox/deploy.py RUTA apply`. Define AF_OBSERVE_TEST en esa ruta solo para ejecutar `python -m unittest discover -s tests -p test_observe.py`. La prueba escribe exclusivamente en la raíz de prueba y usa datos sintéticos. No apuntes esta variable a un proyecto en uso. Para retirar el adaptador utiliza revert. El ensayo del puente explícito usa archivos diferentes y se ejecuta por separado.
