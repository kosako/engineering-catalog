"""scripts/check_requirements.py の test。markdown-it-py が要る。

uv run --no-project --with markdown-it-py==4.2.0 -- python -I -B -m unittest discover -s scripts/tests -v

守る性質: 節の構文木には決めた種類の token だけがあり、番号付きの list は深さを問わず 1 つだけで、返す番号はその list の
項目の番号。test は、書き方ごとに「返す番号」か「止まる」を書く。
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import check_requirements  # noqa: E402

REQUIREMENT = """# x.sample

## 目的

見本。

## 満たす条件

1. 1 つ目の条件。
2. 2 つ目の条件で、
   続きの行がある。
3. (外した: v0.3.0) 3 つ目の条件。

説明の段落。

## 確かめ方

| 条件 | 確かめ方 |
| --- | --- |
| 1 | 見る |

1. この節の番号は数えない。
"""


def _section(body: str) -> str:
    return "# x.sample\n\n## 満たす条件\n\n" + body + "\n## 確かめ方\n"


class ParseConditionsTest(unittest.TestCase):
    def assert_numbers(self, text: str, numbers: list[int]) -> None:
        self.assertIsNone(check_requirements.requirement_error(text), text)
        self.assertEqual(check_requirements.condition_numbers(text), numbers, text)

    def assert_stops(self, text: str, reason: str) -> None:
        error = check_requirements.requirement_error(text)
        self.assertIsNotNone(error, text)
        self.assertIn(reason, error, text)
        self.assertIsNone(check_requirements.condition_numbers(text), text)

    # 読める書き方 (返す番号 = 画面に見える番号)
    def test_valid_document(self) -> None:
        self.assert_numbers(REQUIREMENT, [1, 2, 3])

    def test_item_text_keeps_removed_marker(self) -> None:
        items, error = check_requirements.parse_conditions(REQUIREMENT)
        self.assertIsNone(error)
        self.assertEqual(items, [(1, "1 つ目の条件。"), (2, "2 つ目の条件で、"), (3, "(外した: v0.3.0) 3 つ目の条件。")])

    def test_loose_list_with_blank_lines(self) -> None:
        self.assert_numbers(_section("1. 条件\n\n   続き\n\n2. 条件\n"), [1, 2])

    def test_two_digit_numbers(self) -> None:
        self.assert_numbers(_section("".join(f"{n}. 条件\n" for n in range(1, 12))), list(range(1, 12)))

    def test_lazy_continuation_stays_in_item(self) -> None:
        # 字下げの無い続きの文は、画面でも 1 つ目の項目の続きになる。
        self.assert_numbers(_section("1. 条件\n続きの文\n2. 条件\n"), [1, 2])

    def test_shallow_indented_item_is_still_an_item(self) -> None:
        # 1 字だけ字下げした番号も、画面では同じ list の 2 つ目の項目に見える。
        self.assert_numbers(_section("1. 条件\n 2. 条件\n"), [1, 2])

    def test_inline_code_at_line_start_is_allowed(self) -> None:
        self.assert_numbers(_section("1. 条件\n\n`2. code` は例。\n"), [1])

    # 節に置けない書き方 (token の種類で止める)
    def test_code_block_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n```\n2. 例\n```\n"), "置けない書き方がある: fence")

    def test_indented_code_block_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n説明\n\n    2. 例\n"), "置けない書き方がある: code_block")

    def test_html_comment_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n<!--\n2. 隠れた行\n-->\n"), "置けない書き方がある: html_block")

    def test_details_block_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n<details>\n2. 例\n</details>\n"), "置けない書き方がある: html_block")

    def test_html_ordered_list_block_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n<ol><li>別の条件</li></ol>\n"), "置けない書き方がある: html_block")

    def test_html_ordered_list_inline_stops(self) -> None:
        self.assert_stops(_section("1. 条件 <ol><li>別の条件</li></ol>\n"), "置けない書き方がある: html_inline")

    def test_nested_ordered_list_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n   1. 入れ子\n"), "置けない書き方がある: ordered_list_open")

    def test_ordered_list_in_blockquote_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n> 1. 引用の中の番号\n"), "置けない書き方がある: blockquote_open")

    def test_bullet_list_after_conditions_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n- 補足\n"), "置けない書き方がある: bullet_list_open")

    def test_sub_heading_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n### 小見出し\n"), "置けない書き方がある: heading_open")

    def test_image_stops(self) -> None:
        self.assert_stops(_section("1. 条件 ![図](x.png)\n"), "置けない書き方がある: image")

    def test_empty_item_stops(self) -> None:
        self.assert_stops(_section("1.\n\n説明の段落\n"), "文が無い")

    def test_item_with_only_blank_code_stops(self) -> None:
        # 画面では空白だけの code の項目になる。区切りの backtick は文に数えない。
        self.assert_stops(_section("1. ` `\n"), "文が無い")

    def test_item_with_only_invisible_characters_stops(self) -> None:
        # 文字参照の U+200B (幅の無い空白) や、改行しない空白だけでは、画面に文が出ない。
        for body in (
            "1. &#8203;\n",
            "1. \u200b\n",
            "1. &nbsp;\n",
            "1. `\u200b`\n",
            "1. \u0301\n",
            "1. \u3164\n",  # HANGUL FILLER (Unicode では文字に分類される)
            "1. \u2800\n",  # BRAILLE PATTERN BLANK (Unicode では記号に分類される)
            "1. 、。\n",
            "1. \u3099\n",  # 濁点の結合の印
            "1. \u30fb\n",  # 中黒 (句読点)
            "1. \uff9e\n",  # 半角の濁点
            "1. ー\n",  # 長音の印だけ
        ):
            with self.subTest(body=body):
                self.assert_stops(_section(body), "文が無い")

    def test_item_with_ascii_or_full_width_text_is_allowed(self) -> None:
        for body in ("1. CI\n", "1. ＣＩ\n", "1. ３\n", "1. ｶﾀｶﾅ\n", "1. 条件\n", "1. 𠮷\n", "1. あ\n"):
            with self.subTest(body=body):
                self.assert_numbers(_section(body), [1])

    def test_item_with_code_only_is_allowed(self) -> None:
        self.assert_numbers(_section("1. `format-check`\n"), [1])

    def test_heading_only_in_code_block_is_not_a_section(self) -> None:
        text = REQUIREMENT + "\n```\n## 満たす条件\n\n1. 例\n```\n"
        self.assert_numbers(text, [1, 2, 3])

    def test_heading_in_code_block_does_not_end_section(self) -> None:
        # code block の中の `# x` は見出しではない。節は続き、code block は置けない書き方として止める。
        self.assert_stops(_section("1. 条件\n\n```\n# x\n```\n\n2. 条件\n"), "置けない書き方がある: fence")

    def test_any_real_heading_ends_section(self) -> None:
        self.assert_numbers("## 満たす条件\n\n1. 条件\n\n# 別\n\n5. 数えない\n", [1])

    def test_setext_heading_is_a_section(self) -> None:
        self.assert_numbers("満たす条件\n---\n\n1. 条件\n", [1])

    # 節そのものの形
    def test_missing_section_stops(self) -> None:
        self.assert_stops(REQUIREMENT.replace("## 満たす条件", "## 条件"), "節が無い")

    def test_heading_only_in_html_comment_stops(self) -> None:
        self.assert_stops("<!--\n## 満たす条件\n\n1. 例\n-->\n", "節が無い")

    def test_two_sections_stop(self) -> None:
        self.assert_stops(REQUIREMENT + "\n## 満たす条件\n\n1. もう 1 つ\n", "節が 2 つある")

    def test_section_must_start_with_list(self) -> None:
        self.assert_stops(_section("説明\n\n1. 条件\n"), "すぐ後ろが、番号付きの list でない")

    def test_empty_section_stops(self) -> None:
        self.assert_stops(_section(""), "すぐ後ろが、番号付きの list でない")

    def test_bullet_list_is_not_conditions(self) -> None:
        self.assert_stops(_section("- 条件\n"), "すぐ後ろが、番号付きの list でない")

    # 番号の並びと形
    def test_gap_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n3. 条件\n"), "[1, 3]")

    def test_duplicate_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n1. 条件\n"), "[1, 1]")

    def test_not_starting_at_one_stops(self) -> None:
        self.assert_stops(_section("2. 条件\n3. 条件\n"), "[2, 3]")

    def test_leading_zero_stops(self) -> None:
        self.assert_stops(_section("000000001. 条件\n"), "頭に 0 を付けない")

    def test_ten_digits_is_not_a_list(self) -> None:
        self.assert_stops(_section("0000000001. 条件\n"), "すぐ後ろが、番号付きの list でない")

    def test_paren_delimiter_stops(self) -> None:
        self.assert_stops(_section("1) 条件\n2) 条件\n"), "番号の後ろが点でない")

    def test_inline_comment_marker_is_just_text(self) -> None:
        self.assert_stops(_section("1. `<!--` は文字列\n3. 条件\n"), "[1, 3]")

    def test_backtick_info_fence_is_just_text(self) -> None:
        # info string に backtick がある行は囲みにならないので、後ろの 3 は同じ list の項目になる。
        self.assert_stops(_section("1. 条件\n```foo`bar\n3. 条件\n"), "[1, 3]")

    def test_second_list_after_paragraph_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n説明\n\n2. 条件\n"), "番号付きの list が 2 つある")

    def test_indented_second_list_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n説明\n\n   2. 字下げした番号\n"), "番号付きの list が 2 つある")

    # 項目になっていない番号の形の行 (書き間違い)
    def test_full_width_number_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n２. 条件\n"), "項目になっていない、番号の形の文")

    def test_number_without_space_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n2.条件\n"), "項目になっていない、番号の形の文")

    def test_paren_number_after_dot_item_stops(self) -> None:
        # 区切りの記号が違うと、画面でも別の list になる。
        self.assert_stops(_section("1. 条件\n2) 条件\n"), "番号付きの list が 2 つある")

    def test_number_like_paragraph_after_list_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n２. 全角の番号の段落\n"), "項目になっていない、番号の形の文")

    def test_escaped_number_paragraph_stops(self) -> None:
        # 画面には `2. 別の条件` と出る (escape は decode して見る)。
        self.assert_stops(_section("1. 条件\n\n2\\. 別の条件\n"), "項目になっていない、番号の形の文")

    def test_entity_number_paragraph_stops(self) -> None:
        self.assert_stops(_section("1. 条件\n\n2&#46; 別の条件\n"), "項目になっていない、番号の形の文")


class RunTest(unittest.TestCase):
    def _run(self, files: dict[str, str]) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path, text in files.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text, encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = check_requirements.run(root, list(files))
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
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = check_requirements.run(root, paths)
        self.assertEqual(code, 0, output.getvalue())
        self.assertNotIn("要求の文書 0 件", output.getvalue())


class MainTest(unittest.TestCase):
    def test_rejects_arguments(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(check_requirements.main(["x"]), 2)

    def test_git_failure_exits_2(self) -> None:
        with mock.patch.object(check_requirements, "tracked_files", return_value=None):
            self.assertEqual(check_requirements.main([]), 2)


if __name__ == "__main__":
    unittest.main()
