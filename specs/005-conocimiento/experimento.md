# Protocolo pendiente de presupuesto

Comparar primero un implementador y tres. Mantener el modelo, esfuerzo, revisión, conjunto de tareas, commit base, recursos y estado inicial de caché. Alternar el orden de los intentos y repetir por pares. Mantener la estrategia de pruebas fija. En una segunda serie variar solo la agrupación de controles. No mezclar ambos efectos.

Medir segundos desde el comienzo hasta la aceptación, incluidos reintentos, corrección y validación. Registrar por separado intervención humana, errores, cobertura, trabajo pendiente y resultados de cada control. Desglosar entrada nueva, lectura y escritura de caché y salida. Sumar una sola vez por petición. No asignar el consumo de la cuenta a una tarea. Registrar el tiempo del arnés y el contexto añadido. No atribuir todo el coste del coordinador a coordinación.

La diferencia en segundos es la referencia menos el intento. Los tokens adicionales se calculan en sentido contrario con las mismas categorías. Conservar también los fallos de presupuesto y calidad como resultados adversos. Si faltan resultados de aceptación, declarar la comparación inconclusa. No ejecutar automáticamente.
