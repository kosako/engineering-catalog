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


REQUIREMENT = """# x.sample

## 目的

見本。

## 満たす条件

1. 1 つ目の条件。
2. 2 つ目の条件で、
   続きの行がある。
3. (外した: v0.3.0) 3 つ目の条件。

## 確かめ方

| 条件 | 確かめ方 |
| --- | --- |
| 1 | 見る |

1. この節の番号は数えない。
"""


def _section(body: str) -> str:
    return "# x.sample\n\n## 満たす条件\n\n" + body + "\n## 確かめ方\n"


class RequirementErrorTest(unittest.TestCase):
    """守る性質: 返す番号は、画面に見える最上位の番号と同じ。そうと言い切れない書き方は止める。"""

    def assert_numbers(self, text: str, numbers: list[int]) -> None:
        self.assertIsNone(self_check.requirement_error(text), text)
        self.assertEqual(self_check.condition_numbers(text), numbers, text)

    def assert_stops(self, text: str, reason: str) -> None:
        error = self_check.requirement_error(text)
        self.assertIsNotNone(error, text)
        self.assertIn(reason, error, text)
        self.assertIsNone(self_check.condition_numbers(text), text)

    # 読める書き方
    def test_valid_document_passes(self) -> None:
        self.assert_numbers(REQUIREMENT, [1, 2, 3])

    def test_removed_condition_keeps_its_line(self) -> None:
        items, error = self_check.parse_conditions(REQUIREMENT)
        self.assertIsNone(error)
        self.assertEqual(items[2], (3, "(外した: v0.3.0) 3 つ目の条件。"))

    def test_paragraph_after_list_is_allowed(self) -> None:
        self.assert_numbers(_section("1. 条件\n2. 条件\n\n説明の段落。\n続きの文。\n"), [1, 2])

    def test_blank_line_between_items(self) -> None:
        self.assert_numbers(_section("1. 条件\n\n   続き\n\n2. 条件\n"), [1, 2])

    def test_two_digit_numbers_need_wider_indent(self) -> None:
        items = "".join(f"{n}. 条件\n" for n in range(1, 10)) + "10. 条件\n    続き\n"
        self.assert_numbers(_section(items), list(range(1, 11)))

    def test_any_heading_ends_section(self) -> None:
        self.assert_numbers("## 満たす条件\n\n1. 条件\n\n# 別\n\n5. 数えない\n", [1])

    # 節そのものの形
    def test_missing_section_stops(self) -> None:
        self.assert_stops(REQUIREMENT.replace("## 満たす条件", "## 条件"), "節が無い")

    def test_two_sections_stop_even_in_code_block(self) -> None:
        self.assert_stops(REQUIREMENT + "\n```\n## 満たす条件\n```\n", "節が 2 つある")

    def test_section_must_start_with_condition(self) -> None:
        self.assert_stops(_section("説明\n\n1. 条件\n"), "最初の行が、条件の行でない")

    def test_no_numbered_condition_stops(self) -> None:
        self.assert_stops(_section(""), "番号付きの条件が無い")

    # 番号の並び
    def test_gap_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n3. 条件\n"), "[1, 3]")

    def test_duplicate_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n1. 条件\n"), "[1, 1]")

    def test_not_starting_at_one_stops(self) -> None:
        self.assert_stops(_section("2. 条件\n3. 条件\n"), "[2, 3]")

    # 番号の行の書き方
    def test_full_width_number_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n２. 条件\n"), "番号の行の形が違う")

    def test_number_without_space_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n2.条件\n"), "番号の行の形が違う")

    def test_paren_delimiter_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n2) 条件\n"), "番号の行の形が違う")

    def test_shallow_indented_number_stops(self) -> None:
        # 1〜2 字の字下げの番号は、画面では最上位の条件に見える。
        self.assert_stops(_section("1. 条件\n 2. 条件\n"), "字下げした番号の行")

    def test_deep_indented_number_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n   2. 入れ子\n"), "字下げした番号の行")

    # 続きの行
    def test_shallow_continuation_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n  続き\n"), "続きの行の字下げが浅い")

    def test_shallow_continuation_for_two_digits_stops(self) -> None:
        items = "".join(f"{n}. 条件\n" for n in range(1, 11)) + "   続き\n"
        self.assert_stops(_section(items), "続きの行の字下げが浅い")

    def test_tab_indent_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\t続き\n"), "tab")

    def test_lazy_continuation_ends_list(self) -> None:
        # 字下げの無い続きの文の後ろの番号は、list の後ろの番号として止める。
        self.assert_stops(_section("1. 条件\n続きの文\n2. 条件\n"), "list の後ろに、番号の形の行")

    # code block と HTML (中を読まずに止める)
    def test_fence_at_line_start_then_number_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n```\n2. 例\n```\n"), "list の後ろに、番号の形の行")

    def test_shallow_fence_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n ```\n2. 例\n ```\n"), "続きの行の字下げが浅い")

    def test_backtick_info_fence_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n```foo`bar\n3. 条件\n"), "list の後ろに、番号の形の行")

    def test_html_comment_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n<!--\n2. 隠れた行\n-->\n"), "list の後ろに、番号の形の行")

    def test_details_block_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n<details>\n2. 例\n</details>\n"), "list の後ろに、番号の形の行")

    def test_inline_comment_marker_is_just_text(self) -> None:
        # 行の中の code の `<!--` は、ただの文字。後ろの番号の欠けを見逃さない。
        self.assert_stops(_section("1. `<!--` は文字列\n3. 条件\n"), "[1, 3]")

    def test_indented_number_after_list_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n説明\n\n   2. 字下げした番号\n"), "list の後ろに、番号の形の行")


