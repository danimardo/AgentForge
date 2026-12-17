# Decisión 009 · Servicio local de observación
Usar un proceso de usuario, SQLite separado y un único recolector por equipo local en el puerto de bucle local. Alternativa descartada por ahora, instalar un servicio elevado para todos los usuarios. El Mod consume un resumen local bajo demanda. Sin privilegios, transcripciones, ejecución de órdenes importadas ni cambios en la guardia. Cerrar el proceso revierte la observación.

El CLI local 1.4.9.dev0 dispone del flujo Full SDD Cycle. Se conservan las plantillas y se revisa [Spec Kit 1.5.1](https://github.com/github/spec-kit/releases/tag/v1.5.1) por separado. El piloto observa procesos globales y el registro de Cargo por proyecto. Playwright requiere instrumentación propia para confirmar un timeout o una prueba recuperada. La máquina compartida impide atribuciones causales por simple coincidencia.

Validación con datos ficticios, importación local, pruebas de aislamiento, smoke del servicio y del plugin. Los cambios operativos se simulan sin intervenir.
