#!/usr/bin/env python3
"""要求の文書の「満たす条件」の形を確かめる (engineering-catalog の CI で使う)。

usage: check_requirements.py   (引数はとらない。repo の git が追跡している docs/requirements/ の直下の文書を見る)

点検 (checks/ci-evidence) は、条件の番号を engineering-catalog の tag ごとに読む。読み方は、この file の parse_conditions に
1 つにまとめ、点検も同じものを使う。

文書は CommonMark の parser (markdown-it-py) で token の並びにして読む。HTML もこの並びから作るので、画面と同じ組み立てを
読むことになる。CommonMark の決まり (code block、HTML、字下げ) を自前でまねない。そのうえで、「満たす条件」の節に
置いてよい token の種類を決め (allow-list)、それ以外は止める。守る性質は parse_conditions の説明にある。

markdown-it-py が要る。CI では次のように動かす。
uv run --no-project --with markdown-it-py==4.2.0 -- python -I -B scripts/check_requirements.py
"""

from __future__ import annotations

import re
import sys
import unicodedata
from pathlib import Path, PurePosixPath

from markdown_it import MarkdownIt
from markdown_it.token import Token

sys.path.insert(0, str(Path(__file__).resolve().parent))

from self_check import tracked_files  # noqa: E402

REQUIREMENTS_DIR = PurePosixPath("docs/requirements")
CONDITIONS_TITLE = "満たす条件"
# 書いた番号は、頭に 0 を付けない半角の数字 (CommonMark は 9 桁まで)。
_NUMBER = re.compile(r"[1-9][0-9]{0,8}")
# 番号の形で始まる文 (全角も含む)。書き間違いを拾う補助で、守る性質の保証には含めない。
_NUMBER_LIKE = re.compile(r"[0-9０-９]+[.．)）]")

# 節の中に置いてよい token の種類 (種類, 深さ)。点検が読む v0.1.0、v0.2.0、今の要求の文書で使っている種類だけを許す。
# 番号付きの list 1 つ、その項目、項目の中の段落、list の後ろの段落。ほかの種類 (HTML、引用、入れ子の list、code block、
# 小見出し、箇条書き) は止める。足すときは、画面に番号付きの list を作りうるかを見てから足す。
_BLOCK_ALLOWED = {
    ("ordered_list_open", 0),
    ("ordered_list_close", 0),
    ("list_item_open", 1),
    ("list_item_close", 1),
    ("paragraph_open", 2),
    ("paragraph_close", 2),
    ("inline", 3),
    ("paragraph_open", 0),
    ("paragraph_close", 0),
    ("inline", 1),
}
# 段落の中に置いてよい token の種類。ふつうの文字、行の中の code、改行だけ (HTML は止める)。
_INLINE_ALLOWED = {"text", "code_inline", "softbreak"}

_PARSER = MarkdownIt("commonmark")


def _is_title(tokens: list[Token], index: int, tags: tuple[str, ...]) -> bool:
    token = tokens[index]
    return token.type == "heading_open" and token.tag in tags and token.level == 0


def _visible_lines(inline: Token) -> list[str]:
    """段落の、画面に出る文を行ごとに返す (escape や文字参照は decode 済み)。行の中の code は ` で囲んだまま残す。"""
    lines = [""]
    for child in inline.children or []:
        if child.type == "softbreak":
            lines.append("")
        elif child.type == "text":
            lines[-1] += child.content
        elif child.type == "code_inline":
            lines[-1] += child.markup + child.content + child.markup
    return lines


# 条件の文として数える文字 (allow-list)。半角と全角の英数字と、Unicode の名前が次で始まる文字 (ひらがな、カタカナ、漢字)。
# code point の帯では決めない。帯には結合の印や句読点が混ざり (U+3099、U+30FB)、拡張の漢字 (𠮷) は外れるため。空に見える
# 文字 (U+3164 は文字、U+2800 は記号に分類される) も、名前で外れる。
_ASCII_WORD = re.compile(r"[0-9A-Za-z]")
_WORD_NAMES = (
    "FULLWIDTH DIGIT ",
    "FULLWIDTH LATIN CAPITAL LETTER ",
    "FULLWIDTH LATIN SMALL LETTER ",
    "HIRAGANA LETTER ",
    "KATAKANA LETTER ",
    "HALFWIDTH KATAKANA LETTER ",
    "CJK UNIFIED IDEOGRAPH-",
    "CJK COMPATIBILITY IDEOGRAPH-",
)


