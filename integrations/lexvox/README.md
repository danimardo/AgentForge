# Piloto de trazabilidad en un worktree de LexVox

## Alcance

Se probó el adaptador en un worktree local con HEAD separado del commit local `8d1641e4`, Node 24.22.2, Python 3.12 y Windows. El estado de la rama remota y los cambios sin confirmar del directorio principal quedaron fuera. El piloto no instala hooks globales, no cambia el plugin, no lanza agentes ni carga conversaciones de usuario.

El [adaptador](bridge.mjs) se ejecuta después de la ingesta habitual. Busca la ejecución por sesión y agente y exige un intento abierto compatible en un diario ya existente. Ante una identidad incompatible o un diario ausente omite el enlace. El lector final muestra las ejecuciones sin asignar. El registrador de resultados debe conservar el run_id original. El adaptador no emite veredictos de aceptación.

## Reproducción local

Desde la raíz de AgentForge, con un worktree de prueba limpio y separado que contenga los registradores y las muestras OM-03, ejecuta en PowerShell lo siguiente. El comando apply está pensado para un entorno de prueba nuevo. En el worktree ya preparado comienza en el bloque de verificación.

```powershell
$wt = (Resolve-Path .local\pilot-lexvox-006).Path
python integrations/lexvox/prepare.py $wt preview
python integrations/lexvox/prepare.py $wt apply
```

El preparador solo admite un worktree con HEAD separado. Rechaza cambios locales en los archivos implicados. Añade un módulo y seis líneas al registrador. Para ejecutar la prueba opcional establece las dos variables en una PowerShell de prueba y usa únicamente código de confianza.

```powershell
$wt = (Resolve-Path .local\pilot-lexvox-006).Path
$env:AF_PILOT_WORKTREE = $wt
$env:AF_HARNESS_TEST = Join-Path $wt scripts/arnes
python -m unittest discover -s tests -v
Push-Location $wt
try {
    node --test scripts/arnes/registrar-modelos.test.mjs scripts/arnes/registrar-resultado.test.mjs scripts/arnes/telemetria/tarea.test.mjs
} finally { Pop-Location }
```

El controlador utiliza la muestra del arnés y una copia sintética que completa explícitamente los campos ausentes para ejercitar la ruta positiva. El enriquecimiento se aplica exclusivamente a la segunda muestra de prueba. Los artefactos se guardan bajo `.local/agentforge-*` en el worktree. El ensayo compara las filas nativas, la clave de la ejecución y las categorías de tokens. Inyecta también un bloqueo del diario y una referencia inexistente. Los resultados incluyen campos simulados de control y aceptación. No constituyen una prueba de calidad de la aplicación.

## Coste observado

![Distribución de latencia de enlaces](../../docs/figuras/latencia.svg)

El 16 de diciembre de 2026 se midieron 100 enlaces nuevos en una copia de la base temporal, con un único escritor. Se excluyeron el alta de la ejecución, la preparación de la muestra y el arranque de Node. Mediana 8,55 ms, percentil 95 de 9,92 ms y media de CPU de proceso de 2,34 ms. El diario pequeño de la demostración ocupó 12.288 bytes.

En esa misma ejecución se alternaron 24 repeticiones por variante de la ingesta completa de una muestra ya registrada. Las medianas fueron 16,71 ms con la integración inactiva y 17,76 ms al revisar un enlace existente. La diferencia de 1,05 ms corresponde a repeticiones. La escritura de un enlace nuevo es otra operación. En otras rondas varió incluso el signo de la diferencia. Estos tiempos describen el ensayo y no permiten proyectar el coste en producción.

Los 41 casos seleccionados del arnés pasaron antes y después. Se comprobó una reversión limpia, seguida de una nueva aplicación en el mismo worktree. No se midió una implementación productiva con varios agentes.

## Integración propuesta y reversión

Para un futuro piloto autorizado, el coordinador crea el intento con `audit.record` según el [protocolo](../../specs/006-trazabilidad/piloto.md). El proceso que ejecuta el registrador recibe AF_PILOT_JOURNAL con el nombre corto del diario y AF_PILOT_ATTEMPT con el identificador de ese intento. La asignación debe ser específica de cada delegación. No fijar globalmente las variables ni reutilizarlas entre sesiones concurrentes. Si falta el nombre del diario, el ensayo busca un archivo existente junto a la base temporal con sufijo .af.sqlite.

Desactivar la observación retirando AF_PILOT_ATTEMPT. Para retirar los archivos del piloto, detener su uso y ejecutar en AgentForge lo siguiente.

```powershell
python integrations/lexvox/prepare.py $wt revert
git -C $wt status --short
```

El comando comprueba el contenido antes de retirar los cambios. Las bases temporales siguen disponibles en la carpeta ignorada. La [observación pasiva](OBSERVACION.md) ya está activa en la raíz principal y funciona de forma independiente de este puente.
