#!/usr/bin/env python3
"""engineering-catalog 自身の CI の検査 (self-check)。

確かめること:

- git で追跡している JSON の file を、厳しい JSON として読めること。key の重複と、JSON の仕様に無い
  `NaN`・`Infinity`・`-Infinity` も不正とする。
- 見た JSON の file が 0 件なら失敗にする (何も見ずに通らないため)。
- `docs/requirements/` の直下の要求の文書 (README を除く) の「## 満たす条件」の節が、決めた形であること
  (parse_conditions)。番号は 1 から欠けずに並ぶ。点検 (checks/ci-evidence) が、この番号を tag ごとに読むため。見た
  要求の文書が 0 件なら失敗にする。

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
# 条件の行: 行の頭から、半角の数字、点、空白、文の順 (`1. 条件`)。
_CONDITION = re.compile(r"([0-9]+)\. (?=\S)")
# 番号の形の行 (全角の数字、点のない `1)`、空白の無い `1.条件` を含む)。条件の行の形でなければ止める。
_NUMBER_LIKE = re.compile(r"[0-9０-９]+[.．)）]")
# 節の終わり (どの深さの見出しでも)。
_HEADING = re.compile(r"#{1,6}(\s|$)")


def parse_conditions(text: str) -> tuple[list[tuple[int, str]], str | None]:
    """「満たす条件」の節の条件を (番号, 行の文) の順に読み、形が決まりに合わなければ理由も返す。

    守る性質: 返す番号は、画面に見える最上位の番号と同じ。そうと言い切れない書き方は、まねて読まずに止める。

    - 節は、見出しのすぐ後ろの番号の list から始める。list の中の行は、条件の行、続きの行 (直前の番号の後ろの文の頭
      まで、空白で字下げする)、空の行だけ。
    - list の後ろには説明の段落を置いてよい。ただし、番号の形の行は (字下げしても) 置かない。code block や HTML の中の
      番号も同じ。
    - 見出しの行は、code block の中も含めて数える。2 つあれば止める。
    """
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.rstrip() == CONDITIONS_HEADING]
    if not starts:
        return [], f"「{CONDITIONS_HEADING}」の節が無い"
    if len(starts) > 1:
        return [], f"「{CONDITIONS_HEADING}」の節が {len(starts)} つある"
    items: list[tuple[int, str]] = []
    width = 0  # 直前の条件の行の、番号の後ろの文の頭の位置
    in_list = True
    for line in lines[starts[0] + 1 :]:
        if _HEADING.match(line):
            break
        if not line.strip():
            continue
        body = line.lstrip(" ")
        indent = len(line) - len(body)
        if body.startswith("\t") or "\t" in line[:indent]:
            return [], f"字下げに tab がある: {line.strip()!r} (空白で字下げする)"
        if in_list:
            match = _CONDITION.match(line)
            if match:
                items.append((int(match.group(1)), line[match.end() :].strip()))
                width = match.end()
                continue
            if _NUMBER_LIKE.match(body):
                if indent:
                    return [], f"字下げした番号の行がある: {line.strip()!r} (条件の番号は行の頭に書く)"
                return [], f"番号の行の形が違う: {line.strip()!r} (行の頭から、半角の数字、点、空白、文の順に書く)"
            if not items:
                return [], f"節の最初の行が、条件の行でない: {line.strip()!r}"
            if indent >= width:
                continue
            if indent:
                return [], (
                    f"続きの行の字下げが浅い: {line.strip()!r} ({width} 字の空白で、番号の後ろの文の頭にそろえる)"
                )
            in_list = False  # 行の頭の、条件でない行で list が終わる
        if _NUMBER_LIKE.match(body):
            return [], f"条件の list の後ろに、番号の形の行がある: {line.strip()!r} (条件は list の中に書く)"
    if not items:
        return [], "「満たす条件」の節に、番号付きの条件が無い"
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
