"""Project-aware Windows scheduling for verified agent workloads."""
from pathlib import Path
import time

# Normal CPU pressure, CPU admission, memory admission, high throughput (MiB/s).
LIMITS = {
    'observe': (80, 90, 90, 300),
    'max': None,
    'balanced': (80, 90, 90, 300),
    'interactive': (65, 90, 85, 200),
    'conservative': (50, 70, 80, 100),
}

# CPU thresholds for (below normal, idle, hold new work), by project priority.
CPU_LEVELS = {
    'balanced': {
        'background': (65, 80, 85),
        'normal': (80, 90, 90),
        'preferred': (90, 95, 95),
    },
    'interactive': {
        'background': (50, 65, 80),
        'normal': (65, 80, 90),
        'preferred': (80, 95, 95),
    },
    'conservative': {
        'background': (40, 50, 60),
        'normal': (50, 65, 70),
        'preferred': (70, 90, 95),
    },
}
AGENTS = ('claude.exe', 'codex.exe', 'codex-x86_64-pc-windows-msvc.exe',
          'codex-aarch64-pc-windows-msvc.exe')


class Delay:
    def __init__(self):
        self.active = False
        self.since = None

    def update(self, now, high, recovered):
        changing = recovered if self.active else high
        if changing:
            if self.since is None:
                self.since = now
            if now - self.since >= (15 if self.active else 6):
                self.active = not self.active
                self.since = None
        else:
            self.since = None
        return self.active


def eligible(proc, roots, user, owners=None):
    if proc.username() != user:
        return None
    cwd = Path(proc.cwd()).resolve(strict=True)
    label = next((name for root, name in roots if cwd.is_relative_to(root)), None)
    if not label:
        return None
    # Windows ancestry is immutable. Cache by psutil identity (PID and creation
    # time), not PID alone. Recheck the live owner and project on every pass.
    owner = owners.get(proc) if owners is not None else None
    if owner is None:
        owner = next((p for p in proc.parents() if p.name().lower() in AGENTS
                      and p.username()==user), None)
    if owner is not None and owner.is_running() and owner.username()==user:
        if owners is not None:
            owners[proc] = owner
        return label
    return None


class MemoryGuard:
    """Short, consecutive rising samples can trigger admission control before saturation."""
    def __init__(self):
        self.samples = []
        self.reason = None
        self.recovery = None

    def update(self, now, ram, threshold, available=None):
        if self.samples and not 0 < now-self.samples[-1][0] <= 6:
            self.samples.clear()
            self.recovery = None
        self.samples = self.samples[-2:]+[(now,ram)]
        rapid = False
        if len(self.samples)==3 and ram>=70:
            (start,first),(_,middle),_ = self.samples
            rapid = (now-start>=3 and first<middle<ram and ram-first>=6
                     and ram+8*(ram-first)/(now-start)>=95)
        low = available is not None and available<=1024**3
        if ram>=95 or low or rapid:
            self.reason = 'RAM crítica' if ram>=95 or low else 'RAM en ascenso rápido'
            self.recovery = None
        elif self.reason:
            if ram>=threshold-3 or (available is not None and available<1.5*1024**3):
                self.recovery = None
            elif self.recovery is None:
                self.recovery = now
            elif now-self.recovery>=15:
                self.reason = None
                self.recovery = None
        return self.reason


