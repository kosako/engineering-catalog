#!/usr/bin/env python3
"""engineering-catalog 自身の CI の検査 (self-check)。

確かめること:

- git で追跡している JSON の file を、厳しい JSON として読めること。key の重複と、JSON の仕様に無い
  `NaN`・`Infinity`・`-Infinity` も不正とする。
- 見た JSON の file が 0 件なら失敗にする (何も見ずに通らないため)。
- `docs/requirements/` の直下の要求の文書 (README を除く) に「## 満たす条件」の節が 1 つだけあり、節の中の番号付きの
  list の番号が 1 から欠けずに並ぶこと。点検 (checks/ci-evidence) が、この番号を tag ごとに読むため。見た要求の文書が
  0 件なら失敗にする。

標準 library だけで動かす。repo の中で `python3 -I -B scripts/self_check.py` として走らせる。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    keys = [key for key, _ in pairs]
    duplicated = sorted({key for key in keys if keys.count(key) > 1})
    if duplicated:
        raise ValueError(f"key が重複している: {', '.join(duplicated)}")
    return dict(pairs)


def _reject_constant(name: str) -> object:
    raise ValueError(f"JSON の仕様に無い値: {name}")


def json_error(text: str) -> str | None:
    """厳しい JSON として読めなければ理由を返す。"""
    try:
        json.loads(
            text,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_constant,
        )
    except ValueError as error:
        return f"JSON として読めない: {error}"
    return None


REQUIREMENTS_DIR = PurePosixPath("docs/requirements")
CONDITIONS_HEADING = "## 満たす条件"
# 番号の行は、行の頭から半角の数字、点、空白の形 (`1. `) で書く。
_CONDITION = re.compile(r"([0-9]+)\. ")
# 数字 (全角も含む) と点 (全角も含む) で始まる行。決まりの形でなければ、番号の行の書き間違いとして止める。
_NUMBER_LIKE = re.compile(r"[0-9０-９]+[.．]")
# code block の囲み (3 文字以上の ` か ~)。囲みの中の見出しや番号は数えない。CommonMark と同じく、backtick の囲みは、
# 後ろの情報の文字列に backtick があれば開かない。開いた囲みは、同じ記号で長さが同じ以上、後ろに空白しか無い行でだけ閉じる。
_FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)$")


def _outside_code(lines: list[str]) -> list[tuple[int, str]]:
    """code block と HTML の comment の外の行だけを、(行の位置, 行) で返す。

    どちらも画面には条件として出ないので、中の見出しや番号を数えない。
    """
    outside: list[tuple[int, str]] = []
    fence: tuple[str, int] | None = None  # 開いた囲みの記号と長さ
    in_comment = False
    for index, line in enumerate(lines):
        if in_comment:
            in_comment = "-->" not in line
            continue
        match = _FENCE.match(line)
        if fence is None:
            if match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
                fence = (match.group(1)[0], len(match.group(1)))
                continue
            stripped = line.lstrip()
            if stripped.startswith("<!--"):
                in_comment = "-->" not in stripped[4:]
                continue
            outside.append((index, line))
            # 行の途中で開き、同じ行で閉じない comment は、次の行から閉じるまでを数えない。
            in_comment = line.rfind("<!--") > line.rfind("-->")
            continue
        if (
            match
            and match.group(1)[0] == fence[0]
            and len(match.group(1)) >= fence[1]
            and not match.group(2).strip()
        ):
            fence = None
    return outside


def _conditions_section(text: str) -> tuple[int, list[str]]:
    """「満たす条件」の節の数と、最初の節の中の行 (code block の外だけ) を返す。"""
    outside = _outside_code(text.splitlines())
    starts = [position for position, (_, line) in enumerate(outside) if line.rstrip() == CONDITIONS_HEADING]
    if not starts:
        return 0, []
    section: list[str] = []
    for _, line in outside[starts[0] + 1 :]:
        if line.startswith(("## ", "# ")):
            break
        section.append(line)
    return len(starts), section


def condition_numbers(text: str) -> list[int] | None:
    """「満たす条件」の節の、番号付きの list の番号を順に返す。節が無ければ None。

    番号の行は、行の頭から `1. ` の形で書く。字下げした続きの行、code block と HTML の comment の中、次の `## ` か
    `# ` の見出しより後は数えない。
    """
    count, section = _conditions_section(text)
    if count == 0:
        return None
    return [int(match.group(1)) for match in (_CONDITION.match(line) for line in section) if match]


def requirement_error(text: str) -> str | None:
    """要求の文書の「満たす条件」の形が決まりに合わなければ、理由を返す。"""
    count, section = _conditions_section(text)
    if count == 0:
        return f"「{CONDITIONS_HEADING}」の節が無い"
    if count > 1:
        return f"「{CONDITIONS_HEADING}」の節が {count} つある"
    for line in section:
        if _NUMBER_LIKE.match(line) and not _CONDITION.match(line):
            return f"番号の行の形が違う: {line.strip()!r} (行の頭から、半角の数字、点、空白の順に書く)"
    numbers = condition_numbers(text) or []
    if not numbers:
        return "「満たす条件」の節に、番号付きの条件が無い"
    if numbers != list(range(1, len(numbers) + 1)):
        return f"条件の番号が 1 から欠けずに並んでいない: {numbers} (番号は付け替えず、外した条件も行を残す)"
    return None


def run_requirements(root: Path, paths: list[str]) -> int:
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
    print(f"self-check: 要求の文書 {documents} 件を見た。所見 {len(findings)} 件")
    return 1 if findings else 0


def run(root: Path, paths: list[str]) -> int:
    """paths (root からの相対の path) のうち JSON の file を検査し、所見を出して exit code を返す。"""
    findings: list[tuple[str, str]] = []
    json_files = 0
    for path in sorted(paths):
        if PurePosixPath(path).suffix != ".json":
            continue
        json_files += 1
        try:
            text = (root / path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            findings.append((path, f"file を読めない: {error}"))
            continue
        error = json_error(text)
        if error:
            findings.append((path, error))

    for path, message in findings:
        print(f"::error file={path}::{message}")
    if json_files == 0:
        print("::error::検査する JSON の file が無い (0 件)")
        return 1
    print(f"self-check: JSON {json_files} 件を見た。所見 {len(findings)} 件")
    return 1 if findings else 0


def tracked_files(root: Path) -> list[str] | None:
    """root の git が追跡している file の一覧を返す。読めなければ None。"""
    try:
        listed = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            check=True,
            capture_output=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"self-check: git の追跡している file を読めない: {error}", file=sys.stderr)
        return None
    try:
        return [item.decode("utf-8") for item in listed.split(b"\0") if item]
    except UnicodeDecodeError as error:
        print(f"self-check: file の名前を読めない: {error}", file=sys.stderr)
        return None


def main(argv: list[str]) -> int:
    if argv:
        print("usage: self_check.py (引数はとらない)", file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parent.parent
    paths = tracked_files(root)
    if paths is None:
        return 2
    json_code = run(root, paths)
    requirements_code = run_requirements(root, paths)
    return 1 if json_code or requirements_code else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
