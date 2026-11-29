"""scripts/self_check.py の test。標準 library の unittest で走らせる。

python3 -I -B -m unittest discover -s scripts/tests -v
"""

from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import self_check  # noqa: E402


class JsonErrorTest(unittest.TestCase):
    def test_valid_json_passes(self) -> None:
        self.assertIsNone(self_check.json_error('{"required_checks": ["self-check"]}'))

    def test_invalid_json_fails(self) -> None:
        self.assertIn("読めない", self_check.json_error('{"a": }'))

    def test_empty_text_fails(self) -> None:
        self.assertIn("読めない", self_check.json_error(""))

    def test_duplicate_key_fails(self) -> None:
        self.assertIn("重複", self_check.json_error('{"a": 1, "a": 2}'))

    def test_nested_duplicate_key_fails(self) -> None:
        self.assertIn("重複", self_check.json_error('{"a": {"b": 1, "b": 1}}'))

    def test_nan_fails(self) -> None:
        self.assertIn("NaN", self_check.json_error('{"x": NaN}'))

    def test_infinity_fails(self) -> None:
        self.assertIn("Infinity", self_check.json_error('{"x": Infinity}'))

    def test_negative_infinity_fails(self) -> None:
        self.assertIn("-Infinity", self_check.json_error('{"x": -Infinity}'))


class RunTest(unittest.TestCase):
    def _run(self, files: dict[str, str], listed: list[str] | None = None) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path, text in files.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text, encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = self_check.run(root, list(files) if listed is None else listed)
        return code, output.getvalue()

    def test_clean_repo_passes(self) -> None:
        code, output = self._run(
            {
                ".github/repo-baseline.json": '{"required_checks": ["self-check"]}',
                "README.md": "{not json",
            }
        )
        self.assertEqual(code, 0, output)
        self.assertIn("JSON 1 件を見た。所見 0 件", output)

    def test_invalid_json_fails_with_annotation(self) -> None:
        code, output = self._run({"a.json": "{}", "b/c.json": '{"x": NaN}'})
        self.assertEqual(code, 1)
        self.assertIn("::error file=b/c.json::", output)
        self.assertIn("JSON 2 件を見た。所見 1 件", output)

    def test_no_json_fails(self) -> None:
        code, output = self._run({"README.md": "x"})
        self.assertEqual(code, 1)
        self.assertIn("検査する JSON の file が無い", output)

    def test_missing_tracked_file_fails(self) -> None:
        code, output = self._run({"a.json": "{}"}, listed=["a.json", "gone.json"])
        self.assertEqual(code, 1)
        self.assertIn("::error file=gone.json::file を読めない", output)

    def test_non_utf8_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.json").write_bytes(b'{"a": "\xff"}')
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = self_check.run(root, ["a.json"])
        self.assertEqual(code, 1)
        self.assertIn("::error file=a.json::file を読めない", output.getvalue())


class TrackedFilesTest(unittest.TestCase):
    def test_git_failure_returns_none(self) -> None:
        failure = subprocess.CalledProcessError(128, ["git"])
        with mock.patch.object(self_check.subprocess, "run", side_effect=failure):
            with contextlib.redirect_stderr(io.StringIO()) as error:
                self.assertIsNone(self_check.tracked_files(Path(".")))
        self.assertIn("git の追跡している file を読めない", error.getvalue())

    def test_missing_git_returns_none(self) -> None:
        with mock.patch.object(self_check.subprocess, "run", side_effect=FileNotFoundError("git")):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertIsNone(self_check.tracked_files(Path(".")))

    def test_splits_nul_separated_output(self) -> None:
        completed = subprocess.CompletedProcess(["git"], 0, stdout=b"a.json\0d i r/b.json\0")
        with mock.patch.object(self_check.subprocess, "run", return_value=completed):
            self.assertEqual(self_check.tracked_files(Path(".")), ["a.json", "d i r/b.json"])


class MainTest(unittest.TestCase):
    def test_rejects_arguments(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self_check.main(["x"]), 2)

    def test_git_failure_exits_2(self) -> None:
        with mock.patch.object(self_check, "tracked_files", return_value=None):
            self.assertEqual(self_check.main([]), 2)


if __name__ == "__main__":
    unittest.main()
