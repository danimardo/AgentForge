"""Presentación en Markdown. No requiere dependencias externas."""


def report(b, inv):
    lines = ["# Informe local de AgentForge", "",
             f"Ventana de peticiones UTC de {b['period']['first']} a {b['period']['last']}.",
             "", "## Peticiones y tokens", "",
             "|Rol|Peticiones|Entrada nueva|Lectura caché|Escritura 5 min|Escritura 1 h|Salida|",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for row in b["roles"]:
        lines.append("|"+"|".join(str(row[k]) for k in
            ("role","requests","fresh","reads","w5","w60","output"))+"|")
    c=b["coverage"]
    lines += ["",f"De {c['runs']} ejecuciones, {c['tasks']} tienen tarea, {c['outcomes']} resultado, "
              f"{c['parents']} ejecución superior y {c['commits']} commit de referencia.",
              "",f"SQLite contiene {b['sql_agents']} peticiones de subagentes. El último resumen por agente "
              f"y sesión suma {b['latest']}. Sumar todos los acumulados daría {b['naive']}.",
              "",f"Avisos por transcripción ausente: {b['missing_transcripts']}. "
              f"Decisiones comparables en modo de observación: {b['comparable']} de {b['shadow']}.",
              "", "Los roles describen responsabilidades. Una lectura de caché no demuestra desperdicio. "
              "Las duraciones pueden incluir pausas. Este informe no estima ahorro causal ni coste económico."]
    if b["latest"]!=b["sql_agents"]:
        lines += ["", "**Revisar el desfase entre fuentes antes de comparar consumos.**"]
    for key in ("v1","v2"):
        data=b[key]
        lines += ["",f"## Registro de comandos {key}", "",
                  f"De {data['first']} a {data['last']} según el reloj del registro. "
                  f"Excluidas {data['excluded']} sondas de versión o simulaciones.",
                  "", "|Grupo|N|Espera total s|Ejecución total s|Mediana s|P95 s|P95 espera s|Código ≠ 0|Compilación s / total emparejado s|",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for name,r in data["stats"].items():
            pair=f"{r['compile']} / {r['paired_time']}" if r["paired"] else "s/d"
            lines.append(f"|{name}|{r['n']}|{r['wait']}|{r['elapsed']}|{r['median']}|{r['p95']}|"
                         f"{r['wait95']}|{r['nonzero']}|{pair}|")
        t=data["stats"]["total"]
        lines += ["",f"En {t['wait_over_run']} órdenes la espera superó a la ejecución. "
                  f"{t['long_wait']} esperas de al menos un minuto acumularon {t['wait_long_s']} s.",
                  "", "Los grupos se solapan. Usar solo la fila total para el conjunto. "
                  "«ok» filtra por código cero. El rojo de TDD puede producir una salida distinta de cero esperada. "
                  "El tiempo acumulado de procesos concurrentes no equivale al tiempo de reloj."]
    lines += ["","## Inventario","", "|Paquete|Archivos|Bytes|Líneas con «3 entregas»|Líneas con «4 subagentes»|",
              "|---|---:|---:|---:|---:|"]
    for label in sorted({i['package'] for i in inv}):
        rows=[i for i in inv if i['package']==label]
        lines.append(f"|{label}|{len(rows)}|{sum(i['bytes'] for i in rows)}|"
                     f"{sum(len(i['three']) for i in rows)}|{sum(len(i['four']) for i in rows)}|")
    return "\n".join(lines)+"\n"
