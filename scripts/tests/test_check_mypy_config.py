"""actions/python-uv-ci/check_mypy_config.py の test。"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "actions/python-uv-ci"))

import check_mypy_config  # noqa: E402

LOCK = 'version = 1\n\n[[package]]\nname = "mypy"\nversion = "2.4.1"\n'
LOCK_WITHOUT_MYPY = 'version = 1\n\n[[package]]\nname = "mypy-extensions"\nversion = "1.1.0"\n'
GOOD = '[tool.mypy]\nfiles = ["src/example"]\ndisallow_untyped_defs = true\n'


class CheckTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def place(self, pyproject: str = GOOD, lock: str = LOCK) -> None:
        (self.root / "pyproject.toml").write_text(pyproject, encoding="utf-8")
        (self.root / "uv.lock").write_text(lock, encoding="utf-8")

    def assert_passes(self, pyproject: str) -> None:
        self.place(pyproject)
        self.assertEqual(check_mypy_config.check(self.root), [], pyproject)

    def assert_one_error(self, part: str, name: str = "pyproject.toml") -> None:
        errors = check_mypy_config.check(self.root)
        self.assertEqual([e[0] for e in errors], [name], errors)
        self.assertIn(part, errors[0][1])

    def test_good_settings_pass(self) -> None:
        self.assert_passes(GOOD)

    def test_strict_counts_as_disallow_untyped_defs(self) -> None:
        self.assert_passes('[tool.mypy]\nfiles = ["src/example"]\nstrict = true\n')

    def test_other_ways_to_write_good_settings_pass(self) -> None:
        # mypy が同じ意味に読む書き方を、誤って止めない。
        for text in (
            'files = "src/example, src/other"\ndisallow_untyped_defs = "True"\n',
            'files = ["src/example"]\nallow_untyped_defs = false\n',
            'files = ["src/example"]\nallow_untyped_defs = true\ndisallow_untyped_defs = true\n',  # 後の行が勝つ
            'files = ["src/example"]\ndisallow_untyped_defs = "unknown"\nstrict = true\n',  # 読めない値は無視される
        ):
            with self.subTest(text=text):
                self.assert_passes("[tool.mypy]\n" + text)

    def test_reenabled_codes_pass(self) -> None:
        # 有効と無効の両方に書くと、有効が勝つ。まとめる名前を無効にしても、個別に有効にした誤りは出る。
        for text in (
            'disable_error_code = ["no-untyped-def"]\nenable_error_code = ["no-untyped-def"]\n',
            'disable_error_code = ["import"]\nenable_error_code = ["import-untyped", "import-not-found"]\n',
            'disable_error_code = ["no-untyped-def", 1]\n',  # 文字列でない項目が混じった一覧は、丸ごと無視される
        ):
            with self.subTest(text=text):
                self.assert_passes(GOOD + text)

    def test_overrides_are_not_checked(self) -> None:
        # library ごとの外し方は、要求の条件 5 が決める。この確認では見ない。
        self.assert_passes(
            GOOD
            + '\n[[tool.mypy.overrides]]\nmodule = ["example_lib", "example_lib.*"]\nignore_missing_imports = true\n'
        )

    def test_other_disabled_codes_pass(self) -> None:
        self.assert_passes(GOOD + 'disable_error_code = ["annotation-unchecked"]\n')

    def test_shadowing_files_are_rejected(self) -> None:
        # 中身が空でも、mypy は pyproject.toml の設定を読まなくなる。
        for name in ("mypy.ini", ".mypy.ini"):
            with self.subTest(name=name):
                self.place()
                (self.root / name).write_text("", encoding="utf-8")
                self.assert_one_error("pyproject.toml の設定を読まない", name)
                (self.root / name).unlink()

    def test_missing_mypy_in_lock(self) -> None:
        self.place(lock=LOCK_WITHOUT_MYPY)
        self.assert_one_error("mypy が uv.lock に無い")

    def test_missing_section(self) -> None:
        for text in ('[project]\nname = "x"\n', "[tool.ruff]\n", "[tool]\nmypy = 1\n"):
            with self.subTest(text=text):
                self.place(text)
                self.assert_one_error("[tool.mypy] の節が無い")

    def test_missing_files(self) -> None:
        for line in (
            "",
            "files = []\n",
            'files = ""\n',
            'files = "  "\n',
            'files = [" "]\n',
            "files = true\n",
            'files = ["a.py", true]\n',
        ):
            with self.subTest(line=line):
                self.place(f"[tool.mypy]\n{line}disallow_untyped_defs = true\n")
                self.assert_one_error("files が無い")

    def test_untyped_defs_allowed(self) -> None:
        for line in (
            "",
            "disallow_untyped_defs = false\n",
            "strict = true\ndisallow_untyped_defs = false\n",  # 個別に書いた値が strict に勝つ
            "dissallow_untyped_defs = true\n",  # 綴りの誤り
            "strict = true\nallow_untyped_defs = true\n",  # 逆の名前で書いた値も strict に勝つ
            "disallow_untyped_defs = true\nallow_untyped_defs = true\n",  # 後の行が勝つ
            "disallow_untyped_defs = true\nno_disallow_untyped_defs = true\n",
        ):
            with self.subTest(line=line):
                self.place(f'[tool.mypy]\nfiles = ["src/example"]\n{line}')
                self.assert_one_error("disallow_untyped_defs が true でない")

    def test_missing_library_types_hidden_globally(self) -> None:
        for line in (
            "ignore_missing_imports = true\n",
            'ignore_missing_imports = "yes"\n',
            "no_ignore_missing_imports = false\n",
            "follow_untyped_imports = true\n",
            'disable_error_code = ["import"]\nenable_error_code = ["import-not-found"]\n',
            'disable_error_code = ["import-untyped"]\n',
            'disable_error_code = ["import-not-found"]\n',
            'disable_error_code = "misc, import"\n',
        ):
            with self.subTest(line=line):
                self.place(GOOD + line)
                self.assert_one_error("library の誤りを全体で消す設定")

    def test_untyped_def_code_disabled_globally(self) -> None:
        for text in (
            'disable_error_code = ["no-untyped-def"]\n',
            # 文字列でない項目が混じった一覧は、mypy が丸ごと無視する。有効に戻したことにはならない。
            'disable_error_code = ["no-untyped-def"]\nenable_error_code = ["no-untyped-def", true]\n',
        ):
            with self.subTest(text=text):
                self.place(GOOD + text)
                self.assert_one_error("no-untyped-def")

    def test_ignore_errors_globally(self) -> None:
        for line in ("ignore_errors = true\n", "no_ignore_errors = false\n"):
            with self.subTest(line=line):
                self.place(GOOD + line)
                self.assert_one_error("誤りを全部消す設定")

    def test_several_errors_are_all_reported(self) -> None:
        self.place('[project]\nname = "x"\n', LOCK_WITHOUT_MYPY)
        self.assertEqual(len(check_mypy_config.check(self.root)), 2)

    def test_unreadable_files(self) -> None:
        self.place("[tool.mypy\n")
        self.assert_one_error("pyproject.toml を読めない")
        self.place()
        (self.root / "uv.lock").unlink()
        self.assert_one_error("uv.lock を読めない", "uv.lock")


class MainTest(unittest.TestCase):
    def run_main(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_mypy_config.main(list(argv))
        return code, out.getvalue()

    def test_errors_name_the_file_and_the_guide(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
            (root / "uv.lock").write_text(LOCK, encoding="utf-8")
            code, out = self.run_main(directory)
            self.assertEqual(code, 1)
            self.assertIn(
                "::error file=pyproject.toml::型の検査の設定: [tool.mypy] の節が無い", out
            )
            self.assertIn("docs/bundles/python-uv.md", out)
            (root / "pyproject.toml").write_text(GOOD, encoding="utf-8")
            code, out = self.run_main(directory)
            self.assertEqual(code, 0)
            self.assertNotIn("::error", out)

    def test_usage(self) -> None:
        self.assertEqual(self.run_main("a", "b")[0], 2)

    def test_the_guide_names_real_headings(self) -> None:
        # 誤りの文が案内する節が、組み合わせの文書にあるかを見る (見出しを変えたら、ここで止まる)。
        document = Path(__file__).resolve().parents[2] / check_mypy_config.DOCUMENT
        headings = {
            line.lstrip("#").strip()
            for line in document.read_text(encoding="utf-8").splitlines()
            if line.startswith("#")
        }
        for title in ("型の検査を始める", "検査を見送る"):
            self.assertIn(f"「{title}」", check_mypy_config.guide(""))
            self.assertIn(title, headings)

    def test_the_guide_points_to_the_version_in_use(self) -> None:
        sha = "0123456789abcdef0123456789abcdef01234567"
        for ref, version in (
            (sha, sha),
            ("v0.4.1", "v0.4.1"),
            ("_fix/1-name", "_fix/1-name"),
            ("", "main"),  # 手元の path で呼ぶと、版が無い
            ("${{ github.action_ref }}", "main"),
            ("v0.4.1\n::error::x", "main"),
            ("v0.4.1\n", "main"),
            ("v0.4.1+build.2", "main"),
        ):
            with self.subTest(ref=ref):
                url = f"https://github.com/kosako/engineering-catalog/blob/{version}/{check_mypy_config.DOCUMENT}"
                self.assertTrue(check_mypy_config.guide(ref).endswith(f": {url}"))


if __name__ == "__main__":
    unittest.main()
