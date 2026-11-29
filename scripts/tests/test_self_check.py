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


class RequirementErrorTest(unittest.TestCase):
    def test_valid_document_passes(self) -> None:
        self.assertIsNone(self_check.requirement_error(REQUIREMENT))
        self.assertEqual(self_check.condition_numbers(REQUIREMENT), [1, 2, 3])

    def test_missing_section_fails(self) -> None:
        text = REQUIREMENT.replace("## 満たす条件", "## 条件")
        self.assertIn("節が無い", self_check.requirement_error(text))
        self.assertIsNone(self_check.condition_numbers(text))

    def test_two_sections_fail(self) -> None:
        text = REQUIREMENT + "\n## 満たす条件\n\n1. もう 1 つ。\n"
        self.assertIn("節が 2 つある", self_check.requirement_error(text))

    def test_no_numbered_condition_fails(self) -> None:
        text = "## 満たす条件\n\n- 番号の無い条件\n\n## 確かめ方\n"
        self.assertIn("番号付きの条件が無い", self_check.requirement_error(text))

    def test_gap_fails(self) -> None:
        text = REQUIREMENT.replace("3. (外した", "4. (外した")
        self.assertIn("[1, 2, 4]", self_check.requirement_error(text))

    def test_duplicate_fails(self) -> None:
        text = REQUIREMENT.replace("2. 2 つ目", "1. 2 つ目")
        self.assertIn("[1, 1, 3]", self_check.requirement_error(text))

    def test_not_starting_at_one_fails(self) -> None:
        text = "## 満たす条件\n\n2. 条件\n3. 条件\n"
        self.assertIn("[2, 3]", self_check.requirement_error(text))

    def test_numbers_in_code_block_are_not_counted(self) -> None:
        # code block の中の番号だけでは、条件があることにならない。
        text = "## 満たす条件\n\n```text\n1. 例\n```\n\n## 確かめ方\n"
        self.assertIn("番号付きの条件が無い", self_check.requirement_error(text))
        self.assertEqual(self_check.condition_numbers(text), [])

    def test_heading_in_code_block_is_not_counted(self) -> None:
        text = REQUIREMENT + "\n~~~markdown\n## 満たす条件\n\n1. 例\n~~~\n"
        self.assertIsNone(self_check.requirement_error(text))
        self.assertEqual(self_check.condition_numbers(text), [1, 2, 3])

    def test_heading_only_in_code_block_is_missing(self) -> None:
        text = "```\n## 満たす条件\n\n1. 例\n```\n"
        self.assertIn("節が無い", self_check.requirement_error(text))

    def test_code_block_inside_section_is_skipped(self) -> None:
        text = "## 満たす条件\n\n1. 条件\n\n```\n5. 例\n```\n\n2. 条件\n"
        self.assertIsNone(self_check.requirement_error(text))
        self.assertEqual(self_check.condition_numbers(text), [1, 2])

    def test_longer_fence_is_not_closed_by_shorter_one(self) -> None:
        # 4 文字の囲みは、中の 3 文字の行では閉じない。
        text = "## 満たす条件\n\n1. 条件\n\n````markdown\n```\n2. 例\n```\n````\n"
        self.assertEqual(self_check.condition_numbers(text), [1])
        self.assertIsNone(self_check.requirement_error(text))

    def test_fence_closes_with_longer_same_marker(self) -> None:
        text = "## 満たす条件\n\n```\n5. 例\n`````\n1. 条件\n"
        self.assertEqual(self_check.condition_numbers(text), [1])

    def test_fence_is_not_closed_by_other_marker(self) -> None:
        text = "## 満たす条件\n\n1. 条件\n~~~\n```\n2. 例\n~~~\n"
        self.assertEqual(self_check.condition_numbers(text), [1])

    def test_fence_is_not_closed_by_line_with_text(self) -> None:
        text = "## 満たす条件\n\n1. 条件\n```\n``` text\n2. 例\n```\n"
        self.assertEqual(self_check.condition_numbers(text), [1])

    def test_backtick_in_info_string_does_not_open_fence(self) -> None:
        # CommonMark では、info string に backtick がある行は囲みにならない。後ろの番号の欠けを見逃さない。
        text = "## 満たす条件\n\n1. 条件\n```foo`bar\n3. 条件\n"
        self.assertEqual(self_check.condition_numbers(text), [1, 3])
        self.assertIn("[1, 3]", self_check.requirement_error(text))

    def test_tilde_fence_may_have_backtick_in_info(self) -> None:
        text = "## 満たす条件\n\n1. 条件\n~~~foo`bar\n5. 例\n~~~\n"
        self.assertEqual(self_check.condition_numbers(text), [1])

    def test_html_comment_is_skipped(self) -> None:
        text = "## 満たす条件\n\n1. 条件\n<!--\n2. 隠れた行\n-->\n<!-- 3. 1 行の comment -->\n"
        self.assertEqual(self_check.condition_numbers(text), [1])
        self.assertIsNone(self_check.requirement_error(text))

    def test_comment_opened_mid_line_is_skipped(self) -> None:
        text = "## 満たす条件\n\n1. 条件 <!-- 注\n2. 隠れた行\n-->\n2. 条件\n"
        self.assertEqual(self_check.condition_numbers(text), [1, 2])
        self.assertIsNone(self_check.requirement_error(text))

    def test_heading_in_html_comment_is_not_counted(self) -> None:
        text = "<!--\n## 満たす条件\n-->\n\n## 満たす条件\n\n1. 条件\n"
        self.assertIsNone(self_check.requirement_error(text))

    def test_h1_ends_section(self) -> None:
        text = "## 満たす条件\n\n1. 条件\n\n# 別の文書\n\n5. 数えない\n"
        self.assertEqual(self_check.condition_numbers(text), [1])

    def test_full_width_number_fails(self) -> None:
        text = "## 満たす条件\n\n１. 条件\n"
        self.assertIn("番号の行の形が違う", self_check.requirement_error(text))
        self.assertEqual(self_check.condition_numbers(text), [])

    def test_number_without_space_fails(self) -> None:
        text = "## 満たす条件\n\n1. 条件\n2.条件\n"
        self.assertIn("番号の行の形が違う", self_check.requirement_error(text))

    def test_full_width_dot_fails(self) -> None:
        text = "## 満たす条件\n\n1．条件\n"
        self.assertIn("番号の行の形が違う", self_check.requirement_error(text))

    def test_two_digit_numbers_pass(self) -> None:
        text = "## 満たす条件\n\n" + "".join(f"{n}. 条件\n" for n in range(1, 12))
        self.assertIsNone(self_check.requirement_error(text))
        self.assertEqual(self_check.condition_numbers(text), list(range(1, 12)))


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