class RunRequirementsTest(unittest.TestCase):
    def _run(self, files: dict[str, str]) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path, text in files.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text, encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = self_check.run_requirements(root, list(files))
        return code, output.getvalue()

    def test_clean_documents_pass(self) -> None:
        code, output = self._run(
            {
                "docs/requirements/x.sample.md": REQUIREMENT,
                "docs/requirements/README.md": "見出しの無い README",
                "docs/requirements/sub/y.md": "見ない (直下でない)",
                "docs/bundles/z.md": "見ない (要求でない)",
            }
        )
        self.assertEqual(code, 0, output)
        self.assertIn("要求の文書 1 件を見た。所見 0 件", output)

    def test_bad_document_fails_with_annotation(self) -> None:
        code, output = self._run(
            {
                "docs/requirements/a.md": REQUIREMENT,
                "docs/requirements/b.md": REQUIREMENT.replace("2. 2 つ目", "5. 2 つ目"),
            }
        )
        self.assertEqual(code, 1)
        self.assertIn("::error file=docs/requirements/b.md::", output)
        self.assertIn("要求の文書 2 件を見た。所見 1 件", output)

    def test_no_document_fails(self) -> None:
        code, output = self._run({"docs/requirements/README.md": "x"})
        self.assertEqual(code, 1)
        self.assertIn("検査する要求の文書が無い", output)

    def test_repository_documents_pass(self) -> None:
        # この repo の今の要求の文書が、決まりに合っていることも見る。
        root = Path(__file__).resolve().parents[2]
        paths = [str(p.relative_to(root)) for p in (root / "docs/requirements").glob("*.md")]
        with contextlib.redirect_stdout(io.StringIO()) as output:
            code = self_check.run_requirements(root, paths)
        self.assertEqual(code, 0, output.getvalue())
        self.assertGreaterEqual(len(paths), 2)


class MainTest(unittest.TestCase):
    def test_rejects_arguments(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self_check.main(["x"]), 2)

    def test_git_failure_exits_2(self) -> None:
        with mock.patch.object(self_check, "tracked_files", return_value=None):
            self.assertEqual(self_check.main([]), 2)

    def test_fails_when_only_requirements_fail(self) -> None:
        with (
            mock.patch.object(self_check, "tracked_files", return_value=[]),
            mock.patch.object(self_check, "run", return_value=0),
            mock.patch.object(self_check, "run_requirements", return_value=1),
        ):
            self.assertEqual(self_check.main([]), 1)

    def test_passes_when_both_pass(self) -> None:
        with (
            mock.patch.object(self_check, "tracked_files", return_value=[]),
            mock.patch.object(self_check, "run", return_value=0),
            mock.patch.object(self_check, "run_requirements", return_value=0),
        ):
            self.assertEqual(self_check.main([]), 0)


if __name__ == "__main__":
    unittest.main()
