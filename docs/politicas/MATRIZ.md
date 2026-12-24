# Matriz de selección 1.0.0-rc2

Aprobada para experimentación · sin despliegue. Revisar antes del 2027-01-22.

Generada desde [la política](../../policies/selection.v1.json).
Consultar [auditoría](AUDITORIA.md), [fuentes](INVESTIGACION.md) y [protocolo](README.md).

## Preferencias candidatas por orden de evaluación

| Tarea | Función | Perfiles | Objetivo | Escalado |
|---|---|---|---|---|
| Documentación acotada | Redacción | claude-haiku-5-5 high, gpt-6-luna low, gemini-helium low | Fidelidad con coste bajo | Revisar referencias si cambia el contrato |
| Pruebas de contrato cerrado | Pruebas | claude-haiku-5-5 high, gpt-6.1-terra medium, gemini-helium medium | Cobertura reproducible | Aislar primero la causa de pruebas inestables |
| Automatización local | Ejecución | claude-sonnet-5-6 medium, gpt-6.2-sol medium, gemini-helium medium | Reutilizar scripts verificables | Ensayar sin escritura antes de cambiar estado |
| Interfaz y accesibilidad | Implementación | gpt-6.1-terra medium, claude-sonnet-5-6 medium, gemini-helium medium | Fidelidad visual y navegación | Comparar capturas, teclado y estados de error |
| Integración funcional | Implementación | claude-sonnet-5-6 medium, gpt-6.2-sol medium, gemini-helium medium | Cumplir contrato sin regresiones | Dividir por interfaz y revisar dependencias |
| Diagnóstico entre componentes | Investigación | gpt-6.3-astra high, claude-sonnet-5-6 high, gemini-helium high | Reproducción y causa demostrada | Aislar entorno y reducir el caso |
| Arquitectura transversal | Diseño | claude-sonnet-5-6 high, gpt-6.3-astra high, gemini-helium high | Reversión y compatibilidad | Exigir revisión independiente antes de adoptar |
| Revisión crítica | Revisión independiente | claude-opus-5-6 high, gpt-6.3-astra high, gemini-4-carbon high | Detectar defectos graves | Resolver discrepancias con el propietario |

En tareas complejas se evalúan claude-sonnet-5-6 high, gpt-6.3-astra high, gemini-helium high.
Para revisión independiente se evalúan claude-opus-5-6 high, gpt-6.3-astra high, gemini-4-carbon high.

## Excepciones por proyecto

- **AgentForge** (OpenAI, Anthropic). Solo adaptadores explícitos. Exigir aprobación para adoptar.
- **Diagramas** (Anthropic, OpenAI). Aislar escritores, integrar por coordinador y serializar validaciones pesadas. Confirmar equivalencias.
- **Documentalia** (Anthropic). Google pendiente del lanzador Go. Gobierno sujeto a autorización.
- **LexVox** (Anthropic). Sonnet coordina. Reservar Opus para revisión o escalado autorizado.
- **license-server** (Anthropic). Opus solo revisa. Seguridad requiere revisión humana y una validación pesada simultánea.
- **RealTime-Translate** (Anthropic, OpenAI). OpenAI solo para propuestas de lectura. Omitir Google hasta concretar encargos permitidos.
- **Laboratorio** (Anthropic, OpenAI, Google). Escenario ficticio para comparar perfiles sin permisos de ejecución.

## Decisiones

