"""Install or undo a local, opt-in adapter for the LexVox v3 guard."""
import argparse
from pathlib import Path
import subprocess
import sys

KEY = b"if ($env:CARGO_BUILD_JOBS -notmatch '^[1-4]$') { $env:CARGO_BUILD_JOBS = '4' }"


def quote(path):
    return "'" + str(path).replace("'","''") + "'"


def install(root, undo=False):
    base = root.resolve(strict=True)
    file = base/'.local/arnes/guardia-cargo.ps1'
    if file.resolve(strict=True)!=file:
        raise ValueError('La guardia debe ser local.')
    subprocess.run(['git','-C',str(base),'check-ignore','-q','--','.local/arnes/guardia-cargo.ps1'],check=True)
    backup = file.with_suffix('.ps1.pre-agentforge-jobs')
    temp = file.with_suffix('.ps1.agentforge-tmp')
    if backup.is_symlink() or temp.exists():
        raise ValueError('Revisar las rutas de respaldo.')
    current = file.read_bytes()
    original = backup.read_bytes() if backup.exists() else current
    if original.count(KEY)!=1 or b'--lexvox-guard' in original:
        raise ValueError('Versión de guardia no compatible.')
    app = Path(__file__).resolve().parents[2]/'agentforge.py'
    block = r"""
# AgentForge · selección de trabajos para este turno de Cargo.
if ($Comando -match '^\s*cargo(?:\.exe)?\s+(?:\+\S+\s+)?(?:build|test|check|clippy|nextest|run|bench|doc|install|tauri|llvm-cov)\b' -and (Test-Path -LiteralPath APP)) {
    $afJobs = & PYTHON -I APP rust --lexvox-guard
    if ($LASTEXITCODE -eq 4) { exit 4 }
    if ($LASTEXITCODE -ne 0 -or $afJobs -notmatch '^(off|[1-4])$') {
        [Console]::Error.WriteLine('Presupuesto no disponible. Se conserva la guardia local.')
    } elseif ($afJobs -ne 'off') {
        $env:CARGO_BUILD_JOBS = "$afJobs"
        [Console]::Error.WriteLine("AgentForge · CARGO_BUILD_JOBS=$afJobs")
    }
}
""".replace('PYTHON',quote(Path(sys.executable))).replace('APP',quote(app))
    nl = b'\r\n' if b'\r\n' in original else b'\n'
    patched = original.replace(KEY,KEY+block.rstrip().encode().replace(b'\n',nl))
    if current not in (original,patched):
        raise ValueError('La guardia se ha modificado. No se sobrescribe.')
    target = original if undo else patched
    if current==target:
        return
    if not backup.exists():
        with backup.open('xb') as f:
            f.write(original)
    with temp.open('xb') as f:
        f.write(target)
    try:
        if file.read_bytes()!=current:
            raise ValueError('Guardia modificada durante la instalación.')
        temp.replace(file)
    finally:
        temp.unlink(missing_ok=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('--undo',action='store_true')
    args=parser.parse_args()
    install(args.root,args.undo)
