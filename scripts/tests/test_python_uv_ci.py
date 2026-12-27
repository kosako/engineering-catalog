"""部品 python-uv-ci を見本に当て、わざと壊した見本が、決めた step で止まることを見る。"""

from __future__ import annotations

import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import yaml
from component import ACTION_REF, ROOT, WORKERS, render, run_component

ACTION = ROOT / "actions/python-uv-ci"

UNTYPED = '"""見本。"""\n\n\ndef add(a, b):\n    """型なし。"""\n    return a + b\n'
SKIPPED = "import pytest\n\n\n@pytest.mark.skip\ndef test_skipped() -> None: ...\n"
MISFORMATTED = {"extra.py": "VALUE = 'a'\n"}


def line_of(width: int) -> dict[str, str]:
    """共通の規則だけが決める、1 行の幅の上限を見る file。"""
    return {"extra.py": 'VALUE = "' + "a" * (width - 10) + '"\n'}


class ComponentTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.rendered = Path(directory.name) / "product"
        render("python-uv", self.rendered)

    def run_with(self, files: dict[str, str], given: dict[str, str]) -> tuple[str | None, str]:
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            shutil.copytree(self.rendered, project, dirs_exist_ok=True)
            shutil.copytree(
                ROOT / "tests/fixtures/python-uv",
                project,
                dirs_exist_ok=True,
                ignore=shutil.ignore_patterns(".venv"),
            )
            for name, text in files.items():
                (project / name).write_text(text, encoding="utf-8")
            return run_component(ACTION, project, given)

    def test_where_it_stops(self) -> None:
        pyproject = (ROOT / "tests/fixtures/python-uv/pyproject.toml").read_text(encoding="utf-8")
        no_extend = {"pyproject.toml": pyproject.replace('extend = "ruff-base.toml"\n', "")}
        no_mypy = {"pyproject.toml": pyproject.replace("[tool.mypy]", "[tool.other]")}
        collect_only, setup_only, setup_plan = (
            {"pyproject.toml": pyproject.replace("testpaths", f'addopts = "{option}"\ntestpaths')}
            for option in ("--co", "--setup-only", "--setup-plan")
        )
        stale_lock = {"pyproject.toml": pyproject.replace("pytest>=9", "pytest>=9.0.1")}
        cases: list[tuple[str | None, dict[str, str], dict[str, str]]] = [
            (None, line_of(100), {}),
            ("Check inputs", {}, {"format-check": "yes"}),
            ("Check inputs", {}, {"type-check": "yes"}),
            ("Check inputs", {}, {"pytest-args": "-q\ntests"}),
            ("Install dependencies", stale_lock, {}),
            ("Check ruff settings", no_extend, {}),
            ("Ruff check", {"extra.py": "import os\n"}, {}),
            ("Ruff check", line_of(101), {}),
            ("Ruff format check", MISFORMATTED, {}),
            ("Check mypy settings", no_mypy, {}),
            ("Mypy", {"sample.py": UNTYPED}, {}),
            ("Pytest", {"tests/test_sample.py": ""}, {}),
            ("Check that tests ran", {"tests/test_sample.py": SKIPPED}, {}),
            ("Check that tests ran", collect_only, {}),
            ("Check that tests ran", setup_only, {}),
            ("Check that tests ran", setup_plan, {}),
            ("Check that tests ran", setup_only | {"tests/test_skipped.py": SKIPPED}, {}),
            ("Check that tests ran", {}, {"pytest-args": "--version"}),
            # 1 つを見送っても、ほかの検査は止まらない。
            ("Mypy", {"sample.py": UNTYPED}, {"format-check": "false"}),
            ("Ruff format check", MISFORMATTED, {"type-check": "false"}),
            (None, {"sample.py": UNTYPED} | no_mypy, {"type-check": "false"}),
            (None, MISFORMATTED | no_mypy, {"format-check": "false", "type-check": "false"}),
        ]
        with ThreadPoolExecutor(WORKERS) as pool:
            results = pool.map(lambda case: self.run_with(case[1], case[2]), cases)
            for (step, files, given), (stopped, output) in zip(cases, results, strict=True):
                with self.subTest(step=step, files=sorted(files), given=given):
                    self.assertEqual(stopped, step, output)
                    if step == "Mypy":
                        self.assertIn("[no-untyped-def]", output)
                    if step == "Check mypy settings":  # 案内は、部品を呼んだ版の文書を指す
                        self.assertIn(f"/blob/{ACTION_REF}/docs/bundles/python-uv.md", output)

    def test_expressions_stay_out_of_the_scripts(self) -> None:
        action = yaml.safe_load((ACTION / "action.yml").read_text(encoding="utf-8"))
        for step in action["runs"]["steps"]:
            self.assertNotIn("${{", step.get("run", ""))


if __name__ == "__main__":
    unittest.main()
