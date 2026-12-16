# Decisión 006 · Registro auxiliar por origen

Leer una única fuente de peticiones por análisis. El complemento observa pasos con turnId e index, y el arnés usa request_key. No se puede asumir equivalencia. Elegir el arnés de cada proyecto como fuente primaria si está disponible. Añadir un registro auxiliar JSONL con eventos explícitos que se puede retirar sin migraciones. Usar una transacción de lectura para el adaptador SQLite. Resolver referencias después de cargar todos los eventos, validar antes de generar la salida y dejar sin asignar cualquier ejecución sin vínculo exacto.

No usar coincidencia por tiempo ni por título. Conservar los identificadores operativos solo en el registro privado. Separar el tiempo de reloj del trabajo acumulado. La prueba toma el código local del arnés, usa directorios temporales, datos inventados y ninguna llamada a un modelo. No cambiar complementos instalados ni añadir hooks.
