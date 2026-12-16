# Manual de uso de AgentForge

**Edición inicial · 16 de diciembre de 2026**

Carpeta de Daniel en Windows: `F:\Apps\AgentForge`

## Tu flujo habitual desde una aplicación

Quédate en la carpeta de la aplicación que quieras desarrollar. AgentForge se carga como herramienta de la sesión. No tienes que copiar su repositorio dentro de la aplicación.

**Para consultar LexVox en Claude Code**, abre PowerShell y ejecuta:

```powershell
Set-Location 'Z:\LexVox'
claude --plugin-dir 'F:\Apps\AgentForge\plugin'
```

Dentro de Claude Code escribe `/agentforge:status`. Si ya tenías una sesión abierta, el comando de lanzamiento abre una nueva con el complemento cargado. No queda instalado globalmente. La interacción con Claude puede consumir tokens. Para consultar los datos directamente sin llamar a un modelo usa esta orden desde cualquier carpeta:

```powershell
python -B 'F:\Apps\AgentForge\plugin\status.py' 'Z:\LexVox'
```

El lector revisa los indicadores de configuración y las listas Markdown de specs/*/tasks.md. Cuenta casillas, incluidas las subtareas, y omite ejemplos en bloques de código delimitados. Solo ve el árbol abierto. No mezcla otras ramas ni acredita pruebas superadas. La existencia de .claude no demuestra que AgentForge esté instalado.

**Para un proyecto nuevo**, abre su carpeta y usa el mismo lanzamiento. Si la carpeta está vacía, la consulta lo indica sin crear nada. De momento puedes seguir con tus prompts tradicionales y Spec Kit. El asistente de inicialización, la adopción de proyectos existentes, las actualizaciones y el panel automático quedan para entregas posteriores.

**Para salir**, cierra la sesión. La próxima vez puedes iniciar Claude normalmente sin el parámetro del plugin. Para trabajar en AgentForge en sí, abre F:\Apps\AgentForge y sigue el apartado 6.

## 1. Qué puedes hacer hoy

Puedes leer el diagnóstico de LexVox, repetir las mediciones, localizar reglas duplicadas en los prompts y probar el auditor con datos inventados. Todo se ejecuta a petición. Puedes cerrar la terminal al terminar. No hay un servicio en segundo plano ni se han registrado hooks en tus otras aplicaciones.

Si únicamente quieres consultar el trabajo realizado, abre la carpeta con el Explorador de Windows y entra en estos archivos, en orden.

| Archivo | Qué encontrarás |
|---|---|
| `docs\interno\LEXVOX.md` | Diagnóstico de tu equipo, problemas de medición y recomendaciones |
| `docs\evidencia\resumen.md` | Tablas de la medición real |
| `docs\ESTADO.md` | Decisiones, fase actual y siguiente paso |
| `docs\ARQUITECTURA.md` | Propuesta técnica pendiente de validación |
| `specs\001-linea-base\tasks.md` | Tareas y estado de la primera especificación |

Los dos primeros solo existen en el ordenador donde se realizó la investigación. Una clonación nueva no los trae. El resumen se puede volver a calcular. El análisis narrativo es un documento local independiente. Consérvalo en una copia de seguridad privada si cambias de ordenador.

Los .md se leen como texto. En VS Code usa Ctrl+Mayús+V para previsualizarlos con formato.

## 2. Primer contacto en dos minutos

Abre **PowerShell 7** en Windows Terminal. Copia las órdenes de cada bloque. No hacen falta permisos de administrador.

```powershell
Set-Location 'F:\Apps\AgentForge'
python --version
git status --short --branch
```

La versión comprobada de Python es 3.12.3. No necesitas instalar paquetes con pip, abrir Claude ni entrar en OpenObserve para esta prueba.

```powershell
python -m audit.demo
Get-Content .\.local\demo\resumen.md
```

La demo usa datos ficticios en un directorio temporal. Debes ver cuatro archivos inventariados y dos peticiones. El acumulado pasa de una a dos peticiones, por eso sumar las dos filas daría tres incorrectamente. El primer ejemplo de verificación espera 90 segundos y se ejecuta durante 30. Los 20 de compilación ya están incluidos en esos 30.

Para abrir el informe con el programa asociado a Markdown:

```powershell
Invoke-Item .\.local\demo\resumen.md
```

## 3. Consultar el informe original de LexVox

```powershell
Set-Location 'F:\Apps\AgentForge'
Get-Content .\docs\interno\LEXVOX.md
Get-Content .\docs\evidencia\resumen.md
```

**Qué mirar primero.** Comprueba si cuadran las peticiones de subagentes de SQLite y las últimas instantáneas. Después revisa la disponibilidad de tarea y resultado. Si faltan, todavía no puedes atribuir el gasto a una funcionalidad. En las tablas de comandos empieza por la fila total y compara las fases. No sumes las filas de fase, orden y éxito entre sí.

## 4. Actualizar los datos sin pisar la primera medición

Solo necesitas este paso cuando quieras un corte nuevo. Comprueba que tienes acceso a las dos unidades desde la terminal actual.

```powershell
Set-Location 'F:\Apps\AgentForge'
Test-Path 'Z:\LexVox\.local\telemetria\modelos.sqlite'
Test-Path 'S:\Manuales\Spec Kit\_comun'
```

Si ambos resultados son True, ejecuta el siguiente bloque. Cada nuevo corte se guarda en una carpeta con su fecha y hora. Usa una carpeta distinta si repites el comando en el mismo segundo.

```powershell
$destino = Join-Path '.local\cortes' (Get-Date -Format 'yyyyMMdd-HHmmss')
python -m audit.baseline --lexvox 'Z:\LexVox' --library 'S:\Manuales\Spec Kit' --out $destino
if ($LASTEXITCODE -eq 0) {
    Get-Content (Join-Path $destino 'resumen.md')
}
```

El auditor consulta SQLite en modo de lectura. Los CSV y JSONL pueden seguir cambiando mientras se leen. Para comparar cortes con precisión, aprovecha un momento sin escrituras. No edites la base ni borres archivos WAL para corregir un desfase.

| Salida | Uso |
|---|---|
| resumen.md | Lectura cotidiana |
| baseline.json | Agregados numéricos y cobertura para comparar cortes |
| inventory.json | Archivo relativo, tamaño, SHA-256 y líneas que coinciden con reglas |

Ejemplo para ver dónde siguen apareciendo referencias a tres entregas en Tauri, después del bloque anterior:

```powershell
$inventario = Get-Content (Join-Path $destino 'inventory.json') -Raw | ConvertFrom-Json
$inventario | Where-Object { $_.package -eq 'Tauri' -and $_.three.Count -gt 0 } |
    Select-Object file, three
```

El resultado contiene números de línea. Abre el original solo para consultarlo. El inventario nunca modifica los prompts.

## 5. Interpretar correctamente las métricas

- **Espera** mide tiempo antes de iniciar una orden. **Ejecución** mide el comando, que puede incluir esperas internas. La duración acumulada de varias órdenes solapadas puede superar la jornada.
- **P95** es el valor que cubre al menos el 95 % de las observaciones ordenadas. Una mediana baja y un P95 alto indican que merece la pena investigar los casos largos.
- **Compilación** solo se compara con el tiempo total de las filas que tienen una medición coherente. Un dato ausente no vale cero.
- **Rojo** es una fase de TDD. Confirma la causa del fallo antes de contarlo como regresión.
- **Lectura de caché** indica reutilización de contexto. Evita identificarla automáticamente con desperdicio o con coste facturado.
- **Rol** describe quién ejecutó una petición. Para saber por qué se gastó hacen falta datos de tarea, actividad y resultado.
- Los cortes históricos pueden contener las mismas peticiones. No sumes dos cortes ni interpretes una diferencia como ahorro sin controlar la carga de trabajo.

## 6. Retomar el proyecto con Claude Code

```powershell
Set-Location 'F:\Apps\AgentForge'
claude
```

Dentro de Claude Code puedes pegar este encargo:

> Lee CLAUDE.md, docs/ESTADO.md y las tareas de la especificación 001. Resume qué está disponible, qué falta por validar y cuál es la siguiente decisión. No cambies otras aplicaciones ni publiques datos privados. Si necesitas aclaraciones, pregúntame de una en una con una recomendación.

Para consultar una medición concreta, indica el nombre del archivo local y solicita solo las secciones necesarias. Antes de compartir datos con un proveedor externo, revisa qué contiene el archivo. No compartas transcripciones ni credenciales.

No ejecutes de nuevo specify init sobre esta carpeta. El proyecto ya contiene la configuración de Spec Kit. El comando global agentforge y el panel lateral aún están pendientes de desarrollo.

## 7. Verificar y actualizar una copia

```powershell
python -m unittest discover -s tests -v
git status --short --branch
```

La suite incluye el auditor y el lector de estado. El resultado esperado es OK. Si tienes una copia limpia y deseas descargar versiones que ya se hayan publicado en la rama principal:

```powershell
git pull --ff-only
```

Si tienes cambios propios o Git señala divergencias, detente y revisa el estado. No fuerces una restauración. Para instalar una segunda copia desde una carpeta que aún no contenga AgentForge:

```powershell
gh auth status
gh repo clone danimardo/AgentForge
Set-Location .\AgentForge
python -m audit.demo
```

## 8. Problemas frecuentes

| Problema | Qué hacer |
|---|---|
| Python no se encuentra | Comprueba si dispones de py -3.12 y sustituye python por ese lanzador |
| No module named audit | Sitúate en la carpeta que contiene README.md y audit |
| S: o Z: no aparece | Comprueba el montaje de las unidades con la misma cuenta. La demo sigue disponible |
| Falta un CSV, JSONL o una tabla | Este adaptador necesita la estructura completa descrita en README.md. No inventes un archivo vacío |
| SQLite ocupado o JSON incompleto | Espera a que termine el escritor y repite en otro destino |
| Los recuentos difieren | Revisa la ventana temporal y las fuentes antes de interpretar el resultado |
| GitHub no contiene el informe de LexVox | Es intencionado por privacidad. Consulta la copia local |
| No aparece un panel en Claude Code | La primera entrega todavía no instala un Mod |

## 9. Qué conservar

Conserva el repositorio y una copia privada de docs/interno y docs/evidencia. La carpeta .local/demo es reproducible. Los cortes de .local/cortes son históricos y pueden contener información de tu trabajo. No uses git add -f para subirlos. El manual se actualizará conforme se habiliten nuevas funciones.
