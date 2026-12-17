# 009 · Verificaciones bajo carga
Como responsable de varios proyectos quiero comparar espera, trabajo y fallos con muestras de la máquina y actividad del equipo sin alterar los procesos observados.

## Aceptación
- Dado un CSV de la guardia, separar rojo, bucle y verificación. Identificar órdenes repetidas sin almacenar comandos. Una repetición no acredita un reintento con el mismo código.
- Con varias ramas solapadas distinguir suma de esperas, tiempo de reloj y ventanas sin cobertura. Un código distinto de cero no determina la causa.
- Distinguir Cargo de rustc, memoria, CPU y tráfico de disco. Separar consumo del monitor. Exponer ausencias y antigüedad.
- Permitir consulta local, detener sin afectar a proyectos, deduplicar lecturas y evitar exposición en red.
- Medir agentes por ventana, separar tiempos solapados y tokens de caché. Mantener el presupuesto de actuaciones en cero hasta validar una política.
