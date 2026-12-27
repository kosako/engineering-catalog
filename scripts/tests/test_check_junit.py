"""actions/check_junit.py の test。

見本の XML は道具の実物の出力。hostname と、machine に固有の path だけを書き換えてある。
"""

from __future__ import annotations

import subprocess
import tempfile
import unittest
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests/fixtures/junit"


@cache
def oldest_python() -> str:
    """script の説明に書いた、下限の版の Python の場所。無ければ uv が入れる。

    部品は script を runner の python3 で動かすので、この repo の Python で通っても、product で動くとは限らない。
    """
    ask = ["python", "-c", "import sys; print(sys.executable)"]
    command = ["uv", "run", "--no-project", "--python", "3.9", "--", *ask]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def run(path: Path) -> tuple[int, str]:
    command = [oldest_python(), "-I", "-B", str(ROOT / "actions/check_junit.py"), str(path)]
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
            "node-test-parent-ran-children-skipped.xml",
            "node-test-nested.xml",  # 入れ子の describe と、test の無い file
            "node-test-plain-file.xml",  # assert だけの file。test の無い file も同じ形になる
            "vitest.xml",
        ):
            with self.subTest(name=name):
                self.assertEqual(run(FIXTURES / name), (0, ""))

    def test_nothing_ran(self) -> None:
        for name, cases, skipped in (
            ("all-skipped.xml", 2, 2),
            ("pytest-setup-only.xml", 1, 0),
            ("pytest-setup-only-with-skip.xml", 2, 1),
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


if __name__ == "__main__":
    unittest.main()
