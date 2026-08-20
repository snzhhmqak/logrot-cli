"""Rotate nginx access logs by size and keep a bounded set of archives."""

from .rotator import Rotation, RotationError, rotate, rotate_dir

__all__ = ["Rotation", "RotationError", "rotate", "rotate_dir"]
__version__ = "0.1.0"
