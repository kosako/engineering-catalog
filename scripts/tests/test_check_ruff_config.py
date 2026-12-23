"""actions/python-uv-ci/check_ruff_config.py の test。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "actions/python-uv-ci"))

import check_ruff_config  # noqa: E402

GOOD = '[tool.ruff]\nextend = "ruff-base.toml"\n'


class CheckRuffConfigTest(unittest.TestCase):
    def files_with_errors(self, files: dict[str, str]) -> list[str]:
        with tempfile.TemporaryDirectory() as directory:
            for name, text in files.items():
                (Path(directory) / name).write_text(text, encoding="utf-8")
            return [name for name, _ in check_ruff_config.check(Path(directory))]

    def test_reads_the_shared_rules(self) -> None:
        for text in (GOOD, GOOD.replace("ruff-base", "./ruff-base")):
            with self.subTest(text=text):
                self.assertEqual(self.files_with_errors({"pyproject.toml": text}), [])

    def test_does_not_read_the_shared_rules(self) -> None:
        for text in (
            "",
            "[tool]\nruff = 1\n",
            "[tool.ruff]\nline-length = 100\n",
            '[tool.ruff]\nextend = "other.toml"\n',
            "[tool.ruff]\nextend = 1\n",
            "broken",
        ):
            with self.subTest(text=text):
                self.assertEqual(
                    self.files_with_errors({"pyproject.toml": text}), ["pyproject.toml"]
                )

    def test_missing_pyproject(self) -> None:
        self.assertEqual(self.files_with_errors({}), ["pyproject.toml"])

    def test_shadowing_file(self) -> None:
        for name in ("ruff.toml", ".ruff.toml"):
            with self.subTest(name=name):
                self.assertEqual(self.files_with_errors({"pyproject.toml": GOOD, name: ""}), [name])


if __name__ == "__main__":
    unittest.main()
