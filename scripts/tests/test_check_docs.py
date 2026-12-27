"""scripts/check_docs.py の test。

GOOD は、検査が全部通る小さい repo。検査ごとに 1 か所だけを変え、狙った所見だけが出ることを見る。
"""

from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import check_docs  # noqa: E402

GUIDE = "docs/guidelines/design.boundaries.md"
REQUIREMENT = "docs/requirements/quality.lint-format.md"
BUNDLE = "docs/bundles/python-uv.md"
SHARED = "docs/bundles/README.md"
TECHNOLOGIES = "docs/technologies/README.md"
INDEX = "docs/README.md"
ENTRY = "docs/production-readiness.md"
PRINCIPLES = "docs/principles.md"

GOOD = {
    "README.md": "# engineering-catalog\n\n[目次](docs/README.md)\n",
    PRINCIPLES: "# 考え方\n\n## DP-1 替えにくい決定に時間を使う\n",
    "docs/requirements/README.md": """\
# 要求

## product の性質

| ID | はいになるとき |
| --- | --- |
| `data` | 持つ |

## 書き方

- 「今の状態」は、次のどちらかで書く。
  - 部品が満たす: 既定で満たす。
  - 組み合わせによる: 組み合わせの文書に書く。
""",
    REQUIREMENT: """\
# quality.lint-format

## 満たす条件

1. lint
2. 同じ版
3. (外した: v0.5.0) 共通の規則
4. 整形

## 確かめ方

| 条件 | 確かめ方 | 今の状態 |
| --- | --- | --- |
| 1 | 部品 | 部品が満たす |
| 2 | 部品 | 部品が満たす |
| 4 | 条件 1 と同じ | 組み合わせによる |
""",
    GUIDE: """\
# design.boundaries

- 開くとき: 性質 `data`
- 考え方: DP-1

## 守ること

1. 向きを守る。
   - 機械: import の検査が落とす。
2. 設定を検査する。
   - test: 誤りの設定で止まる。

## 役割の表

| 役割 | 頼むこと |
| --- | --- |
| 記録の置き場 | 残す |
""",
    TECHNOLOGIES: """\
# 技術
## 表
| ID | 役割 | 推奨度 |
| --- | --- | --- |
| `sqlite` | 記録の置き場 | 選択可 |
| `python` | なし | 第一候補 |

## 推奨度

| 値 | 意味 |
| --- | --- |
| 第一候補 | まずこれを選ぶ |
| 選択可 | 選んでよい |
""",
    SHARED: """\
# 組み合わせ

## stack に依らない満たし方

| 条件 | どう |
| --- | --- |
| `quality.lint-format` の 2 | lock |
""",
    BUNDLE: """\
# python-uv

## 要求をどう満たすか

| 条件 | どう |
| --- | --- |
| [quality.lint-format](../requirements/quality.lint-format.md) の 1、4 | ruff |
""",
    INDEX: """\
# 目次

| 観点 | 行き先 |
| --- | --- |
| 向き | [守ること](guidelines/design.boundaries.md#守ること) |
| lint | [quality.lint-format](requirements/quality.lint-format.md) |

## agent-tools との境目

書き方は agent-tools の `personal-ci-check` が見る。
""",
    ENTRY: """\
# 出す前の問い

## 問い

| 番号 | 引く先 |
| --- | --- |
| A1 | `quality.lint-format` |
| B1 `data` | [design.boundaries](guidelines/design.boundaries.md) |

A の 1 問と、当たる性質の 1 問ずつに答える。「並べる物」のある 1 問では、並べて書く。

| 問い | 並べる物 | ほかの決まり |
| --- | --- | --- |
| A1 | 設定 | |
| B1 | | 手元に残す |

## 出した後のきっかけ
""",
    "actions/python-uv-ci/action.yml": "name: python-uv-ci\n",
    "copier.yml": "",
    "scripts/check.sh": "python3 scripts/check_docs.py\n",
    ".github/repo-baseline.json": '{"required_checks": ["self-check"]}\n',
}


