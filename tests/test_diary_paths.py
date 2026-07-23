"""Tests for deterministic diary path resolution and its CLI entry point."""

from __future__ import annotations

from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from click.testing import CliRunner

from heartscale.cli import main
from heartscale.diary_paths import resolve_diary_path, shanghai_today


@pytest.fixture
def runner() -> CliRunner:
    return CliRunner()


@pytest.fixture
def config_file(tmp_path: Path) -> tuple[Path, Path]:
    diary_root = tmp_path / "diary"
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        yaml.safe_dump(
            {"diary": {"dir": str(diary_root), "extensions": [".md", ".txt"]}},
            allow_unicode=True,
        ),
        encoding="utf-8",
    )
    return config_path, diary_root


@pytest.mark.parametrize(
    ("target", "relative_path"),
    [
        (date(2026, 6, 30), Path("归澜26年6月日记") / "2026-06-30.md"),
        ("2026-12-31", Path("归澜26年12月日记") / "2026-12-31.md"),
        ("2027-01-01", Path("归澜27年1月日记") / "2027-01-01.md"),
        ("2032-08-15", Path("归澜32年8月日记") / "2032-08-15.md"),
        ("2025-03-09", Path("归澜25年3月日记") / "2025-03-09.md"),
    ],
)
def test_resolve_diary_path_is_dynamic(
    tmp_path: Path,
    target: date | str,
    relative_path: Path,
) -> None:
    assert resolve_diary_path(tmp_path, target) == (tmp_path / relative_path).resolve()


@pytest.mark.parametrize("target", ["2026-08-01", "2026-08-19"])
def test_ensure_dir_creates_missing_month_on_any_day(tmp_path: Path, target: str) -> None:
    path = resolve_diary_path(tmp_path, target, ensure_dir=True)

    assert path.parent.is_dir()
    assert not path.exists()


def test_ensure_dir_is_idempotent_and_preserves_existing_diary(tmp_path: Path) -> None:
    path = resolve_diary_path(tmp_path, "2027-01-01", ensure_dir=True)
    path.write_text("已有内容", encoding="utf-8")

    second_path = resolve_diary_path(tmp_path, "2027-01-01", ensure_dir=True)

    assert second_path == path
    assert path.read_text(encoding="utf-8") == "已有内容"


@pytest.mark.parametrize(
    "invalid",
    ["", "2026-02-29", "2026-13-01", "not-a-date"],
)
def test_invalid_date_does_not_create_directories(tmp_path: Path, invalid: str) -> None:
    with pytest.raises(ValueError, match="YYYY-MM-DD"):
        resolve_diary_path(tmp_path, invalid, ensure_dir=True)

    assert list(tmp_path.iterdir()) == []


def test_shanghai_today_uses_asia_shanghai_calendar_day() -> None:
    utc_time = datetime(2026, 12, 31, 16, 30, tzinfo=timezone.utc)

    assert shanghai_today(utc_time) == date(2027, 1, 1)


def test_cli_stdout_is_only_absolute_path(
    runner: CliRunner,
    config_file: tuple[Path, Path],
) -> None:
    config_path, diary_root = config_file

    result = runner.invoke(
        main,
        ["--config", str(config_path), "diary-path", "--date", "2027-01-01"],
    )

    expected = diary_root / "归澜27年1月日记" / "2027-01-01.md"
    assert result.exit_code == 0, result.output
    assert result.output == f"{expected.resolve()}\n"
    assert not expected.parent.exists()


def test_cli_ensure_dir_has_no_provider_or_database_side_effects(
    runner: CliRunner,
    config_file: tuple[Path, Path],
) -> None:
    config_path, diary_root = config_file

    with patch("heartscale.cli._open_db") as open_db, patch(
        "heartscale.cli._make_judge"
    ) as make_judge:
        result = runner.invoke(
            main,
            [
                "--config",
                str(config_path),
                "diary-path",
                "--date",
                "2026-08-01",
                "--ensure-dir",
            ],
        )

    expected = diary_root / "归澜26年8月日记" / "2026-08-01.md"
    assert result.exit_code == 0, result.output
    assert result.output == f"{expected.resolve()}\n"
    assert expected.parent.is_dir()
    assert not expected.exists()
    open_db.assert_not_called()
    make_judge.assert_not_called()


def test_cli_invalid_date_fails_without_creating_directory(
    runner: CliRunner,
    config_file: tuple[Path, Path],
) -> None:
    config_path, diary_root = config_file

    result = runner.invoke(
        main,
        [
            "--config",
            str(config_path),
            "diary-path",
            "--date",
            "2027-02-29",
            "--ensure-dir",
        ],
    )

    assert result.exit_code != 0
    assert "YYYY-MM-DD" in result.output
    assert not diary_root.exists()