- **D01 · Cobertura**. Incluir proveedores actuales y futuros solo donde estén permitidos.
- **D02 · Clasificación**. Inferir tipo, tecnología, dificultad, riesgo, alcance, contexto, verificabilidad, reversibilidad, ambigüedad y dependencias. Confirmar los supuestos.
- **D03 · Objetivo**. Preservar calidad y seguridad. Optimizar tiempo y coste hasta aceptación incluyendo revisión y reintentos.
- **D04 · Perfiles**. Medir cada proveedor, versión, modelo y esfuerzo por separado. Un esfuerzo superior no garantiza mejor resultado.
- **D05 · Novedades**. Detectar versiones nuevas en el inventario. Ensayar con presupuesto aprobado y exigir autorización humana para sustituir.
- **D06 · Validación**. Comparar históricos equivalentes, después casos reproducibles aislados y finalmente pilotos de bajo riesgo autorizados.
- **D07 · Presupuesto**. Reservar capacidad para producción, adaptar ensayos al excedente y separar dinero de cuota.
- **D08 · Escalado**. Diagnosticar contexto, infraestructura, coste y errores antes de cambiar de modelo. Parar tras dos fallos equivalentes sin hipótesis nueva.
- **D09 · Proveedor**. Considerar permisos, calidad, cuota, latencia, coste y transferencia de contexto antes de cambiar.
- **D10 · Equipo**. Minimizar agentes y validaciones duplicadas. Un ejecutor en trabajo trivial y revisión independiente en riesgo alto.
- **D11 · Autonomía**. Operar dentro de límites aprobados. Cambios permanentes, proveedores y ampliaciones presupuestarias requieren al propietario.
- **D12 · Registro**. Versionar JSON en Git, generar Markdown y consultar evidencia SQLite desde CLI y panel.
- **D13 · Madurez**. Separar hechos externos, hipótesis y resultados locales. Los mínimos de pares solo abren revisión.
- **D14 · Punto de partida**. Contrastar los arneses y las mediciones con fuentes oficiales. Usar la guía comparativa aportada como fuente secundaria.
- **D15 · Adopción**. Fijar versión por proyecto con excepciones locales, diferencias, piloto y reversión aprobados por proyecto o grupo. Respetar trabajos en curso.
- **D16 · Coordinación**. Acotar contexto, reutilizar scripts y entregar objetivos, referencias, pruebas y pendientes sin secretos.
- **D17 · Centro de modelos**. Ofrecer nueve vistas y simulación explicable sin ejecutar agentes.
- **E01 · Matriz**. Usar la matriz como hipótesis para pruebas aisladas. Sin cambios en producción.
- **E02 · Presupuesto**. Reservar producción primero. Pausar ante consumo adelantado. Sin gasto adicional por API.
- **E03 · Autonomía**. Diseñar, repetir y descartar ensayos dentro de proveedores y límites autorizados. Presentar propuestas con evidencia.
- **E04 · Cuota desconocida**. Combinar historial, carga y señales de agotamiento. Suspender ante riesgo o consumo incontrolable. Sin excedente.
- **E05 · Límites diarios**. Por proveedor, empezar con 1 ensayo y 25.000 tokens. Crecer gradualmente hasta 5 y 250.000. Incluir entradas, salidas y reintentos. Reducir con actividad.
- **E06 · Biblioteca**. Incluir casos sintéticos, históricos y actuales aislados. Reutilizar errores y excluir datos sensibles. Respetar permisos por proyecto.
- **E07 · Recursos**. Prioridad inferior, preferencia por inactividad y noche. Vigilar CPU, RAM y disco, evitar compilaciones concurrentes y permitir pausa manual.
- **E08 · Novedades**. Comprobar fuentes oficiales e inventarios diariamente, contrastar evaluaciones, detectar retiradas y planificar pruebas.
- **E09 · Comunicación**. Panel, informe semanal y avisos locales de Windows según importancia. Registrar decisiones y motivos sin reiterar descartes.
- **E10 · Aprobación**. Permitir selección individual, por proyecto o transversal con exclusiones. Mostrar diferencias, evidencia, riesgos y retorno antes de aplicar.
- **E11 · Despliegue**. Ampliar progresivamente tras autorización. Vigilar, revertir futuras asignaciones y exigir nueva aprobación para reactivar. Conservar código y trabajos en curso.
- **E12 · Evaluación**. Comparar hasta aceptación con revisión y reintentos. Exigir controles completos, calidad preservada y revisión independiente en riesgo alto. Presentar contrapartidas de calidad o tiempo.
- **E13 · Reversión**. Revertir ante fallo crítico atribuible o dos graves atribuibles. Suspender ante sospecha de seguridad o integridad. Investigar infraestructura aparte. Congelar ampliación si faltan datos o se contradicen.

## Ensayos pendientes

3 % normal y hasta 5 % solo con excedente comprobado cerca de renovación. Sin cuota conocida, comenzar con un ensayo y 25.000 tokens diarios por proveedor. API de pago prohibida.

Sin evaluar → Candidata → Experimental → Validada provisionalmente → Aprobada → Consolidada → En revisión → Retirada

Mínimos propuestos para abrir revisión de pares equivalentes por riesgo, sin promoción automática.
trivial 3, bajo 5, medio 10, alto 20, crítico 30.

- **E1 · Go · integración de lanzador simulado**. Opus 5.5 medium frente a Sonnet 5.6 medium. Mismo contrato, errores y cancelación.
- **E2 · Web · pestañas y tooltip**. Terra frente a Sol en medium. Misma navegación, teclado y valores en capturas.
- **E3 · Rust · diagnóstico de concurrencia**. Sonnet 5.6 high frente a Opus 5.5 high. Reproducir la carrera y verificar el arreglo sin regresiones.
- **E4 · Revisión con defectos sembrados**. Opus 5.5 frente a 5.6 en high. Cero omisiones críticas y contabilizar falsos positivos.

## Criterios de vigilancia

Ahorro mínimo para recomendar por coste, sujeto a calidad y aprobación humana.
trivial 10 %, bajo 15 %, medio 20 %, alto 25 %, crítico sin mínimo económico.

Con evidencia comparable suficiente, revertir si la aceptación inicial cae más de 10 puntos. Suspender si el consumo aumenta de forma sostenida más del 20 %.
