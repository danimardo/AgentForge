# 001 · Medición reproducible de partida

Estado: auditor local disponible. Revisión humana del diseño general pendiente.

## Historias de usuario

1. Como responsable quiero saber qué se ha registrado, qué falta y si dos contadores cuentan la misma petición. Al ejecutar la demostración, dos instantáneas de una y dos peticiones producen dos peticiones únicas. El valor tres solo aparece como advertencia.
2. Como desarrollador quiero separar espera, compilación y ejecución. El caso de prueba de 90 segundos de espera y 30 de ejecución informa de 20 de compilación incluidos en esos 30. Si falta la medida se indica sin datos.
3. Como mantenedor quiero encontrar reglas duplicadas. El inventario identifica paquete, ruta relativa, hash y línea para cada patrón. Las fuentes permanecen intactas.
4. Como propietario quiero una lectura local sin divulgar actividad privada. Los resultados predeterminados están ignorados por Git. La demo y las pruebas funcionan sin red ni credenciales.

## Casos límite y criterios

- RF01. Abrir la base existente con modo ro, consulta transaccional y cierre incluso ante errores. No crear bases en una ruta inexistente.
- RF02. No mezclar acumulados y peticiones. Señalar discrepancias entre JSONL y SQLite sin inventar correcciones. No inferir causalidad de ventanas superpuestas.
- RF03. Identificar simulaciones de versión y códigos distintos de cero por fase. Separar TDD y fallo de infraestructura al interpretar. Calcular P95 por rango más próximo.
- RF04. Rechazar destinos resueltos dentro de las fuentes. Los ficheros auxiliares deben estar disponibles en el formato documentado. Fallar explícitamente si falta alguno.
- RF05. Los informes solo contienen agregados y el inventario técnico. No incluir órdenes completas, mensajes ni nombres de rama.
- RF06. El primer informe es histórico. Los archivos auxiliares pueden cambiar durante una lectura. No emitir una recomendación automática a partir de él.

## Fuera de alcance de esta entrega

Instalación en aplicaciones, cambios de políticas, notificaciones, panel operativo, llamadas a modelos, envíos a OpenObserve, generación de vídeos y ensayos de consumo comparado.
