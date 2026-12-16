# Propuesta para las bibliotecas de prompts

Borrador sin instalar. Antes de promoverlo verificar muestras reales del piloto y comparar las capacidades del arnés de destino. No copiar los registradores de LexVox si el esquema o las claves son distintos.

## Texto común propuesto

Cuando la observación esté habilitada, conserva los identificadores del proyecto, especificación, intento y revisión base. Si una ejecución corresponde a una tarea concreta, indica el identificador de tarea entre corchetes al inicio de su descripción. Si cubre varias, conserva el alcance conjunto sin imputar el mismo consumo a cada tarea. Identifica al padre solo si hay una referencia inequívoca. Registra una vez las peticiones del proveedor. Conserva campos ausentes como desconocidos. Distingue espera, ejecución y aceptación. Mantén la revisión, el TDD y todos los controles obligatorios. Ante un fallo de la observación continúa el desarrollo y deja constancia de la falta de cobertura. El proyecto debe funcionar sin AgentForge.

## Condición de entrada para el despliegue

En el primer piloto el recuento coincidió y no se recibió un identificador de tarea verificable. Antes de activar la plantilla, probar con una delegación cuyo identificador se proporcione explícitamente y verificar que el registrador lo reciba en el evento de cierre. Si no llega, conservar un vínculo por identificador estable de la delegación desde el inicio. No aceptar una coincidencia por hora ni asignar un lote entero a la primera tarea citada.

## Adaptación por tecnología

| Biblioteca | Separar al medir | Comprobar antes de activar |
|---|---|---|
| Capacitor y Tauri | Frontend, compilación Rust, espera de Cargo, integración y pruebas de escritorio o móvil | Plataforma real, perfil de compilación, caché y bloqueos compartidos |
| SvelteKit | Verificación de tipos, pruebas unitarias, compilación y navegador | Modo de renderizado, navegador, workers y reutilización del servidor |
| Wails | Compilación Go, frontend, generación de enlaces y escritorio | Versión mayor de Wails, plataforma y dependencias nativas |

En las tres bibliotecas comenzar por una sola tarea instrumentada, comprobar la reversión y comparar antes y después con los mismos controles. Las estrategias de paralelismo o aplazamiento de pruebas se estudian en ensayos independientes.
