"""Focused tests for recursive diary discovery.

All extraction work is mocked; these tests only use temporary diary files.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from heartscale.scheduler import _extract_recent_diaries


def _config(diary_root: Path):
    return SimpleNamespace(
        diary=SimpleNamespace(dir=diary_root, extensions=[".md", ".txt"])
    )


def _memory(linked_diary: str):
    return SimpleNamespace(linked_diary=linked_diary)


def _run_scan(
    diary_root: Path,
    *,
    today: str = "2026-08-15",
    days_back: int = 7,
    processed: tuple[str, ...] = (),
):
    db = MagicMock()
    db.get_all_memories.return_value = [_memory(name) for name in processed]
    judge = MagicMock()

    with patch("heartscale.scheduler.extract_diary") as extract:
        extract.return_value = [MagicMock()]
        count = _extract_recent_diaries(
            _config(diary_root),
            db,
            judge,
            today,
            days_back=days_back,
        )

    return count, extract


def test_discovers_nested_month_directory(tmp_path: Path) -> None:
    diary = tmp_path / "归澜26年8月日记" / "2026-08-15.md"
    diary.parent.mkdir()
    diary.write_text("内容", encoding="utf-8")

    count, extract = _run_scan(tmp_path)

    assert count == 1
    extract.assert_called_once()
    assert extract.call_args.args[0] == diary


def test_discovers_legacy_root_diary(tmp_path: Path) -> None:
    diary = tmp_path / "2026-08-14.md"
    diary.write_text("旧目录日记", encoding="utf-8")

    count, extract = _run_scan(tmp_path)

    assert count == 1
    assert extract.call_args.args[0] == diary


def test_discovers_configured_extensions_recursively(tmp_path: Path) -> None:
    month = tmp_path / "归澜26年8月日记"
    month.mkdir()
    markdown = month / "2026-08-14.md"
    text = month / "2026-08-15.txt"
    markdown.write_text("md", encoding="utf-8")
    text.write_text("txt", encoding="utf-8")

    count, extract = _run_scan(tmp_path)

    assert count == 2
    assert {item.args[0] for item in extract.call_args_list} == {markdown, text}


def test_ignores_undated_readme_and_files_outside_root(tmp_path: Path) -> None:
    month = tmp_path / "归澜26年8月日记"
    month.mkdir()
    (month / "README.md").write_text("说明", encoding="utf-8")
    outside = tmp_path.parent / "2026-08-15.md"
    outside.write_text("不应扫描", encoding="utf-8")

    count, extract = _run_scan(tmp_path)

    assert count == 0
    extract.assert_not_called()


def test_preserves_date_window_and_future_filter(tmp_path: Path) -> None:
    month = tmp_path / "归澜26年8月日记"
    month.mkdir()
    in_window = month / "2026-08-08.md"
    too_old = month / "2026-08-07.md"
    future = month / "2026-08-16.md"
    for diary in (in_window, too_old, future):
        diary.write_text(diary.name, encoding="utf-8")

    count, extract = _run_scan(tmp_path, today="2026-08-15", days_back=7)

    assert count == 1
    extract.assert_called_once()
    assert extract.call_args.args[0] == in_window


def test_skips_already_processed_diary(tmp_path: Path) -> None:
    diary = tmp_path / "归澜26年8月日记" / "2026-08-15.md"
    diary.parent.mkdir()
    diary.write_text("内容", encoding="utf-8")

    count, extract = _run_scan(tmp_path, processed=(diary.name,))

    assert count == 0
    extract.assert_not_called()


def test_same_diary_filename_is_not_extracted_twice(tmp_path: Path) -> None:
    root_diary = tmp_path / "2026-08-15.md"
    nested_diary = tmp_path / "归澜26年8月日记" / "2026-08-15.md"
    nested_diary.parent.mkdir()
    root_diary.write_text("旧位置", encoding="utf-8")
    nested_diary.write_text("新位置", encoding="utf-8")

    count, extract = _run_scan(tmp_path)

    assert count == 1
    extract.assert_called_once()


def test_missing_root_is_a_noop(tmp_path: Path) -> None:
    diary_root = tmp_path / "missing"

    count, extract = _run_scan(diary_root)

    assert count == 0
    extract.assert_not_called()
