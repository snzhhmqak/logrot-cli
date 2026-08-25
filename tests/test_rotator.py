import gzip
import tempfile
import unittest
from pathlib import Path

from logrot.rotator import (
    RotationError,
    archive_path,
    find_archives,
    list_logs,
    prune,
    rotate,
    rotate_dir,
    should_rotate,
)

STAMP = "20240501T120000Z"


def write_log(directory, name="access.log", size=64):
    path = Path(directory) / name
    path.write_bytes(b"x" * size)
    return path


class ShouldRotateTest(unittest.TestCase):
    def test_threshold_is_inclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_log(tmp, size=1024)
            self.assertTrue(should_rotate(path, 1024))
            self.assertFalse(should_rotate(path, 2048))

    def test_zero_threshold_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_log(tmp)
            with self.assertRaises(RotationError):
                should_rotate(path, 0)


class RotateTest(unittest.TestCase):
    def test_small_file_is_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_log(tmp, size=10)
            self.assertIsNone(rotate(path, max_bytes=100, stamp=STAMP))
            self.assertTrue(path.exists())

    def test_large_file_becomes_gzip_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_log(tmp, size=4096)
            rotation = rotate(path, max_bytes=1024, keep=3, stamp=STAMP)
            self.assertIsNotNone(rotation)
            self.assertFalse(path.exists())
            self.assertEqual(rotation.archive, archive_path(path, STAMP))
            with gzip.open(rotation.archive, "rb") as handle:
                self.assertEqual(len(handle.read()), 4096)
            self.assertGreater(rotation.compressed_bytes, 0)

    def test_dry_run_keeps_the_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_log(tmp, size=4096)
            rotation = rotate(path, max_bytes=1024, dry_run=True, stamp=STAMP)
            self.assertIsNotNone(rotation)
            self.assertTrue(path.exists())
            self.assertEqual(rotation.compressed_bytes, 0)

    def test_missing_file_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(RotationError):
                rotate(Path(tmp) / "absent.log", max_bytes=10)

    def test_archive_names_sort_chronologically(self):
        first = archive_path(Path("/tmp/access.log"), "20240101T000000Z")
        second = archive_path(Path("/tmp/access.log"), "20240201T000000Z")
        self.assertLess(first.name, second.name)


class PruneTest(unittest.TestCase):
    def test_old_archives_are_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_log(tmp, size=4096)
            for stamp in ("20240101T000000Z", "20240102T000000Z", "20240103T000000Z"):
                rotate(path, max_bytes=1024, keep=10, stamp=stamp)
                path.write_bytes(b"x" * 4096)
            self.assertEqual(len(find_archives(path)), 3)
            removed = prune(path, keep=2)
            self.assertEqual(len(removed), 1)
            self.assertEqual(len(find_archives(path)), 2)

    def test_negative_keep_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_log(tmp)
            with self.assertRaises(RotationError):
                prune(path, keep=-1)


class RotateDirTest(unittest.TestCase):
    def test_only_matching_files_rotate(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_log(tmp, "access.log", size=4096)
            write_log(tmp, "notes.txt", size=4096)
            rotations = rotate_dir(tmp, max_bytes=1024, keep=5, stamp=STAMP)
            self.assertEqual([item.source.name for item in rotations], ["access.log"])
            self.assertTrue((Path(tmp) / "notes.txt").exists())

    def test_missing_directory_raises(self):
        with self.assertRaises(RotationError):
            list_logs("/definitely/not/here")
