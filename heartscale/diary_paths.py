"""Deterministic path helpers for date-based diary files."""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo


_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_SHANGHAI = ZoneInfo("Asia/Shanghai")


def parse_target_date(value: date | str) -> date:
    """Return a validated diary date.

    Strings must use the canonical ``YYYY-MM-DD`` format.
    """
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str) or _DATE_PATTERN.fullmatch(value) is None:
        raise ValueError("date must use valid YYYY-MM-DD format")

    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("date must use valid YYYY-MM-DD format") from exc

    if parsed.isoformat() != value:
        raise ValueError("date must use valid YYYY-MM-DD format")
    return parsed


def shanghai_today(now: datetime | None = None) -> date:
    """Return the calendar date in Asia/Shanghai.

    ``now`` is injectable so timezone-boundary behavior remains testable.
    """
    current = now or datetime.now(_SHANGHAI)
    if current.tzinfo is None:
        current = current.replace(tzinfo=_SHANGHAI)
    return current.astimezone(_SHANGHAI).date()


def resolve_diary_path(
    diary_root: str | Path,
    target_date: date | str,
    *,
    ensure_dir: bool = False,
) -> Path:
    """Resolve a diary file path for ``target_date`` under ``diary_root``.

    When requested, only the parent directory is created. Existing diary files
    are never opened, truncated, or overwritten.
    """
    target = parse_target_date(target_date)
    root = Path(diary_root).expanduser().resolve()
    month_dir = root / f"归澜{target:%y}年{target.month}月日记"
    if ensure_dir:
        month_dir.mkdir(parents=True, exist_ok=True)
    return month_dir / f"{target.isoformat()}.md"
