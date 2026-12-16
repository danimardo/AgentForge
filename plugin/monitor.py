"""Local CCAM adapter. Never persist raw command output."""
import datetime as dt
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time


def folder():
    root = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share")) / "AgentForge"
    root.mkdir(exist_ok=True, parents=True)
    return root


def connect():
    db = sqlite3.connect(folder() / "monitor.sqlite", timeout=3)
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE IF NOT EXISTS state(k TEXT PRIMARY KEY,v TEXT)")
    return db


def get(db, key, default=None):
    row = db.execute("SELECT v FROM state WHERE k=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def put(db, key, value):
    db.execute("INSERT OR REPLACE INTO state VALUES(?,?)", (key, json.dumps(value)))


def instant(value):
    try:
        date = dt.datetime.fromisoformat(value)
        if date.year >= 2000 and date.tzinfo:
            return int(date.timestamp())
    except (ValueError, TypeError, OverflowError, OSError):
        pass
    return None


def window(raw):
    raw = raw or {}
    p = raw.get("percent")
    valid = raw.get("known") is True and type(p) in (int, float) and 0 <= p <= 100
    reset = instant(raw.get("resets_at"))
    local = dt.datetime.fromtimestamp(reset).strftime("%d/%m %H:%M") if reset else None
    return dict(p=p if valid else None, reset=reset, local=local)


def normalize(rows, previous):
    if not isinstance(rows, list) or not rows:
        raise ValueError("CCAM")
    old = {r["name"]: r for r in previous}
    result = []
    for r in rows:
        name = r["name"][:100]
        status = r.get("status")
        if status not in ("ok", "logged_out", "expired", "network_error", "unauthorized"):
            status = "unknown"
        limits = r.get("limits") or {}
        entry = dict(name=name, status=status, at=instant(r.get("at")),
                     five=window(limits.get("five_hour")), week=window(limits.get("weekly")),
                     models=[dict(name=m["name"][:50], **window(m.get("window")))
                             for m in limits.get("scoped") or []])
        if status != "ok" and name in old:
            entry = dict(old[name], status=status)
        result.append(entry)
    return result


def query(mode):
    cmd = ["ccam", "usage", "--json"]
    if mode == "cache":
        cmd += ["--source", "cache"]
    else:
        cmd += ["--source", "live", "--no-cache"]
        if mode == "renew":
            cmd.append("--refresh")
    run = subprocess.run(cmd, capture_output=True, timeout=45 if mode == "renew" else 18,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return json.loads(run.stdout)


DEFAULTS = {"days": 30, "visible": 60, "active": 300, "idle": 900}


def settings(db):
    return {**DEFAULTS, **get(db, "settings", {})}


def history(db, accounts, now):
    db.execute("""CREATE TABLE IF NOT EXISTS history(
       name TEXT, at INTEGER, data TEXT, PRIMARY KEY(name,at))""")
    days = settings(db)["days"]
    cutoff = now - days * 86400
    db.execute("DELETE FROM history WHERE at < ?", (cutoff,))
    if days:
        for a in accounts:
            if a["status"] == "ok" and a["at"] and cutoff <= a["at"] <= now+60:
                db.execute("INSERT OR IGNORE INTO history VALUES(?,?,?)",
                           (a["name"], a["at"], json.dumps(a)))


def configure(db, args):
    with db:
        cfg = settings(db)
        if args == ["clear"]:
            history(db, [], int(time.time()))
            db.execute("DELETE FROM history")
            db.execute("DELETE FROM state WHERE k='accounts'")
            for table in ("events", "activity"):
                if db.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone():
                    db.execute("DELETE FROM " + table)
        elif args:
            key, raw = args
            value = int(raw)
            if key not in cfg or not (0 <= value <= 365 if key == "days" else 60 <= value <= 86400):
                raise ValueError("days 0..365, intervals 60..86400")
            cfg[key] = value
            put(db, "settings", cfg)
            if key == "days":
                history(db, [], int(time.time()))
        print(json.dumps(cfg))


def quotas(db, mode, interval=60):
    now = int(time.time())
    db.execute("BEGIN IMMEDIATE")
    prev = get(db, "accounts", [])
    until = get(db, "lease", 0)
    last = get(db, "last", 0)
    due = any(last < w["reset"] <= now for r in prev
              for w in [r["five"], r["week"], *r["models"]] if w["reset"])
    if until > now or (mode == "cache" and prev) or (
            mode == "poll" and now-last < interval and not due):
        db.commit()
        return dict(accounts=prev, busy=until > now, error=get(db, "error", False))
    put(db, "lease", now+55)
    db.commit()
    error = False
    try:
        prev = normalize(query(mode), prev)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        error = True
    with db:
        history(db, prev, now)
        put(db, "accounts", prev)
        put(db, "lease", 0)
        put(db, "error", error)
        if mode != "cache":
            put(db, "last", now)
    return dict(accounts=prev, busy=False, error=error)


def main():
    db = connect()
    mode = sys.argv[1]
    if mode == "settings":
        configure(db, sys.argv[2:])
    elif mode in ("poll", "cache", "retry", "renew", "active", "idle"):
        cfg = settings(db)
        period = cfg.get(mode, cfg["visible"])
        result = quotas(db, "poll" if mode in ("active", "idle") else mode, period)
        print(json.dumps(dict(result, settings=cfg)))
    else:
        raise ValueError("unknown action")


if __name__ == "__main__":
    main()
