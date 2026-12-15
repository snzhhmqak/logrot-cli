import argparse
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from logrot.cli import build_parser, main, positive_int


def write_log(directory, name="access.log", size=64):
    path = Path(directory) / name
    path.write_bytes(b"x" * size)
    return path


class ParserTest(unittest.TestCase):
    def test_defaults(self):
        args = build_parser().parse_args(["--dir", "/tmp"])
        self.assertEqual(args.keep, 7)
        self.assertEqual(args.max_bytes, 10485760)
        self.assertEqual(args.pattern, "*.log")
        self.assertFalse(args.dry_run)
        self.assertFalse(args.quiet)

    def test_zero_max_bytes_is_rejected(self):
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["--dir", "/tmp", "--max-bytes", "0"])

    def test_positive_int_helper(self):
        self.assertEqual(positive_int("2048"), 2048)
        with self.assertRaises(argparse.ArgumentTypeError):
            positive_int("-1")


class MainTest(unittest.TestCase):
    def test_missing_directory_exits_two(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            code = main(["--dir", "/definitely/not/here"])
        self.assertEqual(code, 2)
        self.assertIn("logrot:", stderr.getvalue())

    def test_nothing_to_rotate(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_log(tmp, size=8)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["--dir", tmp, "--max-bytes", "1024"])
            self.assertEqual(code, 0)
            self.assertIn("nothing to rotate", stdout.getvalue())

    def test_rotation_prints_archive_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_log(tmp, size=4096)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["--dir", tmp, "--max-bytes", "1024", "--keep", "3"])
            self.assertEqual(code, 0)
            self.assertIn("access.log -> access.log.", stdout.getvalue())
            self.assertIn(".gz", stdout.getvalue())

    def test_quiet_suppresses_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_log(tmp, size=4096)
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                code = main(["--dir", tmp, "--max-bytes", "1024", "--quiet"])
            self.assertEqual(code, 0)
            self.assertEqual(stdout.getvalue(), "")
