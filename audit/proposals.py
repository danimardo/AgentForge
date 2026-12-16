"""Local review workflow for explicitly selected Markdown prompts."""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time
import uuid

from audit.lab import confirm, identifier, read, write
from plugin.monitor import folder

ROOT = Path(r"S:\Manuales\Spec Kit")
ROOTS = {tech: ROOT / directory / "Prompts" for tech, directory in
         (("Tauri", "Capacitor-Tauri"), ("SvelteKit", "SvelteKit"), ("Wails", "Wails"))}
RULES = {
    "Pruebas": "Registra el alcance y las entradas de cada control costoso. Agrupa tareas independientes solo cuando lo permitan los criterios de aceptación. Revalida ante cambios y conserva los controles finales obligatorios.",
    "Coordinación": "Antes de delegar, define un resultado verificable y un responsable por tarea. Resume los traspasos con rutas, decisiones pendientes y resultados de pruebas. Evita repetir el contexto ya disponible.",
    "Caché": "Mantén las instrucciones comunes estables al principio y añade el estado variable al final. Incluye únicamente las referencias necesarias para la tarea.",
    "Paralelismo": "Separa dependencias de tareas independientes. Compara una ejecución secuencial con un grupo reducido antes de ampliar el paralelismo. Mantén constantes los criterios de calidad.",
}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def target(path):
    resolved = Path(path).resolve(strict=True)
    for tech, base in ROOTS.items():
        if resolved.is_relative_to(base.resolve()) and resolved.suffix.lower()==".md":
            return resolved, tech
    raise ValueError("Selecciona un prompt Markdown de Tauri, SvelteKit o Wails")


def propose(report, index, path, base):
    evidence = read(report)["advice"][index-1]
    path, tech = target(path)
    if evidence["technology"] not in (tech, "—", None):
        raise ValueError("Tecnología distinta")
    area = evidence["area"]
    before = path.read_bytes()
    text = before.decode("utf8")
    if RULES[area] in text:
        raise ValueError("La regla ya está presente")
    nl = "\r\n" if "\r\n" in text else "\n"
    after = before + (nl+nl+"## Revisión de "+area.lower()+nl+nl+RULES[area]+nl).encode("utf8")
    proposal = base/uuid.uuid4().hex[:12]
    proposal.mkdir(parents=True)
    for name, raw in (("before", before), ("after", after)):
        (proposal/name).write_bytes(raw)
    write(proposal/"review.json", dict(path=str(path), tech=tech, evidence=evidence,
          before=digest(before), after=digest(after), created=time.time()))
    return proposal


def review(directory, action):
    meta = read(directory/"review.json")
    path, tech = target(meta["path"])
    reverse = action == "revert"
    src, dst = ("after","before") if reverse else ("before","after")
    old, new = [(directory/name).read_bytes() for name in (src,dst)]
    if digest(old)!=meta[src] or digest(new)!=meta[dst] or tech!=meta["tech"]:
        raise ValueError("Versiones alteradas")
    print(directory.name, path, json.dumps(meta["evidence"], ensure_ascii=True))
    print("".join(difflib.unified_diff(old.decode("utf8").splitlines(True),
          new.decode("utf8").splitlines(True), fromfile=src, tofile=dst)))
    if action=="show":
        return
    if (directory/"discarded.json").exists():
        raise ValueError("Propuesta descartada")
    if action=="discard":
        if (directory/"apply.json").exists():
            raise ValueError("Usa revert para revertir una aplicación")
        write(directory/"discarded.json", dict(at=time.time()))
        return
    log = directory/(action+".json")
    if log.exists() or (reverse and not (directory/"apply.json").exists()):
        raise ValueError("Transición no disponible")
    if path.read_bytes()!=old:
        raise ValueError("El original cambió. Genera otra propuesta")
    confirm(f"{action} · {path}")
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(new)
    try:
        if path.read_bytes()!=old:
            raise ValueError("Cambio concurrente")
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)
    write(log, dict(at=time.time(), digest=digest(new)))


def evaluate(directory, study, before, after):
    applied = read(directory/"apply.json")["at"]
    results = []
    for run in (before, after):
        profile = read(study/run/"profile.json")
        result = read(study/run/"result.json")
        if not result["comparable"]:
            raise ValueError("Calidad o presupuesto insuficientes")
        results.append((profile["prepared"], result))
    if not results[0][0] < applied <= results[1][0]:
        raise ValueError("Se requiere una referencia anterior y una prueba posterior")
    a,b = [r[1] for r in results]
    diff = dict(study=study.name, before=before, after=after,
                savings_seconds=a["seconds"]-b["seconds"], extra_tokens=b["tokens"]-a["tokens"])
    write(directory/("evaluation-"+uuid.uuid4().hex[:12]+".json"), diff)
    print(diff, "Comparación declarada. No demuestra causalidad.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    ops = parser.add_subparsers(dest="action", required=True)
    p = ops.add_parser("new")
    p.add_argument("report", type=Path)
    p.add_argument("number", type=int)
    p.add_argument("prompt", type=Path)
    for action in ("show","apply","revert","discard","evaluate"):
        p = ops.add_parser(action)
        p.add_argument("proposal", type=identifier)
        if action=="evaluate":
            for arg in ("study","before","after"):
                p.add_argument(arg, type=identifier)
    a = parser.parse_args()
    base = folder()/"proposals"
    if a.action=="new":
        if a.number<1:
            parser.error("Las recomendaciones empiezan en 1")
        review(propose(a.report, a.number, a.prompt, base), "show")
    elif a.action=="evaluate":
        evaluate(base/a.proposal, folder()/"experiments"/a.study, a.before, a.after)
    else:
        review(base/a.proposal, a.action)


if __name__=="__main__":
    main()
