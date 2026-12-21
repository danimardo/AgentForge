"""Classify explicit batch commands without retaining arguments."""
from pathlib import Path

BUILD = 'Compilación'
TEST = 'Pruebas'
DEV = 'Desarrollo'
BATCH = (BUILD,TEST)


def classify(name, args):
    if not args:
        return None
    if any(a in ('--watch','-w','--watchAll','--ui','--debug','--interactive','--serve')
           or a.startswith(('--watch=', '--serve=')) for a in args):
        return DEV
    cmd = args[0]
    if name in ('go','dotnet','bun'):
        return {'build':BUILD,'test':TEST,'watch':DEV,'dev':DEV}.get(cmd)
    if name=='python' and cmd=='-m' and len(args)>1:
        return {'pytest':TEST,'unittest':TEST,'build':BUILD,'http.server':DEV}.get(args[1])
    if name!='node':
        return None
    if cmd=='--test':
        return TEST
    script = cmd.replace(chr(92),'/').lower()
    sub = args[1] if len(args)>1 else ''
    if script.endswith(('/vite/bin/vite.js','/@tauri-apps/cli/tauri.js','/next/dist/bin/next')):
        return BUILD if sub=='build' else DEV if sub in ('','dev','serve','preview','start') else None
    if script.endswith('/vitest/vitest.mjs'):
        return TEST if sub=='run' else DEV
    if script.endswith(('/playwright/cli.js','/@playwright/test/cli.js')) and sub=='test':
        return TEST
    if script.endswith(('/jest/bin/jest.js','/typescript/bin/tsc')):
        return TEST if script.endswith('jest.js') else BUILD
    return None


def inspect_command(proc, name, roots, user):
    if name not in ('go','dotnet','bun','node','python') or proc.username()!=user:
        return None
    cwd = Path(proc.cwd()).resolve(strict=True)
    if any(cwd.is_relative_to(root) for root in roots):
        return classify(name,proc.cmdline()[1:])
