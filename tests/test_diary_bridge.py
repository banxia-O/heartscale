"""Hermes examples use only synthetic DMs and isolated paths."""
import importlib.util
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "bridge", Path(__file__).parents[1] / "open-diary" / "diary_bridge.py")
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)


def test_midnight_dm_scope_and_replay(tmp_path):
    day = bridge.previous(datetime.fromisoformat("2026-12-31T16:01:00+00:00"))
    assert str(day) == "2026-12-31"
    start = datetime.fromisoformat("2026-12-31T00:00:00+08:00").timestamp()
    with sqlite3.connect(tmp_path / "state.db") as db:
        db.executescript("""
        CREATE TABLE sessions(id,source,chat_type,user_id,chat_id);
        INSERT INTO sessions VALUES(1,'feishu','dm','a','c'),(2,'feishu','dm','b','c'),
          (3,'feishu','group','a','c'),(4,'cron','dm','a','c');
        CREATE TABLE messages(id INTEGER PRIMARY KEY, session_id, timestamp, role,
          platform_message_id, message_uid, content, tool_calls, display_kind);
        """)
        def add(offset, uid, session=1, role="user", text="hello", pid=None):
            db.execute("INSERT INTO messages VALUES(NULL,?,?,?,?,?,?,NULL,NULL)",
                       (session, start + offset, role, pid, uid, text))
        add(-1, "old")
        add(0, "first", pid="p")
        add(1, "copy", pid="p")
        add(2, "second")
        add(3, "second")
        for sid in [2, 3, 4]:
            add(4, "unrelated", sid)
        add(5, "tool", role="tool")
        add(86399.9, "reply", role="assistant", text="x" * 600 + "<memory-context>old</memory-context>")
        add(86400, "future")
    rows = bridge.collect(tmp_path, day, [["feishu", "a", "c"]])
    assert [r[-1] for r in rows] == ["hello", "hello", "x" * 600]
    with pytest.raises(ValueError):
        bridge.collect(tmp_path, day, [])


def test_private_manifest_and_completion(tmp_path, capsys):
    day = bridge.previous(datetime.fromisoformat("2026-12-14T00:01:00+08:00"))
    assert str(day) == "2026-12-13"  # Sunday
    path = tmp_path / f"{day}.md"
    bridge.prepare(tmp_path, day, path, [["time", "user", "chat", "private"]])
    output = capsys.readouterr().out
    assert "private" not in output.replace(str(tmp_path), "")
    source = Path(json.loads(output)["source"])
    assert source.stat().st_mode & 0o777 == 0o600
    path.write_text(f"---\ndate: {day}\n---\npartial")
    with pytest.raises(TimeoutError):
        bridge.wait_for_diary(tmp_path, day, path, timeout=0)
    assert source.exists()
    path.write_text(f"---\ndate: {day}\n---\ntext\n{bridge.MARKER}")
    bridge.wait_for_diary(tmp_path, day, path, timeout=0)
    assert not source.exists()
    bridge.prepare(tmp_path, day, path, [])
    assert not capsys.readouterr().out and not source.exists()

def test_daily_cli_handoff(tmp_path, monkeypatch, capsys):
    settings = dict(binary="heartscale", config=str(tmp_path / "config.yaml"),
                    diary_root=str(tmp_path), contacts=[["feishu", "a", "c"]])
    (tmp_path / "diary-bridge.json").write_text(json.dumps(settings))
    monkeypatch.setenv("HERMES_HOME", str(tmp_path))
    monkeypatch.setattr(bridge.sys, "argv", ["diary_bridge.py"])
    def diary_path(cmd, text):
        return str(tmp_path / (cmd[cmd.index("--date") + 1] + ".md"))
    monkeypatch.setattr(bridge.subprocess, "check_output", diary_path)
    monkeypatch.setattr(bridge, "collect", lambda *args: [])
    bridge.main()
    manifest = json.loads(capsys.readouterr().out)
    assert manifest["messages"] == 0
    day = manifest["day"]
    Path(manifest["target"]).write_text(f"---\ndate: {day}\n---\nNo interaction.\n{bridge.MARKER}")
    calls = []
    monkeypatch.setattr(bridge.subprocess, "run", lambda cmd, check: calls.append(cmd))
    monkeypatch.setattr(bridge.sys, "argv", ["diary_bridge.py", "--daily"])
    bridge.main()
    assert calls[0][-4:] == ["compress", "--daily", "--date", str(bridge.previous(
        bridge.datetime.now(bridge.ZONE)) + bridge.timedelta(days=1))]
