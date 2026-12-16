"""Activación local de observación. Solo modifica un registrador sin cambios previos."""
import argparse
import difflib
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
LOAD = """    const af = rutaDb === esquema.RUTA_POR_DEFECTO && existsSync(join(raiz, '.local', 'agentforge', 'observe.enabled'))
      ? await import('./agentforge-observe.mjs').catch(() => null) : null;"""
LINK = """        if (af) {
          try { af.observe(db, raiz, datos); }
          catch { /* La observación no bloquea la medición del proyecto. */ }
        }"""


def deploy(root,mode):
    root=root.resolve(strict=True)
    def git(*args):
        return subprocess.check_output(["git","-C",str(root),*args])
    if Path(git("rev-parse","--show-toplevel").decode().strip()).resolve()!=root:
        raise ValueError("Se necesita la raíz del proyecto")
    rel="scripts/arnes/registrar-modelos.mjs"
    src=root/rel
    extra=src.with_name("agentforge-observe.mjs")
    flag=root/".local/agentforge/observe.enabled"
    for path in (src,extra,flag,flag.with_name("observation.sqlite")):
        if path.resolve()!=path:
            raise ValueError("No seguir enlaces")
    if mode=="off":
        flag.unlink(missing_ok=True)
        return
    git("check-ignore","-q","--",".local/agentforge/observe.enabled")
    git("check-ignore","-q","--",".local/agentforge/observation.sqlite")
    raw=src.read_bytes()
    base=git("show","HEAD:"+rel)
    if git("show",":"+rel)!=base:
        raise ValueError("Hay cambios preparados en el registrador")
    nl="\r\n" if b"\r\n" in raw else "\n"
    old=base.decode().replace("\r\n","\n")
    modified=old
    for anchor,before,lines in [
        ("    errores.protegerSync(",True,LOAD),
        ("        ingestar(db, { datos, rutaAgente, medir, proyecto, tarea });",False,LINK)]:
        if modified.count(anchor)!=1:
            raise ValueError("Versión de registrador incompatible")
        modified=modified.replace(anchor,lines+"\n"+anchor if before else anchor+"\n"+lines)
    if mode=="preview":
        print("".join(difflib.unified_diff(old.splitlines(True),modified.splitlines(True))))
        return
    original,new=[s.replace("\n",nl).encode() for s in (old,modified)]
    payload=(HERE/"observe.mjs").read_bytes()
    if mode=="apply":
        if raw!=original or extra.exists():
            raise ValueError("Cambios existentes. No se instalará encima")
        with extra.open("xb") as f:
            f.write(payload)
        replacement=new
    else:
        if raw!=new or extra.read_bytes()!=payload:
            raise ValueError("Se requiere revisión manual")
        if mode=="on":
            flag.parent.mkdir(parents=True,exist_ok=True)
            flag.touch()
            return
        if mode!="revert":
            raise ValueError("Acción inválida")
        flag.unlink(missing_ok=True)
        replacement=original
    temp=src.with_suffix(".af-tmp")
    with temp.open("xb") as f:
        f.write(replacement)
    if src.read_bytes()!=raw:
        raise ValueError("Cambio concurrente")
    temp.replace(src)
    if mode=="revert":
        extra.unlink()
    else:
        flag.parent.mkdir(parents=True,exist_ok=True)
        flag.touch()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",type=Path)
    p.add_argument("mode",choices=["preview","apply","off","on","revert"],default="preview",nargs="?")
    args=p.parse_args()
    deploy(args.project,args.mode)
