"""argparse front end for the log rotator."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .rotator import DEFAULT_KEEP, DEFAULT_PATTERN, RotationError, rotate_dir


def positive_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"not an integer: {value}") from exc
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return number


def non_negative_int(value: str) -> int:
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"not an integer: {value}") from exc
    if number < 0:
        raise argparse.ArgumentTypeError("must not be negative")
    return number


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="logrot", description="Rotate oversized nginx access logs.")
    parser.add_argument("--dir", required=True, type=Path, help="directory holding the log files")
    parser.add_argument(
        "--max-bytes",
        type=positive_int,
        default=10 * 1024 * 1024,
        help="rotate files at or above this size (default: 10485760)",
    )
    parser.add_argument("--keep", type=non_negative_int, default=DEFAULT_KEEP, help="gzipped archives to keep (default: 7)")
    parser.add_argument("--pattern", default=DEFAULT_PATTERN, help="glob for candidates (default: *.log)")
    parser.add_argument("--dry-run", action="store_true", help="print planned rotations without touching files")
    parser.add_argument("--quiet", action="store_true", help="print nothing unless a rotation fails")
    return parser


def run(args: argparse.Namespace) -> int:
    try:
        rotations = rotate_dir(args.dir, args.max_bytes, keep=args.keep, dry_run=args.dry_run, pattern=args.pattern)
    except RotationError as exc:
        print(f"logrot: {exc}", file=sys.stderr)
        return 2
    if args.quiet:
        return 0
    if not rotations:
        print("nothing to rotate")
        return 0
    for rotation in rotations:
        print(rotation.describe())
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
