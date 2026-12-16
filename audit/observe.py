"""Cobertura del registro nativo y evidencia independiente de Spec Kit."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

from audit.knowledge import archive, database, readonly


def marks(text):
    return {task:flag.lower()=="x" for flag,task in re.findall(
        r"(?m)^\s*[-*]\s+\[([ Xx])\]\s+(T[0-9]{3,5})\b",text)}


def changes(path, spec):
    if not re.fullmatch(r"[0-9]{3,5}-[\w-]+",spec):
        raise ValueError("Nombre de especificación inválido")
    def git(*args):
        return subprocess.check_output(["git","--no-optional-locks","-C",str(path),*args]).decode("utf8")
    relative = f"specs/{spec}/tasks.md"
    full = path/relative
    if full.resolve()!=full:
        raise ValueError("Ruta no permitida")
    revision = git("rev-parse","HEAD").strip()
    live = marks(full.read_text(encoding="utf-8-sig"))
    committed = marks(git("show",revision+":"+relative))
    last = git("log","-1","--format=%H",revision,"--",relative).strip()
    previous = marks(git("show",last+"^:"+relative)) if last and subprocess.run(
        ["git","-C",str(path),"cat-file","-e",last+"^:"+relative],capture_output=True).returncode==0 else {}
    def diff(a,b):
        return dict(marked=sorted(k for k in a.keys() & b.keys() if b[k] and not a[k]),
                    reopened=sorted(k for k in a.keys() & b.keys() if a[k] and not b[k]))
    return dict(spec=spec,head=revision,total=len(live),checked=sum(live.values()),last_task_commit=last,
                last_change=diff(previous,committed),working_changes=diff(committed,live))


def report(root):
    native = root/".local/telemetria/modelos.sqlite"
    if not native.is_file():
        raise ValueError("Falta la base de telemetría")
    aux = root/".local/agentforge/observation.sqlite"
    refs = {}
    coverage = {}
    if aux.is_file():
        observer = readonly(aux)
        try:
            observer.execute("BEGIN")
            if observer.execute("SELECT 1 FROM sqlite_master WHERE name='coverage'").fetchone():
                coverage = {r[0]:r[1:] for r in observer.execute("SELECT ref,requests,measured FROM coverage")}
            refs = {r[0]:r[1:] for r in observer.execute("SELECT ref,state,task FROM observed")}
        finally:
            observer.close()
    src = readonly(native)
    try:
        src.execute("BEGIN")
        baseline = src.execute("""SELECT count(*), count(task_id),count(outcome),count(base_commit)
            FROM run WHERE role!='coordinador'""").fetchone()
        states, tasks, checks = Counter(), [], Counter()
        for rid,task,outcome,base,number,role in src.execute(
                "SELECT run_id,task_id,outcome,base_commit,attempt,role FROM run WHERE role!='coordinador'"):
            ref = hashlib.sha256(rid.encode()).hexdigest()
            if ref not in refs:
                continue
            state, observed = refs.pop(ref)
            n, measured, output = src.execute("""SELECT count(*),
                count(CASE WHEN confidence='measured' AND input_new IS NOT NULL AND output_billed IS NOT NULL
                  AND cache_read IS NOT NULL AND cache_write_5m IS NOT NULL AND cache_write_1h IS NOT NULL THEN 1 END),
                CASE WHEN count(output_billed)=count(*) THEN sum(output_billed) END
                FROM request WHERE run_id=?""",(rid,)).fetchone()
            checks["same_counts" if coverage.get(ref)==(n,measured) else "unverified_counts"] += 1
            if not n or measured!=n:
                checks["missing_usage"] += 1
            if task and observed and task!=observed:
                state = "ambiguous"
            states[state]+=1
            if state=="native" and task and task==observed:
                tasks.append(dict(task=task,role=role,number=number,base=base,outcome=outcome,
                                  requests=n,measured=measured,output=output))
        return dict(enabled=(root/".local/agentforge/observe.enabled").exists(),
                    native=dict(zip(("runs","tasks","outcomes","base_commits"),baseline)),
                    observed=dict(states),checks=dict(checks),unresolved=len(refs),native_tasks=tasks)
    finally:
        src.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project",type=Path)
    parser.add_argument("--worktree",type=Path)
    parser.add_argument("--spec")
    parser.add_argument("--archive",action="store_true")
    args = parser.parse_args()
    start = time.perf_counter_ns()
    result = report(args.project.resolve())
    if args.spec:
        result["spec_kit"] = changes((args.worktree or args.project).resolve(),args.spec)
    if args.archive:
        db=database()
        try:
            with db:
                result["cut"]=archive(db,"observe/"+args.project.resolve().name,result)
        finally:
            db.close()
    result["analysis_ms"]=round((time.perf_counter_ns()-start)/1e6,2)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