def _is_visible(char: str) -> bool:
    """条件の文として数える文字か。空白、幅の無い文字、空に見える文字、記号、結合の印だけでは、文があることにしない。"""
    return bool(_ASCII_WORD.fullmatch(char)) or unicodedata.name(char, "").startswith(_WORD_NAMES)


def _has_content(inline: Token) -> bool:
    """段落に、画面に出る中身があるか。行の中の code は、区切りの backtick を除いた中身で見る。"""
    return any(
        _is_visible(char)
        for child in inline.children or []
        if child.type in ("text", "code_inline")
        for char in child.content
    )


def _lint(lines: list[str]) -> str | None:
    for line in lines:
        if _NUMBER_LIKE.match(line.strip()):
            return f"条件の項目になっていない、番号の形の文がある: {line.strip()!r} (条件は行の頭から `1. ` で書く)"
    return None


def parse_conditions(text: str) -> tuple[list[tuple[int, str]], str | None]:
    """「満たす条件」の節の条件を (番号, 条件の文の最初の行) の順に読み、形が決まりに合わなければ理由も返す。

    守る性質 (これを満たさない書き方は、すべて止める):

    - 節 (h2「満たす条件」から、次の h1 か h2 まで) の構文木には、決めた種類の token だけがある。見出しは 1 つだけ。
    - 番号付きの list は、深さを問わず 1 つだけで、節の最初に置く。
    - 返す番号は、その list の項目の番号。番号は 1 から欠けずに並び、頭に 0 を付けず、後ろは点 (`1.`)。項目には文がある
      (英数字、ひらがな、カタカナ、漢字を 1 文字以上含む)。

    この 3 つから、画面の節には番号付きの list が 1 つだけ出て、その番号は返す番号と同じになる。番号の形で始まる文を
    止めるのは、書き間違いを拾う補助で、上の性質の保証には含めない。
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
    for token in section:
        if (token.type, token.level) not in _BLOCK_ALLOWED:
            return [], f"節に置けない書き方がある: {token.type} (置けるのは、番号付きの list 1 つと、その後ろの段落だけ)"
        for child in token.children or []:
            if child.type not in _INLINE_ALLOWED:
                return [], f"節に置けない書き方がある: {child.type} (段落の中は、ふつうの文と行の中の code だけ)"
    lists = sum(1 for token in section if token.type == "ordered_list_open")
    if lists != 1:
        return [], f"節に番号付きの list が {lists} つある (条件は 1 つの list に書く)"

    items: list[tuple[int, str]] = []
    paragraphs_in_item = 0
    for token in section:
        if token.type == "list_item_open":
            if token.markup != ".":
                return [], f"番号の後ろが点でない: {token.info}{token.markup} (`1.` の形に書く)"
            if not _NUMBER.fullmatch(token.info):
                return [], f"番号の形が違う: {token.info!r} (頭に 0 を付けない半角の数字で書く)"
            items.append((int(token.info), ""))
            paragraphs_in_item = 0
            has_content = False
        elif token.type == "list_item_close":
            if not has_content:
                return [], f"条件 {items[-1][0]} に文が無い (空の項目)"
        elif token.type == "inline" and token.level == 3:
            lines = _visible_lines(token)
            if paragraphs_in_item == 0:
                items[-1] = (items[-1][0], lines[0].strip())
                lines = lines[1:]
                has_content = _has_content(token)
            paragraphs_in_item += 1
            error = _lint(lines)
            if error:
                return [], error
        elif token.type == "inline":
            error = _lint(_visible_lines(token))
            if error:
                return [], error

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
