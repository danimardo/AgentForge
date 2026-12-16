# 006 · Instrumentación común

La decisión D autoriza diseñar y probar el contrato en aislamiento y preparar el piloto. No autoriza desplegarlo en los proyectos ni modificar las tres bibliotecas.

1. Un coordinador puede registrar una unidad de trabajo por proyecto, especificación, tarea, intento y commit base. Cada ejecución pertenece a una única unidad o queda explícitamente sin atribuir. Los padres compartidos no se imputan a cada hijo.
2. Una ejecución puede reunir peticiones, revisiones y controles sin producto cartesiano. Las repeticiones idénticas se deduplican y los conflictos se rechazan. Distinguir métricas incompletas, veredictos y aceptación.
3. Medir duración real y suma de intervalos de verificación, con solapamiento y coste por rol. Mantener separadas las categorías de tokens. No deducir coordinación desperdiciada del rol.
4. Consumir una base compatible en modo de solo lectura y admitir adaptadores sin SQLite mediante el mismo contrato. Probar restitución retirando el registro auxiliar. No guardar mensajes, argumentos ni evidencias textuales.
5. Validar enlace y repetición con el registrador existente en una base sintética. La comparación de perfiles reales requiere otro permiso.
