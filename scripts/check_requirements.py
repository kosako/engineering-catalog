#!/usr/bin/env python3
"""要求の文書の「満たす条件」の形を確かめる (engineering-catalog の CI で使う)。

usage: check_requirements.py   (引数はとらない。repo の git が追跡している docs/requirements/ の直下の文書を見る)

点検 (checks/ci-evidence) は、条件の番号を engineering-catalog の tag ごとに読む。読み方は、この file の parse_conditions に
1 つにまとめ、点検も同じものを使う。

守る性質: parse_conditions が返す番号は、画面に見える「満たす条件」の節の番号付きの list の番号と同じ。そう言い切れない
書き方は、読まずに止める。

文書は CommonMark の parser (markdown-it-py) で token の並びにして読む。HTML もこの並びから作るので、画面と同じ組み立てを
読むことになる。CommonMark の決まり (code block、HTML、字下げ) を自前でまねない。まねると、端の書き方で画面とずれる。

markdown-it-py が要る。CI では次のように動かす。
uv run --no-project --with markdown-it-py==4.2.0 -- python -I -B scripts/check_requirements.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path, PurePosixPath

from markdown_it import MarkdownIt
from markdown_it.token import Token

sys.path.insert(0, str(Path(__file__).resolve().parent))

from self_check import tracked_files  # noqa: E402

REQUIREMENTS_DIR = PurePosixPath("docs/requirements")
CONDITIONS_TITLE = "満たす条件"
# 書いた番号は、頭に 0 を付けない半角の数字 (CommonMark は 9 桁まで)。
_NUMBER = re.compile(r"[1-9][0-9]{0,8}")
# 番号の形で始まる行 (全角も含む)。条件の項目になっていない所にあれば、書き間違いとして止める。
_NUMBER_LIKE = re.compile(r"[0-9０-９]+[.．)）]")

_PARSER = MarkdownIt("commonmark")


def _is_title(tokens: list[Token], index: int, tags: tuple[str, ...]) -> bool:
    token = tokens[index]
    return token.type == "heading_open" and token.tag in tags and token.level == 0


def parse_conditions(text: str) -> tuple[list[tuple[int, str]], str | None]:
    """「満たす条件」の節の条件を (番号, 項目の最初の行) の順に読み、形が決まりに合わなければ理由も返す。

    - 節は、h2 の見出し「満たす条件」から、次の h1 か h2 の見出しまで。見出しは 1 つだけ。
    - 節は、見出しのすぐ後ろの番号付きの list から始める。番号付きの list は、節の中に 1 つだけ。
    - 番号は 1 から欠けずに並び、頭に 0 を付けず、後ろは点 (`1.`)。
    - 番号の形で始まる行を、項目の続きや段落に置かない (条件の項目になっていない番号は、書き間違いとして止める)。
    """
    tokens = _PARSER.parse(text)
    titles = [
        i
        for i in range(len(tokens) - 1)
        if _is_title(tokens, i, ("h2",)) and tokens[i + 1].content.strip() == CONDITIONS_TITLE
    ]
    if not titles:
        return [], f"「## {CONDITIONS_TITLE}」の節が無い"
    if len(titles) > 1:
        return [], f"「## {CONDITIONS_TITLE}」の節が {len(titles)} つある"
    start = titles[0] + 3  # heading_open、inline、heading_close の次
    end = next((i for i in range(start, len(tokens)) if _is_title(tokens, i, ("h1", "h2"))), len(tokens))
    section = tokens[start:end]
    if not section or section[0].type != "ordered_list_open":
        return [], "見出しのすぐ後ろが、番号付きの list でない"
    lists = sum(1 for token in section if token.type == "ordered_list_open" and token.level == 0)
    if lists != 1:
        return [], f"節に番号付きの list が {lists} つある (条件は 1 つの list に書く)"

    items: list[tuple[int, str]] = []
    first_inline_of_item = False
    for token in section:
        if token.type == "list_item_open" and token.level == 1:
            if token.markup != ".":
                return [], f"番号の後ろが点でない: {token.info}{token.markup} (`1.` の形に書く)"
            if not _NUMBER.fullmatch(token.info):
                return [], f"番号の形が違う: {token.info!r} (頭に 0 を付けない半角の数字で書く)"
            items.append((int(token.info), ""))
            first_inline_of_item = True
            continue
        if token.type != "inline":
            continue
        lines = token.content.split("\n")
        if first_inline_of_item:
            # 項目の最初の行は条件の文。続きの行だけを見る。
            items[-1] = (items[-1][0], lines[0].strip())
            lines = lines[1:]
            first_inline_of_item = False
        for line in lines:
            if _NUMBER_LIKE.match(line.strip()):
                return [], f"条件の項目になっていない、番号の形の行がある: {line.strip()!r} (条件は行の頭から `1. ` で書く)"

    numbers = [number for number, _ in items]
    if numbers != list(range(1, len(numbers) + 1)):
        return items, f"条件の番号が 1 から欠けずに並んでいない: {numbers} (番号は付け替えず、外した条件も行を残す)"
    return items, None


def condition_numbers(text: str) -> list[int] | None:
    """「満たす条件」の番号を順に返す。形が決まりに合わなければ None。"""
    items, error = parse_conditions(text)
    return None if error else [number for number, _ in items]


def requirement_error(text: str) -> str | None:
    """要求の文書の「満たす条件」の形が決まりに合わなければ、理由を返す。"""
    return parse_conditions(text)[1]


def run(root: Path, paths: list[str]) -> int:
    """paths のうち要求の文書の形を検査し、所見を出して exit code を返す。"""
    findings: list[tuple[str, str]] = []
    documents = 0
    for path in sorted(paths):
        posix = PurePosixPath(path)
        if posix.parent != REQUIREMENTS_DIR or posix.suffix != ".md" or posix.name == "README.md":
            continue
        documents += 1
        try:
            text = (root / path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            findings.append((path, f"file を読めない: {error}"))
            continue
        error = requirement_error(text)
        if error:
            findings.append((path, error))

    for path, message in findings:
        print(f"::error file={path}::{message}")
    if documents == 0:
        print("::error::検査する要求の文書が無い (0 件)")
        return 1
    print(f"check-requirements: 要求の文書 {documents} 件を見た。所見 {len(findings)} 件")
    return 1 if findings else 0


def main(argv: list[str]) -> int:
    if argv:
        print("usage: check_requirements.py (引数はとらない)", file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parent.parent
    paths = tracked_files(root)
    if paths is None:
        return 2
    return run(root, paths)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