class CheckTest(unittest.TestCase):
    def run_with(self, changes: dict[str, str]) -> list[tuple[str, int, str]]:
        return [(f.path, f.line, f.check) for f in check_docs.check(GOOD | changes)]

    def add(self, path: str, text: str) -> list[tuple[str, int, str]]:
        """GOOD の file の終わりに text を足して検査する。所見の行は、足した text の中で数える。"""
        before = GOOD[path].count("\n") + 1
        found = self.run_with({path: GOOD[path] + "\n" + text + "\n"})
        return [(p, n - before if p == path and n > before else n, c) for p, n, c in found]

    def swap(self, path: str, old: str, new: str) -> list[tuple[str, int, str]]:
        self.assertIn(old, GOOD[path])
        return self.run_with({path: GOOD[path].replace(old, new)})

    def test_good_repo_has_no_findings(self) -> None:
        self.assertEqual(check_docs.check(GOOD), [])

    # 向き

    def test_inner_document_must_not_name_outer_things(self) -> None:
        url = "https://github.com/kosako/engineering-catalog/blob/v0.4.0/docs/README.md"
        for path, text in (
            (PRINCIPLES, "[要求](requirements/README.md)"),
            (PRINCIPLES, "`docs/requirements/README.md` を見る"),
            (REQUIREMENT, "`design.boundaries` を見る"),
            (REQUIREMENT, "[境目](../guidelines/design.boundaries.md)"),
            (GUIDE, "入口の問い A1 に答える"),
            (GUIDE, "[組み合わせ](../bundles/)"),
            (GUIDE, "`../technologies/README.md` を見る"),
            (PRINCIPLES, "`./requirements/README.md` を見る"),
            (PRINCIPLES, "`requirements/README.md` を見る"),
            (PRINCIPLES, "`requirements/` を見る"),
            (PRINCIPLES, "`production-readiness.md` を見る"),
            (PRINCIPLES, "`../README.md` を見る"),
            (PRINCIPLES, "`[目次](../README.md)` と書く"),
            ("actions/python-uv-ci/action.yml", "# [目次](../../docs/README.md)"),
            (GUIDE, "../../scripts/check.sh で見る"),
            (GUIDE, f"[目次]({url})"),
            (GUIDE, f"**{url}**。"),
            (GUIDE, f"_{url}_。"),
            (GUIDE, "https://github.com/kosako/agent-tools"),
            (GUIDE, "[資料](https://example.com/a) は scripts/check.sh で見る"),
            (GUIDE, "[https://example.com/a](../technologies/README.md)"),
            (GUIDE, "copier.yml を直す"),
            (GUIDE, "python-uvの例"),
            (GUIDE, "部品 `python-uv-ci`"),
            (TECHNOLOGIES, "組み合わせ python-uv が使う"),
            (BUNDLE, "scripts/check.sh で見る"),
            (BUNDLE, "`./scripts/check.sh` で見る"),
            (BUNDLE, "agent-tools が見る"),
            (BUNDLE, "production レール"),
            (BUNDLE, "`personal-ci-check` の規則"),
            (GUIDE, "personal-ci-check を使う"),
            ("actions/python-uv-ci/action.yml", "# docs/README.md"),
        ):
            with self.subTest(path=path, text=text):
                self.assertEqual(self.add(path, text), [(path, 1, "向き")])

    def test_direction_does_not_depend_on_markdown(self) -> None:
        """同じ名前は、どの書き方の中でも 1 行に 1 件出る。"""
        names = (
            (PRINCIPLES, "docs/requirements/README.md"),
            (PRINCIPLES, "requirements/README.md"),
            (PRINCIPLES, "./requirements/"),
            (PRINCIPLES, "../README.md"),
            (PRINCIPLES, "production-readiness.md"),
            (PRINCIPLES, "scripts/check.sh"),
            (PRINCIPLES, "design.boundaries"),
            (GUIDE, "../technologies/README.md"),
            (GUIDE, "../../scripts/check.sh"),
            (GUIDE, "python-uv"),
            (BUNDLE, "./../../scripts/check.sh"),
        )
        forms = '{}|`{}`|_{}_|__{}__|**{}**|***{}***|_{}_.|__{}__。|**{}**,|`{}`.|({})|、{}。|{}.|"{}"|<!-- {} -->|    {}|- {}'
        links = "[x]({})|[x](<{}>)|`[x]({})`|[x]: {}|[x]({}#a)|[{}](https://example.com/)"
        fence = "```md\n{}\n```|~~~\n[x]: {}\n~~~|```md\n[x]({})\n```"
        for path, name in names:
            for form in f"{forms}|{links}|{fence}".split("|") + ["| a | {} |", "| a | `{}` |"]:
                with self.subTest(path=path, name=name, form=form):
                    found = [x for x in self.add(path, form.replace("{}", name)) if x[2] == "向き"]
                    self.assertEqual(found, [(path, 1 + form.count("\n") // 2, "向き")])

    def test_allowed_names_are_not_direction_findings(self) -> None:
        for path, text in (
            (GUIDE, "[要求](../requirements/README.md)、DP-1、`docs/principles.md`"),
            (BUNDLE, "`docs/technologies/README.md` と python-uv"),
            (REQUIREMENT, "`actions/checkout@<SHA> # v7.0.1`"),
            (REQUIREMENT, "`design.yml` と A1 の紙"),
            (GUIDE, "table `personal-data`、`personal-ci-checks`、問いを S3 に置く"),
            (GUIDE, "OWASP の A1"),
            (GUIDE, "https://example.com/資料/python-uv を見る"),
            (GUIDE, "[x](https://example.com/wiki/Tool_%28agent-tools%29) を見る"),
            (GUIDE, "`../requirements/README.md` と `../src/main.py`"),
            (GUIDE, "README.md、`docs/`、`../`、`./`、requirements、design.boundaries.md"),
            (PRINCIPLES, "requirements と guidelines. README.md"),
            (GUIDE, "`quality.lint-format` の 1"),
            (
                GUIDE,
                "`docs/product.md`、`scripts/`、`AGENTS.md`、`.github/repo-baseline.json`",
            ),
            (GUIDE, "[資料](https://example.com/docs/README.md#personal-data)"),
            (GUIDE, "[資料](https://example.com/python-uv/agent-tools?file=docs/README.md)"),
            (INDEX, "agent-tools の `personal-ci-check`、python-uv"),
        ):
            with self.subTest(path=path, text=text):
                self.assertEqual(self.add(path, text), [])

    def test_only_the_border_section_names_other_tools(self) -> None:
        text = GOOD[INDEX].replace("| lint |", "| lint `personal-data` |")
        guide = GOOD[GUIDE] + "\n`personal-data` の table\n"
        self.assertEqual(self.run_with({INDEX: text, GUIDE: guide}), [])

    def test_file_outside_the_layer_table(self) -> None:
        self.assertEqual(self.run_with({"tools/new.py": ""}), [("tools/new.py", 1, "向き")])

    # link

    def test_broken_links(self) -> None:
        own = "https://github.com/kosako/engineering-catalog/blob/" + "main/"
        for text in (
            "[x](none.md)",
            "[x](../../outside.md)",
            "[x](principles.md#無い見出し)",
            "[x](#無い見出し)",
            '[x](none.md "題名")',
            "![図](none.png)",
            "**[x](none.md)**",
            "```code``` [x](none.md)",
            own + "docs/none.md",
            own + "docs/principles.md#無い見出し",
            own + "docs/未作成.md",
            f"_{own}docs/none.md_。",
            f"[x]({own}docs/principles.md_)",
            f"<{own}docs/none.md>",
            f"[x]({own}docs/none.md#)",
            own.replace("https", "http") + "docs/none.md",
            "[https://example.com/a](none.md)",
            f"[https://example.com/a]({own}docs/none.md)",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.add(INDEX, text), [(INDEX, 1, "link")])

    def test_broken_url_in_code_file(self) -> None:
        url = (
            "https://github.com/kosako/engineering-catalog/blob/" + "main/docs/bundles/python-uv.md"
        )
        path = "actions/python-uv-ci/action.yml"
        self.assertEqual(self.add(path, f"# {url}#要求をどう満たすか"), [])
        self.assertEqual(self.add(path, f"# {url}#古い見出し"), [(path, 1, "link")])
        self.assertEqual(self.add(path, f"# <{url}>、{url}。"), [])
        self.assertEqual(self.add(path, f"# <{url}_>"), [(path, 1, "link")])
        self.assertEqual(self.add(path, f"# <{url}>。<{url}>、"), [])
        self.assertEqual(self.add(path, f"# <{url}。>"), [(path, 1, "link")])

    def test_good_links(self) -> None:
        own = "https://github.com/kosako/engineering-catalog/blob/" + "main/"
        for text in (
            "[x](principles.md#dp-1-替えにくい決定に時間を使う)",
            f"_{own}docs/principles.md_、**{own}docs/bundles/**。",
            f"[x]({own}docs/principles.md#dp-1-替えにくい決定に時間を使う)を見る",
            "[x](bundles/) と [y](../README.md) と [z](https://example.com/none.md)",
            "## `a` と、b\n\n## `a` と、b\n\n[x](#a-とb-1)",
            "## 閉じた題 ##\n\n[x](#閉じた題)",
            " ## 字下げした題\n\n[x](#字下げした題)",
            "```md\n[題名](URL)\n```",
            "```md\n[x][a]\n\n[a]: none.md\n```",
            f"`{own}docs/none.md`",
            f"```\n{own}docs/none.md\n```",
            "![図](principles.md)",
            "``[x](none.md)`` と ``[`x`](none.md)``",
            "題 `a`\n===\n\n[x](#題-a)",
            "> ```md\n> [x]: none.md\n> ```",
            "- ```md\n  [x](none.md)\n  ```\n\n[x](principles.md)",
            "`[x]: 先` と [x](principles.md): 説明",
            "`[題名](URL)`",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.add(INDEX, text), [])

    def test_link_targets_stay_in_the_link(self) -> None:
        for text in (
            "[a]: principles.md",
            "> [a]: none.md",
            "- 1. [a]: <principles.md>",
            "[`a`]: principles.md",
            "[^1]: 注",
            "[^1]: Python の例。",
            "本文[^1]。",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.add(INDEX, text), [(INDEX, 1, "link")])
        for text in ("``[a]: none.md``", "```\n[a]: none.md\n```"):
            with self.subTest(text=text):
                self.assertEqual(self.add(INDEX, text), [])

    def test_footnote_says_how_to_fix(self) -> None:
        """定義に空白があるかで parser の読み方は変わるが、どちらも同じ直し方を示す。"""
        for note in ("詳しい説明。", "Python の例。"):
            with self.subTest(note=note):
                text = GOOD[INDEX] + f"\n本文[^1]。\n\n[^1]: {note}\n"
                messages = [f.message for f in check_docs.check(GOOD | {INDEX: text})]
                self.assertTrue(any("文の中に書く" in message for message in messages), messages)

    def test_line_after_a_nested_code_block_is_checked(self) -> None:
        for block in (
            "~~~md\n> ~~~sh\n~~~",
            "> ```\n> a\n> ```",
            "- ```\n  a\n  ```",
            "1. ~~~\n   a\n   ~~~",
        ):
            with self.subTest(block=block):
                self.assertEqual(self.add(INDEX, f"{block}\n[x](none.md)"), [(INDEX, 4, "link")])

    def test_heading_in_code_block_is_not_an_anchor(self) -> None:
        self.assertEqual(self.add(INDEX, "```md\n## 例\n```\n[x](#例)"), [(INDEX, 4, "link")])

    # 番号

    def test_numbers_must_be_in_order(self) -> None:
        self.assertEqual(self.swap(GUIDE, "2. 設定", "3. 設定"), [(GUIDE, 10, "番号")])
        self.assertIn((REQUIREMENT, 6, "番号"), self.swap(REQUIREMENT, "2. 同じ版", "1. 同じ版"))

    def test_indented_condition_counts(self) -> None:
        for item in (" 5. 新しい条件", "\n5. 新しい条件"):
            with self.subTest(item=item):
                found = self.swap(REQUIREMENT, "4. 整形\n", f"4. 整形\n{item}\n")
                self.assertEqual(found, [(BUNDLE, 1, "網羅"), (REQUIREMENT, 1, "網羅")])

    def test_number_swallowed_by_the_line_above(self) -> None:
        for item in (
            "   5. 新しい条件",
            "5.新しい条件",
            "\u3000５． 新しい条件",
            "5\\. 新しい条件",
        ):
            with self.subTest(item=item):
                found = self.swap(REQUIREMENT, "4. 整形\n", f"4. 整形\n{item}\n")
                self.assertEqual(found, [(REQUIREMENT, 9, "番号")])
        for text in (
            "4. 整形\n3.5 倍まで\n",
            "4. 整形 (例 `--limit` 5)。\n続き `a`\n`b` 6. まで\n",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.swap(REQUIREMENT, "4. 整形\n", text), [])
        found = self.swap(GUIDE, "## 守ること\n\n", "## 守ること\n\n前置き\n9. 決まり\n\n")
        self.assertEqual([check for _, _, check in found], ["番号"])

    def test_conditions_are_one_plain_list(self) -> None:
        """許す形は 1 つだけで、ほかは全部所見になる。"""
        last = "4. 整形\n"
        for old, new in (
            ("1. lint\n", "前置き\n\n1. lint\n"),
            ("1. lint\n", "### 小見出し\n\n1. lint\n"),
            ("## 満たす条件\n", "### 満たす条件\n"),
            ("2. 同じ版\n", "2.\n"),
            ("2. 同じ版\n", "2. <!-- 同じ版 -->\n"),
            ("2. 同じ版\n", "2. &#8203;\n"),
            ("2. 同じ版\n", "2. \u3164、ー\n"),
            ("2. 同じ版\n", "2. ![同じ版](x.png)\n"),
            ("2. 同じ版\n", "02. 同じ版\n"),
            (last, "4. 整形 <ol start=5><li>新しい条件</li></ol>\n"),
            (last, f"{last}\n説明 <ol start=5><li>新しい条件</li></ol>\n"),
            (last, f"{last}\n ## 満たす条件\u3000\n\n5. 新しい条件\n"),
            (last, f"{last}\n> 5. 新しい条件\n"),
            (last, f"{last}\n```\n5. 新しい条件\n```\n"),
            (last, f"\n説明\n\n{last}"),
            (last, f"{last}\n   5. 新しい条件\n"),
            (last, f"{last}   - 新しい条件\n"),
            (last, f"{last}\n5) 新しい条件\n"),
            (last, f"{last}\n- 新しい条件\n"),
            (last, f"{last}\n<ol start=5><li>新しい条件</li></ol>\n"),
            (last, f"{last}\n| 5 | 新しい条件 |\n| --- | --- |\n"),
        ):
            with self.subTest(new=new):
                self.assertIn((REQUIREMENT, 1, "番号"), self.swap(REQUIREMENT, old, new))
        for new in (f"{last}\n   続きの説明\n", f"{last}\n`code` の説明\n\n次の説明\n"):
            with self.subTest(new=new):
                self.assertEqual(self.swap(REQUIREMENT, last, new), [])

    def test_condition_not_on_the_screen_does_not_count(self) -> None:
        """画面に出ない 2 番目の条件は、番号の持ち主にも、表と照らす相手にもならない。"""
        old = "2. 同じ版\n"
        for new in (
            f"<!--\n{old}-->\n",
            f"   ```\n   {old}   ```\n",
            f"> {old}",
            f"\n        {old}",
        ):
            with self.subTest(new=new):
                found = {check for _, _, check in self.swap(REQUIREMENT, old, new)}
                self.assertLessEqual({"名前", "網羅"}, found)

    def test_question_numbers(self) -> None:
        def swap(old: str, new: str) -> list[tuple[str, int, str]]:
            """問いを足すと、文に書いた数とも合わなくなる。それは別の test で見る。"""
            return [found for found in self.swap(ENTRY, old, new) if found[2] != "問いの数"]

        row = "| A1 | `quality.lint-format` |\n"
        self.assertEqual(swap(row, row * 2), [(ENTRY, 8, "番号")])
        many = "".join(f"| {c}{n} | |\n" for c in "CDE" for n in range(1, 9))[: -len("| E8 | |\n")]
        self.assertEqual(swap(row, row + many), [])
        found = swap(row, row + many + "| F1 | |\n")
        self.assertEqual(found, [(ENTRY, 32, "番号")])
        # 番号の形でない行も、1 問に数える。
        for bad in ("", "J100", "C1、C2", "C", "A１"):
            with self.subTest(bad=bad):
                found = swap(row, row + many + f"| {bad} | |\n")
                self.assertLessEqual({(31, "番号"), (32, "番号")}, {(n, c) for _, n, c in found})
                self.assertIn((ENTRY, 8, "番号"), swap(row, row + f"| {bad} | |\n"))

    def test_section_without_items(self) -> None:
        self.assertEqual(
            self.swap(GUIDE, "## 守ること", "## 守る"), [(INDEX, 5, "link"), (GUIDE, 1, "番号")]
        )
        self.assertIn((REQUIREMENT, 1, "番号"), self.swap(REQUIREMENT, "## 満たす条件", "## 条件"))

    # 名前

    def test_unknown_names(self) -> None:
        for text in (
            "`quality.lint-format` の 5",
            "`quality.lint-format` の `5`",
            "`quality.lint-format` の条件 5",
            "`quality.lint-format` の 1 と 5",
            "`quality.lint-format` の 1 から 9",
            "`quality.lint-format` の 1、4、 9",
            "`quality.lint-format` の `1`、`9`",
            "`quality.lint-format` の 1〜999999999999",
            "入口の問い A77 に答える",
            "入口の問い A１ に答える",
            "[quality.lint-format](requirements/quality.lint-format.md) の 3〜5",
            "`design.none` を開く",
            "DP-2 を見る",
            "DP-1O を見る",
            "DP-９９ を見る",
            "DP-1９ を見る",
            "DP-１ を見る",
            "DP-1 と DP-１",
            "DP-n１ を見る",
            "DP-1Ｏ を見る",
            "DP-Ｏ９ を見る",
            "性質 `data`、`none` のとき",
            "| J1 `none` | 問い |",
        ):
            with self.subTest(text=text):
                self.assertEqual({c for _, _, c in self.add(INDEX, text)}, {"名前"})

    def test_principles_come_from_headings(self) -> None:
        self.assertEqual(self.swap(PRINCIPLES, "## DP-1", " ## DP-1"), [])
        renamed = {c for _, _, c in self.swap(PRINCIPLES, "## DP-1", "## DP-1O")}
        self.assertEqual(renamed, {"名前"})
        self.assertEqual(
            {c for _, _, c in self.swap(PRINCIPLES, "## DP-1", "```md\n## DP-1\n```\n## ")},
            {"名前"},
        )

    def test_known_names(self) -> None:
        for text in (
            "`quality.lint-format` の 1、3〜4。`quality.lint-format` の 5 つの条件。",
            "`quality.lint-format` の条件 1 から 4。`quality.lint-format` の 1 と 5 つの例。",
            "`package.json` の 10 行目。`package.json` の 9。条件 9 を足す。",
            "`design.boundaries` の 2 を守る。`quality.yml` の 9。",
            "`quality.lint-format` の 1 と 7 日。",
            "_DP-1_、__DP-1__、**DP-1**、DP-1を見る。DP-1：DP-nを並べる。",
            "DP-1 と `DP-n`。`design.yml`、`quality.lint-format`",
            "性質 `data` のとき",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.add(INDEX, text), [])

    def test_own_condition(self) -> None:
        self.assertEqual(self.add(REQUIREMENT, "条件 1 と 3、条件 2〜4、条件 5 つ"), [])
        self.assertEqual(
            self.swap(REQUIREMENT, "条件 1 と同じ", "条件 7"), [(REQUIREMENT, 16, "名前")]
        )
        for text in ("条件 5", "条件 2〜9", "条件 1 か 5"):
            with self.subTest(text=text):
                self.assertEqual(self.add(REQUIREMENT, text), [(REQUIREMENT, 1, "名前")])

    def test_unknown_question(self) -> None:
        self.assertEqual(self.add(ENTRY, "A1 と B1 に答える。S3 に保存する。"), [])
        self.assertEqual(self.add(ENTRY, "A77 に答える"), [(ENTRY, 1, "名前")])

    def test_unknown_role(self) -> None:
        self.assertEqual(
            self.swap(TECHNOLOGIES, "| 記録の置き場 |", "| 置き場 |"), [(TECHNOLOGIES, 5, "名前")]
        )

    # 値、問いの数

    def test_fixed_values(self) -> None:
        for old, new in (
            ("| 2 | 部品 | 部品が満たす |", "| 2 | 部品 | 満たす |"),
            ("| 2 | 部品 | 部品が満たす |", "| 2 | 部品 | |"),
            ("| 2 | 部品 | 部品が満たす |", "| 2 | 部品 |"),
        ):
            with self.subTest(new=new):
                self.assertEqual(self.swap(REQUIREMENT, old, new), [(REQUIREMENT, 15, "値")])
        for old, new in (("| 選択可 |\n| `p", "| 可 |\n| `p"), ("| 選択可 |\n| `p", "| |\n| `p")):
            with self.subTest(new=new):
                self.assertEqual(self.swap(TECHNOLOGIES, old, new), [(TECHNOLOGIES, 5, "値")])

    def test_fixed_values_need_their_owner(self) -> None:
        requirements = "docs/requirements/README.md"
        found = self.swap(requirements, "## 書き方", "## 形")
        self.assertEqual(found, [(requirements, 1, "値")] * 2)
        for old, new in (
            ("| 値 | 意味 |", "| 名 | 意味 |"),
            ("| 値 | 意味 |", "| 値 | 説明 |"),
            ("## 推奨度", "## 勧め方"),
        ):
            with self.subTest(new=new):
                found = self.swap(TECHNOLOGIES, old, new)
                self.assertEqual(found, [(TECHNOLOGIES, n, "値") for n in (5, 6)])
        found = self.swap(TECHNOLOGIES, "## 表", "## 一覧")
        self.assertEqual(found, [(TECHNOLOGIES, 1, "値")])
        # 別の項目の下の list は、「今の状態」の値ではない。
        other = GOOD[requirements] + "- 確認の種別\n  - 済んだ: 読んで見る。\n"
        changed = GOOD[REQUIREMENT].replace("| 2 | 部品 | 部品が満たす |", "| 2 | 部品 | 済んだ |")
        found = self.run_with({requirements: other, REQUIREMENT: changed})
        self.assertEqual(found, [(REQUIREMENT, 15, "値")])
        # 値の表にも空の行があると、空の欄が「ある値」に見える。
        empty = GOOD[TECHNOLOGIES].replace("選択可", "")
        self.assertEqual(self.run_with({TECHNOLOGIES: empty}), [(TECHNOLOGIES, 5, "値")])

    def test_question_counts(self) -> None:
        second = "| B2 `data` | |\n\nA の"
        for old, new, line in (
            ("\nA の", second, 11),
            ("A の 1 問", "A の 2 問", 10),
            ("性質の 1 問", "性質の 2 問", 10),
            ("のある 1 問", "のある 2 問", 10),
            ("| A1 | 設定 |", "| A1 | |", 10),
            ("| B1 | | 手元", "| B1 | 画面 | 手元", 10),
            ("| A1 | 設定 |", "| J1 | 設定 |", 14),
            ("| A1 | 設定 | |\n| B1 | |", "| A1、B1 | 設定 |", 10),
            ("| A1 | 設定 |", "| | 設定 |", 14),
            ("A の 1 問と、", "", 1),
            ("のある 1 問では", "のある 1問では", 1),
            ("並べて書く。", "並べて書く。「並べる物」のある 1 問では、書く。", 1),
        ):
            with self.subTest(old=old, new=new):
                self.assertEqual(set(self.swap(ENTRY, old, new)), {(ENTRY, line, "問いの数")})
        # 列の足りない行も、末尾の欄が空の行も、番号は見る。
        for new, lines in (
            ("| A1 | | 手元に残す |", (14, 15)),
            ("| A1 |||", (14, 15)),
            ("| J1 |", (15,)),
        ):
            with self.subTest(new=new):
                found = self.swap(ENTRY, "| B1 | | 手元に残す |", new)
                self.assertEqual(found, [(ENTRY, n, "問いの数") for n in lines])
        # 性質の書き忘れと、A の問いが減ったことは、数が合っていても見つける。
        for old, new in (
            ("| B1 `data` |", "| B1 |"),
            ("| A1 |", "| J1 |"),
            ("| B1 `data` |", "| A2 `data` |"),
        ):
            with self.subTest(old=old, new=new):
                found = [x for x in self.swap(ENTRY, old, new) if x[2] == "問いの数"]
                self.assertIn((ENTRY, 10, "問いの数"), found)
                self.assertTrue({n for _, n, _ in found} & {7, 8})
        # 性質を足して、問いを足し忘れたとき。
        added = GOOD["docs/requirements/README.md"].replace(
            "| 持つ |\n", "| 持つ |\n| `ui` | 使う |\n"
        )
        found = self.run_with({"docs/requirements/README.md": added})
        self.assertEqual(found, [(ENTRY, 10, "問いの数")])

    def test_table_rows_are_read_as_written(self) -> None:
        # Markdown は、字下げした行も、頭の「|」の無い行も、表の行として出す。
        row, line = "| `python` | なし | 第一候補 |", "| 推奨度 |\n| --- |"
        for old, new, n in (
            (row, " " + row, 6),
            (row, row.strip("| "), 6),
            (line, line.replace("\n", "\n "), 4),
        ):
            with self.subTest(new=new):
                self.assertIn((TECHNOLOGIES, n, "表"), self.swap(TECHNOLOGIES, old, new))

    # 網羅

    def test_condition_missing_or_twice(self) -> None:
        self.assertEqual(self.swap(BUNDLE, "の 1、4", "の 1"), [(BUNDLE, 1, "網羅")])
        self.assertEqual(self.swap(BUNDLE, "の 1、4", "の 1、2、4"), [(BUNDLE, 7, "網羅")])
        second = "の 1、4、`quality.lint-format` の 2"
        found = self.swap(BUNDLE, "の 1、4", second)
        self.assertEqual(set(found), {(BUNDLE, 7, "網羅"), (BUNDLE, 1, "網羅")})
        self.assertEqual(self.swap(BUNDLE, "| ruff |", "| `quality.lint-format` の 2 |"), [])
        self.assertEqual(
            self.swap(SHARED, "## stack に依らない満たし方", "## 満たし方"), [(BUNDLE, 1, "網羅")]
        )

    def test_condition_cells_have_one_form(self) -> None:
        for cell in ("の 1、 4", "の 1〜4", "の 1 と 4", "の `1`、4、", "1、4"):
            with self.subTest(cell=cell):
                found = self.swap(BUNDLE, "の 1、4", cell)
                self.assertEqual(set(found), {(BUNDLE, 7, "網羅"), (BUNDLE, 1, "網羅")})
        self.assertIn((SHARED, 7, "網羅"), self.swap(SHARED, "`quality.lint-format` の 2", "全部"))

    def test_removed_condition_leaves_the_table(self) -> None:
        self.assertEqual(self.swap(BUNDLE, "の 1、4", "の 1、3、4"), [(BUNDLE, 7, "網羅")])
        self.assertEqual(self.add(INDEX, "`quality.lint-format` の 3 は外した"), [])

    def test_how_to_check_lists_every_condition(self) -> None:
        for old, new in (
            ("| 2 | 部品 | 部品が満たす |\n", ""),
            ("| 2 |", "| 1 |"),
            ("| 2 |", "| 9 |"),
        ):
            with self.subTest(old=old, new=new):
                self.assertEqual(self.swap(REQUIREMENT, old, new), [(REQUIREMENT, 1, "網羅")])

    def test_each_stack_is_checked(self) -> None:
        self.assertIn(
            ("docs/bundles/node-npm.md", 1, "網羅"),
            self.run_with({"docs/bundles/node-npm.md": "# node-npm\n"}),
        )

    # 一覧、引かれない文書

    def test_document_missing_from_index(self) -> None:
        self.assertEqual(
            self.swap(INDEX, "[quality.lint-format](requirements/quality.lint-format.md)", "lint"),
            [(REQUIREMENT, 1, "一覧")],
        )

    def test_image_does_not_index_a_document(self) -> None:
        found = self.swap(INDEX, "| lint | [quality", "| lint | ![quality")
        self.assertEqual(found, [(REQUIREMENT, 1, "一覧")])

    def test_document_not_asked(self) -> None:
        self.assertEqual(
            self.swap(ENTRY, "`quality.lint-format`", "lint"), [(REQUIREMENT, 1, "引かれない文書")]
        )
        # 表の外の文と、引く先でない欄に名前があっても、引いたことにならない。
        elsewhere = GOOD[ENTRY].replace("`quality.lint-format`", "lint")
        for text in (
            elsewhere.replace("## 問い\n", "## 問い\n\n`quality.lint-format` を見る。\n"),
            elsewhere.replace("| A1 |", "| A1 `quality.lint-format` |"),
        ):
            found = self.run_with({ENTRY: text})
            self.assertIn((REQUIREMENT, 1, "引かれない文書"), found)
        moved = (
            GOOD[ENTRY].replace("`quality.lint-format`", "lint")
            + "\n| きっかけ | 開く所 |\n| --- | --- |\n| 同じ指摘が続く | `quality.lint-format` |\n"
        )
        self.assertEqual(self.run_with({ENTRY: moved}), [])

    # 形

    def test_guideline_shape(self) -> None:
        self.assertEqual(self.swap(GUIDE, "- 開くとき: 性質 `data`\n", ""), [(GUIDE, 1, "形")])
        self.assertEqual(self.swap(GUIDE, "- 考え方: DP-1\n", ""), [(GUIDE, 1, "形")])
        for value in (
            "",
            "DP-1O",
            "DP-９９",
            "DP-1９",
            "DP-１",
            "DP-1Ｏ",
            "DP-1 と DP-1",
            "DP-1、",
        ):
            with self.subTest(value=value):
                found = self.swap(GUIDE, "- 考え方: DP-1", f"- 考え方: {value}")
                self.assertIn((GUIDE, 1, "形"), found)
        self.assertEqual(self.swap(GUIDE, "- 考え方: DP-1", "- 考え方: DP-1、DP-1"), [])
        self.assertEqual(
            self.swap(GUIDE, "- 開くとき: 性質 `data`", "- 開くとき: "), [(GUIDE, 1, "形")]
        )
        self.assertEqual(self.swap(GUIDE, "   - 機械: ", "   - "), [(GUIDE, 8, "形")])
        self.assertEqual(self.swap(GUIDE, "   - 機械: ", "   - 機械的に "), [(GUIDE, 8, "形")])
        self.assertEqual(self.swap(GUIDE, "   - test: ", "   - tests: "), [(GUIDE, 10, "形")])

    def test_rules_must_end_near_the_top(self) -> None:
        self.assertEqual(self.swap(GUIDE, "\n## 守ること", "\n" * 39 + "\n## 守ること"), [])
        found = self.swap(GUIDE, "\n## 守ること", "\n" * 40 + "\n## 守ること")
        self.assertEqual(found, [(GUIDE, 51, "形")])

    def test_at_most_ten_rules(self) -> None:
        extra = "".join(f"{n}. x\n   - review: y\n" for n in range(3, 12))
        text = GOOD[GUIDE].replace("で止まる。\n", "で止まる。\n" + extra)
        self.assertEqual(self.run_with({GUIDE: text}), [(GUIDE, 28, "形")])
        self.assertEqual(self.run_with({GUIDE: text.replace("11. x\n   - review: y\n", "")}), [])

    # 長さ

    def test_length(self) -> None:
        limit = check_docs.LIMITS["README.md"]
        body = GOOD["README.md"]
        fits = body + "x\n" * (limit - body.count("\n"))
        self.assertEqual(self.run_with({"README.md": fits}), [])
        self.assertEqual(
            self.run_with({"README.md": fits + "x\n"}), [("README.md", limit + 1, "長さ")]
        )

    def test_document_without_limit(self) -> None:
        self.assertEqual(
            self.run_with({"docs/technologies/new.md": "# new\n"}),
            [("docs/technologies/new.md", 1, "長さ")],
        )

    def test_length_of_a_directory(self) -> None:
        limit = check_docs.LIMITS["docs/bundles/"]
        found = self.run_with({SHARED: GOOD[SHARED] + "\n" + "x\n" * limit})
        self.assertEqual([(p, c) for p, _, c in found], [(SHARED, "長さ")])


class MainTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def init(self, files: dict[str, str]) -> None:
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        for path, text in files.items():
            (self.root / path).parent.mkdir(parents=True, exist_ok=True)
            (self.root / path).write_text(text, encoding="utf-8")

    def run_main(self, *argv: str) -> tuple[int, str]:
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = check_docs.main(list(argv) or [str(self.root)])
        return code, out.getvalue()

    def test_exit_codes_and_output(self) -> None:
        self.init(GOOD)
        self.assertEqual(self.run_main()[0], 0)
        with (self.root / INDEX).open("a", encoding="utf-8") as file:
            file.write("[x](none.md)\n")
        code, output = self.run_main()
        self.assertEqual(code, 1)
        self.assertIn(f"{INDEX}:11: [link] none.md の先に file が無い。", output)

    def test_deleted_and_ignored_files_are_skipped(self) -> None:
        self.init(
            GOOD | {"old.md": "[x](none.md)\n", "ignored.md": "", ".gitignore": "ignored.md\n"}
        )
        subprocess.run(["git", "-C", str(self.root), "add", "."], check=True)
        (self.root / "old.md").unlink()
        self.assertEqual(self.run_main()[0], 0)

    def test_cannot_run(self) -> None:
        self.assertEqual(self.run_main(str(self.root / "none"))[0], 2)
        self.assertEqual(self.run_main("a", "b")[0], 2)
        self.init({})
        self.assertEqual(self.run_main()[0], 2)
        (self.root / "a.md").write_bytes(b"\xff")
        code, output = self.run_main()
        self.assertEqual(code, 2)
        self.assertIn("a.md が UTF-8 でない", output)


if __name__ == "__main__":
    unittest.main()
