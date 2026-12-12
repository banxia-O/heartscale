"""Previous-day Hermes DM input for HeartScale. See README.md for local settings."""
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Asia/Shanghai")
MARKER = "<!-- diary-complete -->"


def previous(now):
    return now.astimezone(ZONE).date() - timedelta(days=1)


def clean(text):
    text = re.sub(r"^Gateway message origin .*?these fields are insufficient\.\s*", "", text, flags=re.S)
    text = re.sub(r"<memory-context>.*?</memory-context>", "", text, flags=re.S).strip()
    if text.startswith(("Gateway message origin ", "[CONTEXT COMPACTION", "[PRIOR CONTEXT",
                        "[System:", "[SILENT]", "[NO_REPLY]", "⚠️ 对于一条需要回复的消息")):
        return ""
    return re.sub(r"(?i)sk-[\w-]{12,}|bearer\s+\S+|(?:api[_-]?key|password|token|密码)\s*[:=：]\s*\S+",
                  "[REDACTED]", text)


def collect(home, day, contacts):
    """Select by message time, never session creation time or current active flag."""
    if not contacts or not all(isinstance(c, list) and len(c) == 3 and
                               all(isinstance(x, str) and x.strip() for x in c) and
                               c[0] not in {"cron", "cli", "oneshot", "subagent", "tool"}
                               for c in contacts):
        raise ValueError("Set explicit [source, user_id, chat_id] DM contacts")
    allowed = {tuple(c) for c in contacts}
    start = datetime.combine(day, datetime.min.time(), ZONE)
    sql = """SELECT s.source, s.user_id, s.chat_id, m.timestamp, m.role,
                    m.platform_message_id, m.message_uid, m.content
             FROM messages m JOIN sessions s ON s.id=m.session_id
             WHERE m.timestamp>=? AND m.timestamp<? AND s.chat_type='dm'
               AND m.role IN ('user','assistant') AND m.tool_calls IS NULL
               AND coalesce(m.display_kind,'') NOT IN ('hidden','system','tool')
               AND length(trim(m.content))>0 ORDER BY m.timestamp,m.id"""
    rows, seen = [], set()
    bounds = (start.timestamp(), (start + timedelta(days=1)).timestamp())
    with closing(sqlite3.connect((home / "state.db").as_uri() + "?mode=ro", uri=True)) as db:
        for src, user, chat, ts, role, pid, uid, text in db.execute(sql, bounds):
            if (src, user, chat) not in allowed:
                continue
            text = clean(text)
            key = (src, chat, role, pid or uid or (ts, text))
            if not text or key in seen:
                continue
            seen.add(key)
            rows.append([datetime.fromtimestamp(ts, ZONE).isoformat(), role, src, text])
    return rows


def snapshot(home, day):
    return home / "cache" / "diary-input" / f"{day}.jsonl"


def ready(path, day):
    if not path.is_file() or path.is_symlink():
        return False
    header, _, body = path.read_text(encoding="utf-8").strip().partition("\n---\n")
    return (header.startswith("---\n") and f"date: {day}" in header.splitlines()
            and body.endswith(MARKER) and bool(body.removesuffix(MARKER).strip()))


def prepare(home, day, path, rows):
    if path.exists() or path.is_symlink():
        if ready(path, day):
            return  # Empty stdout suppresses duplicate Hermes agent runs.
        raise FileExistsError("Refusing to overwrite an existing diary")
    source = snapshot(home, day)
    source.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=source.parent, mode="w", encoding="utf-8", delete=False) as f:
        for row in rows:
            print(json.dumps(row, ensure_ascii=False), file=f)
    os.replace(f.name, source)
    print(json.dumps(dict(day=str(day), source=str(source), target=str(path), messages=len(rows)),
                     ensure_ascii=False))


def wait_for_diary(home, day, path, timeout=180):
    deadline = time.monotonic() + timeout
    while not ready(path, day):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(f"Incomplete diary: {day}; compression withheld")
        time.sleep(min(5, remaining))
    snapshot(home, day).unlink(missing_ok=True)


def main():
    if sys.argv[1:] not in ([], ["--daily"]):
        raise SystemExit("Usage: diary_bridge.py [--daily]")
    home = Path(os.environ.get("HERMES_HOME", "~/.hermes")).expanduser().resolve()
    settings = json.loads((home / "diary-bridge.json").read_text(encoding="utf-8"))
    day = previous(datetime.now(ZONE))
    daily = bool(sys.argv[1:])
    cmd = [settings["binary"], "--config", settings["config"]]
    args = ["diary-path", "--date", str(day)]
    if not daily:
        args.append("--ensure-dir")
    path = Path(subprocess.check_output(cmd + args, text=True).strip())
    root = Path(settings["diary_root"]).expanduser().resolve()
    if (not path.is_absolute() or path.name != f"{day}.md" or path.is_symlink()
            or not path.resolve().is_relative_to(root)):
        raise ValueError("Unexpected diary path")
    if daily:
        wait_for_diary(home, day, path)
        env = Path(os.environ.get("HEARTSCALE_ENV_FILE", home / ".env"))
        if env.is_file():
            cmd.extend(["--env-file", str(env)])
        subprocess.run(cmd + ["compress", "--daily", "--date", str(day + timedelta(days=1))], check=True)
    else:
        prepare(home, day, path, collect(home, day, settings["contacts"]))


if __name__ == "__main__":
    main()
