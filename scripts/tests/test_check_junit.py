"""actions/check_junit.py の test。

見本の XML は道具の実物の出力。hostname と、machine に固有の path だけを書き換えてある。
"""

from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/junit"


def run(path: Path) -> tuple[int, str]:
    command = [sys.executable, "-I", "-B", str(ROOT / "actions/check_junit.py"), str(path)]
    done = subprocess.run(command, capture_output=True, text=True)
    return done.returncode, done.stdout


class CheckJunitTest(unittest.TestCase):
    def run_text(self, text: str) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "junit.xml"
            path.write_text(text, encoding="utf-8")
            return run(path)

    def test_some_tests_ran(self) -> None:
        # 落ちた test を含む。成否は test の道具が知らせるので、ここでは見ない。
        for name in ("pytest.xml", "node-test.xml", "vitest.xml"):
            with self.subTest(name=name):
                self.assertEqual(run(FIXTURES / name), (0, ""))

    def test_all_skipped(self) -> None:
        code, out = run(FIXTURES / "all-skipped.xml")
        self.assertEqual(code, 1)
        self.assertIn("2 件が全部 skip", out)

    def test_no_tests(self) -> None:
        # 件数の属性は使わない。属性が 1 件と書いていても、要素が無ければ落とす。
        code, out = self.run_text('<testsuites><testsuite tests="1"/></testsuites>')
        self.assertEqual(code, 1)
        self.assertIn("0 件", out)

    def test_node_test_file_without_tests(self) -> None:
        code, out = run(FIXTURES / "node-test-empty-file.xml")
        self.assertEqual(code, 1)
        self.assertIn("0 件", out)

    def test_node_test_empty_describe(self) -> None:
        code, out = run(FIXTURES / "node-test-empty-describe.xml")
        self.assertEqual(code, 1)
        self.assertIn("0 件", out)

    def test_pytest_that_only_plans(self) -> None:
        code, out = run(FIXTURES / "pytest-setup-only.xml")
        self.assertEqual(code, 1)
        self.assertIn("0 件", out)

    def test_pytest_doctest_file(self) -> None:
        # doctest は、file の名前を test の名前にする。node:test の file の行とは分ける。
        self.assertEqual(run(FIXTURES / "pytest-doctest.xml"), (0, ""))

    def test_unreadable(self) -> None:
        unknown, multibyte = (f'<?xml version="1.0" encoding="{e}"?><a/>' for e in ("foo", "cp932"))
        for code, out in (
            run(FIXTURES / "none.xml"),
            *map(self.run_text, ("", unknown, multibyte)),
        ):
            self.assertEqual(code, 1)
            self.assertIn("::error::test の結果を読めない", out)

    def test_file_as_testcase_is_not_a_test(self) -> None:
        for name in ("/repo/test/a.test.js", "test/a.test.js", "a.test.js"):
            with self.subTest(name=name):
                case = f'<testcase name="{name}" classname="test" file="/repo/test/a.test.js"/>'
                self.assertEqual(self.run_text(f"<testsuites>{case}</testsuites>")[0], 1)

    def test_name_that_only_ends_like_the_file(self) -> None:
        case = '<testcase name="s" classname="test" file="/repo/test/a.test.js"/>'
        self.assertEqual(self.run_text(f"<testsuites>{case}</testsuites>")[0], 0)


if __name__ == "__main__":
    unittest.main()
