"""Size-based rotation for nginx access logs.

Rotation stays on the local filesystem: read the size of each matching log,
gzip it once it reaches the threshold, then drop archives past the retention
count. Archive names embed a UTC timestamp so plain lexical sorting is also
chronological sorting.
"""

from __future__ import annotations

import gzip
import re
import shutil
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ARCHIVE_SUFFIX = ".gz"
STAMP_FORMAT = "%Y%m%dT%H%M%SZ"
DEFAULT_KEEP = 7
DEFAULT_PATTERN = "*.log"


class RotationError(Exception):
    """Raised when a log file or directory cannot be rotated."""


@dataclass(frozen=True)
class Rotation:
    """One log file that crossed the size threshold."""

    source: Path
    archive: Path
    original_bytes: int
    compressed_bytes: int

    def describe(self) -> str:
        return f"{self.source.name} -> {self.archive.name} ({self.original_bytes} bytes)"


def archive_stamp(moment: datetime | None = None) -> str:
    moment = moment or datetime.now(timezone.utc)
    return moment.strftime(STAMP_FORMAT)


def archive_path(path: Path, stamp: str | None = None) -> Path:
    path = Path(path)
    return path.with_name(f"{path.name}.{stamp or archive_stamp()}{ARCHIVE_SUFFIX}")


def archive_pattern(path: Path) -> re.Pattern[str]:
    path = Path(path)
    return re.compile(rf"^{re.escape(path.name)}\.\d{{8}}T\d{{6}}Z\.gz$")


def list_logs(directory: Path, pattern: str = DEFAULT_PATTERN) -> list[Path]:
    root = Path(directory)
    if not root.is_dir():
        raise RotationError(f"not a directory: {root}")
    return sorted(item for item in root.glob(pattern) if item.is_file())


def should_rotate(path: Path, max_bytes: int) -> bool:
    if max_bytes <= 0:
        raise RotationError("max_bytes must be positive")
    path = Path(path)
    return path.is_file() and path.stat().st_size >= max_bytes


def find_archives(path: Path) -> list[Path]:
    path = Path(path)
    pattern = archive_pattern(path)
    return sorted(item for item in path.parent.iterdir() if item.is_file() and pattern.match(item.name))


def compress(path: Path, target: Path) -> int:
    with path.open("rb") as source, gzip.open(target, "wb") as sink:
        shutil.copyfileobj(source, sink)
    return target.stat().st_size


def prune(path: Path, keep: int = DEFAULT_KEEP) -> list[Path]:
    if keep < 0:
        raise RotationError("keep must not be negative")
    archives = find_archives(path)
    stale = archives[: max(0, len(archives) - keep)]
    for item in stale:
        item.unlink()
    return stale


def rotate(
    path: Path,
    max_bytes: int,
    keep: int = DEFAULT_KEEP,
    dry_run: bool = False,
    stamp: str | None = None,
) -> Rotation | None:
    path = Path(path)
    if not path.is_file():
        raise RotationError(f"missing log file: {path}")
    original_bytes = path.stat().st_size
    if not should_rotate(path, max_bytes):
        return None
    target = archive_path(path, stamp)
    if dry_run:
        return Rotation(path, target, original_bytes, 0)
    compressed_bytes = compress(path, target)
    path.unlink()
    prune(path, keep)
    return Rotation(path, target, original_bytes, compressed_bytes)


def rotate_dir(
    directory: Path,
    max_bytes: int,
    keep: int = DEFAULT_KEEP,
    dry_run: bool = False,
    pattern: str = DEFAULT_PATTERN,
    stamp: str | None = None,
) -> list[Rotation]:
    rotations: list[Rotation] = []
    for path in list_logs(directory, pattern):
        rotation = rotate(path, max_bytes, keep=keep, dry_run=dry_run, stamp=stamp)
        if rotation is not None:
            rotations.append(rotation)
    return rotations
