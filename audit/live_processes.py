"""Read-only process measurements. No command lines or paths leave the sampler."""
from pathlib import Path
from audit.workloads import BATCH

WATCH = {'node', 'python', 'pythonw', 'go', 'dotnet', 'bun', 'deno', 'java', 'esbuild'}
CLASSES = {32:'Normal', 16384:'Inferior a normal', 64:'Baja',
           32768:'Superior a normal', 128:'Alta', 256:'Tiempo real'}


class LiveProcesses:
    def __init__(self, ps, user):
        self.ps = ps
        self.user = user
        self.cores = ps.cpu_count() or 1
        self.previous = {}

    def read(self, db, candidates, governor, kinds=None):
        roots = sorted(((Path(root), label) for root,label in db.execute('SELECT root,label FROM projects')),
                       key=lambda pair: len(pair[0].parts), reverse=True)
        actions = {(label,pid):action for label,_,pid,action in governor.status.get('rows',[])}
        active, result = {}, []
        for proc,name in candidates:
            try:
                if proc.username()!=self.user:
                    continue
                cwd = Path(proc.cwd()).resolve(strict=True)
                label = next((label for root,label in roots if cwd.is_relative_to(root)), None)
                if not label or not proc.is_running():
                    continue
                # psutil compares PID and creation time. Reuse the same object for CPU deltas.
                prior = self.previous.get(proc)
                known = prior is not None and prior[1]==label
                sample = prior[0] if known else proc
                cpu = sample.cpu_percent()
                current = int(proc.nice())
                change = governor.changed.get(proc.pid)
                owned = change and change[0]==proc and change[1]==current
                initial = prior[2] if known else (32 if owned else current)
                memory = round(proc.memory_info().rss/2**20,1)
                if not proc.is_running():
                    continue
                active[proc] = sample,label,initial
                action = actions.get((label,proc.pid))
                kind = (kinds or {}).get(proc)
                if not action:
                    reason = 'Solo lectura' if name in WATCH and kind not in BATCH else 'Sin agente verificado'
                elif owned:
                    reason = 'CPU sostenida' if action!='Restaurando' else 'Restauración pendiente'
                elif action=='Restaurando':
                    reason = 'Restaurada'
                else:
                    reason = action
                result.append(dict(project=label,kind=kind or ('Rust' if name in ('cargo','rustc') else '—'),name=name+'.exe',pid=proc.pid,
                    cpu=round(cpu/self.cores,2) if known else None,
                    mb=memory,initial=CLASSES.get(initial,str(initial)),
                    current=CLASSES.get(current,str(current)),reason=reason))
            except (self.ps.Error,OSError,RuntimeError,ValueError):
                continue
        self.previous = active
        return sorted(result,key=lambda row: (-(row['cpu'] or 0),-row['mb']))