class Governor:
    def __init__(self, ps):
        self.ps = ps
        self.user = ps.Process().username()
        self.supported = hasattr(ps, 'BELOW_NORMAL_PRIORITY_CLASS')
        self.mode = 'observe'
        self.changed = {}
        self.external = {}
        self.owners = {}
        self.reset()
        self.status = {}

    def reset(self):
        profile = CPU_LEVELS.get(self.mode, CPU_LEVELS['balanced']) if LIMITS[self.mode] else {}
        self.cpu_delays = {threshold: Delay() for levels in profile.values() for threshold in levels}
        self.memory_guard = MemoryGuard()
        self.resource_gate = Delay()
        self.resource_reasons = []

    def restore(self, keep=()):
        for pid, (proc, expected) in list(self.changed.items()):
            if pid in keep:
                continue
            try:
                if proc.is_running():
                    if proc.nice() != expected:
                        self.external[pid] = proc
                    elif proc.is_running():
                        proc.nice(self.ps.NORMAL_PRIORITY_CLASS)
            except self.ps.NoSuchProcess:
                pass
            except (self.ps.Error, OSError):
                continue
            del self.changed[pid]

    def regulation(self, cpu, ram, rate, now):
        limits = LIMITS[self.mode]
        if not limits:
            return {}, set(), []
        _, _, memory, disk = limits
        profile = CPU_LEVELS.get(self.mode, CPU_LEVELS['balanced'])
        active = {threshold for threshold, delay in self.cpu_delays.items()
                  if delay.update(now, cpu >= threshold, cpu < threshold - 5)}
        resource_reasons = []
        if ram >= memory:
            resource_reasons.append('RAM')
        if rate is not None and rate >= disk:
            resource_reasons.append('disco')
        resource_hold = self.resource_gate.update(
            now, bool(resource_reasons), ram < memory - 3 and (rate is None or rate < disk * .8))
        if resource_reasons or not resource_hold:
            self.resource_reasons = resource_reasons
        cpu_holds = {priority for priority, (_, _, admission) in profile.items()
                     if admission in active}
        levels = {priority: 2 if idle in active else int(below in active)
                  for priority, (below, idle, _) in profile.items()}
        return levels, cpu_holds, self.resource_reasons if resource_hold else []

    def adjust(self, proc, level):
        pid = proc.pid
        normal = self.ps.NORMAL_PRIORITY_CLASS
        below = self.ps.BELOW_NORMAL_PRIORITY_CLASS
        idle = getattr(self.ps, 'IDLE_PRIORITY_CLASS', below)
        desired = (normal, below, idle)[level]
        current = proc.nice()
        change = self.changed.get(pid)
        owned = change is not None and change[0] == proc
        if owned and current != change[1]:
            del self.changed[pid]
            self.external[pid] = proc
            owned = False
        if current == normal and desired == normal:
            return 'Sin cambios', False
        if self.external.get(pid) == proc or (not owned and current != normal):
            return 'Prioridad personalizada', False
        if owned and (desired == normal or self.mode == 'observe'):
            return 'Restaurando', False
        target = 'baja' if desired == idle and idle != below else 'inferior'
        if self.mode == 'observe':
            return f'Simulación · normal → {target}', False
        if current != desired:
            if not proc.is_running():
                return 'Sin cambios', False
            proc.nice(desired)
            self.changed[pid] = (proc, desired)
        return f'Normal → {target}', True

    def tick(self, db, cpu, ram, rate, candidates, mode, now, priorities=None, available=None):
        if mode != self.mode:
            self.mode = mode
            self.reset()
        levels, cpu_holds, resource_reasons = self.regulation(cpu, ram, rate, now)
        threshold = (LIMITS[mode] or LIMITS['balanced'])[2]
        guard = self.memory_guard.update(now,ram,threshold,available)
        if guard and mode!='max':
            resource_reasons = [r for r in resource_reasons if r!='RAM'] + ['RAM']
        priorities = dict(priorities) if priorities is not None else {}
        roots = []
        if self.supported and candidates:
            roots = sorted(((Path(root), label) for root, label in db.execute('SELECT root,label FROM projects')),
                           key=lambda pair: len(pair[0].parts), reverse=True)
            for _, label in roots:
                priorities.setdefault(label, 'normal')
        elif (cpu_holds or resource_reasons) and not priorities:
            priorities = dict.fromkeys((label for label, in db.execute('SELECT label FROM projects')), 'normal')
        rows, keep = [], set()
        errors = 0
        self.owners = {p:self.owners[p] for p,_ in candidates if p in self.owners}
        for proc, name in candidates if roots else ():
            try:
                label = eligible(proc, roots, self.user, self.owners)
                if not label or not proc.is_running():
                    continue
                action, retain = self.adjust(proc, levels.get(priorities[label], 0))
                if retain:
                    keep.add(proc.pid)
                rows.append([label, name, proc.pid, action])
            except self.ps.NoSuchProcess:
                continue
            except (self.ps.Error, OSError, RuntimeError, ValueError):
                errors += 1
        self.restore(keep)
        self.external = {pid: proc for pid, proc in self.external.items() if proc.is_running()}
        affected = sorted(label for label, priority in priorities.items()
                          if resource_reasons or priority in cpu_holds)
        active_priorities = set(priorities.values()) or {'normal'}
        reasons = (['CPU'] if active_priorities & cpu_holds else []) + resource_reasons
        self.status = dict(mode=mode, memory_guard=guard, available_mb=None if available is None else round(available/2**20),
                           rows=rows, errors=errors, pending=len(self.changed)-len(keep),
                           pressure=any(levels.get(priority, 0) for priority in active_priorities),
                           hold=bool(reasons), holds=affected, reasons=reasons,
                           priorities=priorities, levels=levels, supported=self.supported, at=time.time())
