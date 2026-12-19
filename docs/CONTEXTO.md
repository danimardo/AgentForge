# Contexto por función

En el [panel de rendimiento](http://127.0.0.1:18743/) elige el proyecto y el periodo. La sección **Contexto** aparece con datos del complemento 2.5.0. En terminales abiertas usa `/reload-plugins` cuando termine el trabajo pendiente. Si se aplaza la recarga, utiliza una sesión nueva. El envío al monitor es local, normalmente cada 30 segundos. El análisis se refleja en el siguiente corte de la ventana elegida. Para adelantarlo ejecuta `agentforge resources analyze`. Se recalculan también las demás ventanas.

## Qué mide

- Cuenta llamadas Read correctas sobre Markdown, MDX, texto, AsciiDoc y reStructuredText observadas por el panel. Agrupa por función y por normas, documentos habituales de la especificación, arnés u otra documentación. No ve lecturas de terminal, instrucciones automáticas, todo el historial ni necesariamente herramientas de procesos independientes.
- Un alias numérico identifica una ruta dentro de una carga de sesión. El mapa temporal admite 5.000 rutas y se descarta al reiniciar. Una modificación del documento puede justificar una nueva lectura. Dos formas de referirse al mismo archivo pueden contar por separado.
- Las lecturas con rango explícito se muestran como parciales. Se excluyen al contar documentos compartidos, exclusivos, relecturas del mismo agente y primeras lecturas de otro agente. Una lectura sin rango puede estar truncada. Compartido significa más de un lector observado.
- Mensaje incluye encargos Agent o Task y envíos SendMessage observados con resultado OK. No incluye respuestas, herramientas interrumpidas ni todos los encargos en segundo plano. La función corresponde al emisor. Subagente indica función sin clasificar.
- La estimación divide entre cuatro la longitud disponible en unidades UTF-16 y redondea por grupo. Es orientativa, especialmente con código o idiomas distintos. Si la respuesta es estructurada y no ofrece texto directo queda sin tamaño. Las cifras no son tokens facturados, ahorro ni prueba de duplicación. La caché se mide aparte por petición. No hay atribución fiable de aciertos de caché a un archivo concreto.

El registro nuevo usa la política local de eventos y su retención. Guarda hora, proyecto, sesión seudonimizada, carga, alias, función, categoría, tamaño y marca de rango. No guarda rutas, fragmentos ni mensajes. La memoria privada conserva los cortes diarios agregados de forma independiente. La primera ficha diaria no se sobrescribe. No se reconstruyen lecturas anteriores a la actualización.

## Paquetes propuestos para un ensayo

Mantén las instrucciones obligatorias, restricciones, criterios de aceptación y acceso a los originales en todos los perfiles. Estos encargos son propuestas para comparar, sin activación automática.

| Función | Encargo reutilizable |
|---|---|
| Coordinación | Identifica el objetivo de la fase, dependencias, responsables y puntos de integración. Envía a cada agente las referencias exactas de sus tareas, contratos y controles. Pide un resumen de cambios, riesgos y evidencia. |
| Implementación | Lee la tarea, sus criterios, contratos afectados y decisiones de arquitectura aplicables. Consulta el resto del plan cuando aparezca una dependencia. Informa de supuestos y de cualquier información ausente. |
| Revisión | Contrasta el cambio con la especificación, las invariantes y los criterios. Verifica los casos límite de forma independiente. Devuelve hallazgos con ubicación, gravedad y reproducción. |
| Validación | Parte de la matriz de aceptación y los comandos del arnés. Conserva todas las comprobaciones obligatorias. Registra resultados, duración, fallos y reintentos. |

Para evaluar un paquete, selecciona una tarea con referencia aceptada, fija revisión, modelos, esfuerzo, número de agentes y presupuesto. Compara el encargo actual y el propuesto en entornos aislados, alternando el orden. Registra por separado tokens medidos, tiempo hasta aceptación, controles fallidos, retrabajo y aclaraciones. Si falta contexto obligatorio, se pierde cobertura o aumenta el retrabajo, conserva el paquete original. No conviertas una lectura repetida en una regla de exclusión.
