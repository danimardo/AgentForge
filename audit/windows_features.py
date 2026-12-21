"""Optional per-user Windows startup and local desktop alerts."""
import os
from pathlib import Path
import subprocess
import sys
import time

_RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'
_NAME = 'AgentForgeObserver'
_ROOT = Path(__file__).resolve().parent.parent


def _command():
    pythonw = Path(sys.executable).resolve().with_name('pythonw.exe')
    if not pythonw.is_file():
        raise OSError('pythonw.exe is unavailable')
    return subprocess.list2cmdline([str(pythonw), '-I', str(_ROOT / 'agentforge.py'), 'resources', 'serve'])


def startup_enabled():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN) as key:
            value, _ = winreg.QueryValueEx(key, _NAME)
        return value == _command()
    except (ImportError, OSError):
        return False


def set_startup(enabled):
    try:
        import winreg
    except ImportError as exc:
        raise OSError('Windows startup is unavailable') from exc
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, _RUN, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, _NAME, 0, winreg.REG_SZ, _command())
        else:
            try:
                winreg.DeleteValue(key, _NAME)
            except FileNotFoundError:
                pass


def _notify(title, message):
    if os.name != 'nt':
        return
    # Text travels via environment, never interpolated into the PowerShell script.
    script = ("Add-Type -AssemblyName System.Windows.Forms; "
              "$n=New-Object System.Windows.Forms.NotifyIcon; "
              "$n.Icon=[System.Drawing.SystemIcons]::Information; $n.Visible=$true; "
              "$n.ShowBalloonTip(5000,$env:AGENTFORGE_ALERT_TITLE,$env:AGENTFORGE_ALERT_BODY,"
              "[System.Windows.Forms.ToolTipIcon]::Warning); Start-Sleep -Seconds 6; $n.Dispose()")
    env = os.environ.copy()
    env.update(AGENTFORGE_ALERT_TITLE=title, AGENTFORGE_ALERT_BODY=message)
    try:
        subprocess.Popen(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script],
                         env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except OSError:
        pass


class Alerts:
    """Alert once per incident; CPU and unresolved errors must persist for 60 seconds."""
    def __init__(self):
        self._since = {}
        self._sent = set()

    def check(self, cpu, ram, errors, alive, memory_guard=None):
        now = time.monotonic()
        conditions = {'cpu': (cpu is not None and cpu >= 90, 60, 'CPU alta sostenida'),
                      'ram': (memory_guard=='RAM crítica' or (ram is not None and ram >= 95), 0, 'Memoria crítica'),
                      'observer': (alive is False, 0, 'Observador detenido')}
        for project, count in (errors or {}).items():
            conditions['error:' + str(project)] = (count >= 3, 60, 'Errores sin resolver: ' + str(project))
        for key in set(self._since) - set(conditions):
            self._since.pop(key, None)
            self._sent.discard(key)
        for key, (active, delay, message) in conditions.items():
            if not active:
                self._since.pop(key, None)
                self._sent.discard(key)
            else:
                self._since.setdefault(key, now)
                if key not in self._sent and now - self._since[key] >= delay:
                    self._sent.add(key)
                    _notify('AgentForge', message)
