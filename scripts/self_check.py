#!/usr/bin/env python3
"""engineering-catalog 自身の CI の検査 (self-check)。

確かめること:

- git で追跡している JSON の file を、厳しい JSON として読めること。key の重複と、JSON の仕様に無い
  `NaN`・`Infinity`・`-Infinity` も不正とする。
- 見た JSON の file が 0 件なら失敗にする (何も見ずに通らないため)。

標準 library だけで動かす。repo の中で `python3 -I -B scripts/self_check.py` として走らせる。
"""

from __future__ import annotations

import json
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
    return run(root, paths)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
