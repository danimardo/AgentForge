"""Preview, apply or revert the optional bridge in a detached test worktree."""
import argparse
from pathlib import Path
import subprocess
import difflib

HERE = Path(__file__).resolve().parent
LOAD = "    const bridge = process.env.AF_PILOT_ATTEMPT ? await import('./agentforge-bridge.mjs').catch(() => null) : null;"
LINK = """        if (process.env.AF_PILOT_ATTEMPT) {
          try {
            bridge?.linkMeasured(db, rutaDb, datos, process.env.AF_PILOT_ATTEMPT);
          } catch { /* La observación no interrumpe el registro nativo. */ }
        }"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worktree", type=Path)
    parser.add_argument("mode", choices=["preview","apply","revert"],default="preview",nargs="?")
    args = parser.parse_args()
    root = args.worktree.resolve(strict=True)

    def git(*args):
        return subprocess.check_output(["git","-C",str(root),*args])

    if (not (root/".git").is_file() or git("rev-parse","--abbrev-ref","HEAD").strip()!=b"HEAD" or
            Path(git("rev-parse","--show-toplevel").decode().strip()).resolve()!=root):
        parser.error("Se requiere la raíz de un worktree con HEAD separado")
    relative = "scripts/arnes/registrar-modelos.mjs"
    target = root/relative
    bridge = target.with_name("agentforge-bridge.mjs")
    if target.resolve()!=target or bridge.resolve()!=bridge:
        parser.error("No se admiten enlaces")
    current = target.read_bytes()
    base = git("show","HEAD:"+relative)
    nl = "\r\n" if b"\r\n" in current else "\n"
    original = base.decode().replace("\r\n","\n")
    modified = original
    for anchor, before, extra in [
            ("    errores.protegerSync(", True, LOAD),
            ("        ingestar(db, { datos, rutaAgente, medir, proyecto, tarea });", False, LINK)]:
        if modified.count(anchor)!=1:
            parser.error("Registrador incompatible")
        modified = modified.replace(anchor,extra+"\n"+anchor if before else anchor+"\n"+extra)
    print("".join(difflib.unified_diff(original.splitlines(True),modified.splitlines(True),
                                       fromfile=relative,tofile="piloto")))
    if args.mode=="preview":
        return
    old,new = [s.replace("\n",nl).encode() for s in (original,modified)]
    payload = (HERE/"bridge.mjs").read_bytes()
    if args.mode=="apply":
        if current!=old or bridge.exists():
            parser.error("Hay cambios locales o el adaptador ya existe")
        with bridge.open("xb") as f:
            f.write(payload)
        replacement = new
    else:
        if current!=new or bridge.read_bytes()!=payload:
            parser.error("El contenido ha cambiado, revisar manualmente")
        replacement = old
    temp = target.with_suffix(".af-pending")
    with temp.open("xb") as f:
        f.write(replacement)
    if target.read_bytes()!=current:
        parser.error("Cambio concurrente")
    temp.replace(target)
    if args.mode=="revert":
        bridge.unlink()


if __name__=="__main__":
    main()
