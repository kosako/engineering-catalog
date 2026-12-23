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
        for name in (
            "pytest.xml",
            "pytest-doctest.xml",  # doctest は、file の名前を test の名前にする
            "node-test.xml",
            "node-test-diagnostic.xml",  # test が "pass 0" という comment を出す
            "node-test-skip-named-like-file.xml",
            "node-test-describe-named-like-file.xml",
            "node-test-in-describe-named-like-file.xml",
            "node-test-parent-ran-children-skipped.xml",
            "node-test-nested.xml",  # 入れ子の describe と、test の無い file
            "vitest.xml",
        ):
            with self.subTest(name=name):
                self.assertEqual(run(FIXTURES / name), (0, ""))

    def test_nothing_ran(self) -> None:
        for name, cases, skipped in (
            ("all-skipped.xml", 2, 2),
            ("pytest-setup-only.xml", 1, 0),
            ("pytest-setup-only-with-skip.xml", 2, 1),
            ("node-test-empty-file.xml", 1, 0),
            ("node-test-empty-describe.xml", 1, 0),
            ("node-test-empty-describe-with-skip.xml", 2, 1),
            ("node-test-describe-children-skipped.xml", 1, 1),
        ):
            with self.subTest(name=name):
                code, out = run(FIXTURES / name)
                self.assertEqual(code, 1)
                self.assertIn(f"testcase は {cases} 件、そのうち skip は {skipped} 件", out)

    def test_counts_without_testcases(self) -> None:
        # 件数だけでは、走ったことにしない。
        for counts in ('<testsuite tests="1" skipped="0"/>', "<!-- pass 1 --><!-- fail 0 -->"):
            with self.subTest(counts=counts):
                self.assertEqual(self.run_text(f"<testsuites>{counts}</testsuites>")[0], 1)

    def test_testcases_without_counts(self) -> None:
        # 件数を書かない道具では、testcase だけで数える。
        self.assertEqual(self.run_text("<testsuite><testcase/></testsuite>"), (0, ""))
        skipped = "<testsuite><testcase><skipped/></testcase></testsuite>"
        self.assertEqual(self.run_text(skipped)[0], 1)

    def test_unreadable(self) -> None:
        unknown, multibyte = (f'<?xml version="1.0" encoding="{e}"?><a/>' for e in ("foo", "cp932"))
        for code, out in (
            run(FIXTURES / "none.xml"),
            *map(self.run_text, ("", unknown, multibyte)),
        ):
            self.assertEqual(code, 1)
            self.assertIn("::error::test の結果を読めない", out)

    def test_node_test_file_names(self) -> None:
        # test の無い file の名前は、起動の仕方で変わる。最後の 1 つは、末尾が似ているだけの test。
        counts = "<!-- pass 1 --><!-- fail 0 -->"
        for name, code in (
            ("/repo/test/a.test.js", 1),
            ("test/a.test.js", 1),
            ("a.test.js", 1),
            ("s", 0),
        ):
            with self.subTest(name=name):
                case = f'<testcase name="{name}" classname="test" file="/repo/test/a.test.js"/>'
                self.assertEqual(self.run_text(f"<testsuites>{case}{counts}</testsuites>")[0], code)


if __name__ == "__main__":
    unittest.main()
