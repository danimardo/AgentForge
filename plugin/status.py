"""Consulta local y sin escrituras. No requiere abrir AgentForge como proyecto."""
import argparse
import re
from pathlib import Path


def tasks(text):
    fence = None
    done = total = 0
    for line in text.splitlines():
        stripped = line.lstrip()
        if fence:
            if re.fullmatch(re.escape(fence[0]) + "{%d,}" % len(fence), stripped.rstrip()):
                fence = None
            continue
        block = re.match(r'^(\x60{3,}|~{3,})', stripped)
        if block:
            fence = block[1]
            continue
        match = re.match(r'^[-+*]\s+\[([ xX])\](?:\s|$)', stripped)
        if match:
            total += 1
            done += match[1].lower() == 'x'
    return done, total


def status(root):
    root = root.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Se necesita una carpeta de proyecto")
    result = [f"Proyecto: {root.name}"]
    for marker in ('.specify', '.claude', 'CLAUDE.md', '.agentforge'):
        result.append(f"{marker}: {'presente' if (root/marker).exists() else 'ausente'}")
    specs = root/'specs'
    if not specs.is_dir() or not specs.resolve().is_relative_to(root):
        return result + ["Sin carpeta specs local. No se ha inicializado nada."]
    found = False
    for folder in sorted(specs.iterdir()):
        if not folder.resolve().is_relative_to(root) or not folder.is_dir():
            continue
        found = True
        path = folder/'tasks.md'
        if not path.resolve().is_relative_to(root) or not path.is_file():
            result.append(f"{folder.name}: sin tasks.md local")
            continue
        done, total = tasks(path.read_text(encoding="utf-8-sig"))
        counts = (f"{done}/{total} marcadas, {total-done} pendiente{'s' if total-done != 1 else ''}"
                  if total else "sin casillas reconocibles")
        result.append(f"{folder.name}: {counts}")
    if not found:
        result.append("Sin especificaciones locales.")
    return result + ["Las casillas no acreditan verificaciones ni actividad en curso."]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path, nargs='?', default=Path.cwd())
    try:
        print('\n'.join(status(parser.parse_args().project)))
    except (OSError, ValueError) as error:
        parser.error(str(error))
