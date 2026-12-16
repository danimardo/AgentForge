"""Supervised, offline experiment ledger. Never starts an AI session."""
import argparse
import json
from pathlib import Path
import subprocess
import time
import uuid

from plugin.monitor import folder


def confirm(action):
    if input(action + "\nEscribe AUTORIZO para continuar > ") != "AUTORIZO":
        raise SystemExit("Cancelado")


def positive(value):
    n = int(value)
    if n < 1:
        raise ValueError("Se requiere un entero positivo")
    return n


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), "-c", "core.hooksPath=NUL", *args],
                                   encoding="utf8").strip()


def write(path, data):
    with path.open("x", encoding="utf8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def plan(a, base):
    head = git(a.repo, "rev-parse", "--verify", "HEAD")
    study = base / uuid.uuid4().hex[:12]
    study.mkdir()
    write(study/"plan.json", dict(repo=str(a.repo.resolve()), head=head, goal=a.goal,
          quality=a.quality, seconds=a.seconds, tokens=a.tokens))
    print(study.name, head)


def prepare(a, study, spec):
    run = study / uuid.uuid4().hex[:12]
    profile = dict(model=a.model, effort=a.effort, agents=a.agents, tests=a.tests)
    print(spec, profile)
    confirm(f"Crear un worktree de ensayo en {run} con esos límites")
    run.mkdir()
    git(spec["repo"], "worktree", "add", "--detach", str(run/"work"), spec["head"])
    write(run/"profile.json", dict(**profile, prepared=int(time.time())))
    print("Ensayo", run.name, run/"work")


def result(spec, elapsed, tokens, errors, rework, quality):
    within = elapsed <= spec["seconds"] and tokens <= spec["tokens"]
    return dict(seconds=elapsed, tokens=tokens, errors=errors, rework=rework,
                quality=quality, within=within, comparable=within and quality=="pass")


def record(a, run, spec):
    profile = read(run/"profile.json")
    if a.errors < 0 or a.rework < 0:
        raise SystemExit("Recuentos negativos")
    observed = result(spec, a.seconds, a.tokens, a.errors, a.rework, a.quality)
    print(profile, observed)
    confirm("Registrar mediciones declaradas y referencia de evidencia")
    write(run/"result.json", dict(**observed, evidence=a.evidence))
    print("Registrado")


def compare(study):
    baseline = None
    for run in sorted(study.glob("*/result.json"), key=lambda p:p.stat().st_mtime_ns):
        r = read(run)
        print(run.parent.name, read(run.parent/"profile.json"), r)
        if not r["comparable"]:
            print("Fuera de presupuesto o sin calidad equivalente")
        elif baseline is None:
            baseline = r
            print("Referencia")
        else:
            print("Tiempo ahorrado (s)", baseline["seconds"]-r["seconds"],
                  "Tokens adicionales", r["tokens"]-baseline["tokens"])


def identifier(text):
    if len(text)!=12 or any(c not in "0123456789abcdef" for c in text):
        raise argparse.ArgumentTypeError("Identificador de doce caracteres hexadecimales")
    return text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    ops = parser.add_subparsers(dest="action", required=True)
    p = ops.add_parser("plan")
    p.add_argument("repo", type=Path)
    p.add_argument("goal")
    p.add_argument("quality")
    p.add_argument("seconds", type=positive)
    p.add_argument("tokens", type=positive)
    p = ops.add_parser("prepare")
    p.add_argument("study", type=identifier)
    p.add_argument("model")
    p.add_argument("effort")
    p.add_argument("agents", type=positive)
    p.add_argument("tests")
    p = ops.add_parser("record")
    p.add_argument("study", type=identifier)
    p.add_argument("run", type=identifier)
    p.add_argument("seconds", type=positive)
    p.add_argument("tokens", type=positive)
    p.add_argument("errors", type=int)
    p.add_argument("rework", type=int)
    p.add_argument("quality", choices=["pass", "fail", "unknown"])
    p.add_argument("evidence")
    ops.add_parser("compare").add_argument("study", type=identifier)
    a = parser.parse_args()
    base = folder()/"experiments"
    base.mkdir(exist_ok=True)
    if a.action == "plan":
        return plan(a, base)
    study = base/a.study
    spec = read(study/"plan.json")
    if a.action == "prepare":
        prepare(a, study, spec)
    elif a.action == "record":
        record(a, study/a.run, spec)
    else:
        compare(study)


if __name__ == "__main__":
    main()
