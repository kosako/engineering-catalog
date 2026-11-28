#!/usr/bin/env python3
"""engineering-catalog 自身の CI の検査 (self-check)。

確かめること:

- git で追跡している JSON の file を読めること (key の重複も不正とする)。
- workflow (`.github/workflows/*.yml`) と composite action (`action.yml`) の `uses:` が、外部の参照なら
  full SHA (40 桁) で pin され、後ろに版の comment (例: `# v7.0.1`) を持つこと。
- 見た file と `uses:` が 0 件なら失敗にする (何も見ずに通らないため)。

`uses:` は行の単位で読む。`- {uses: ...}` のような flow の形や、読めない形の行は不正として止める。
標準 library だけで動かす。repo の中で `python3 -I -B scripts/self_check.py` として走らせる。
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

USES_LINE = re.compile(
    r"^\s*(?:-\s+)?uses:\s+(?P<value>[^\s#]\S*)(?:\s+#\s*(?P<comment>.*?))?\s*$"
)
USES_TOKEN = re.compile(r"(?:^|[\s{,])[\"']?uses[\"']?\s*:")
REMOTE_REF = re.compile(
    r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+(?:/[^@\s]+)?@(?P<ref>[^@\s]+)$"
)
FULL_SHA = re.compile(r"^[0-9a-f]{40}$")
VERSION_COMMENT = re.compile(r"^v?\d+(?:\.\d+)*\S*$")
DOCKER_DIGEST = re.compile(r"^docker://[^@\s]+@sha256:[0-9a-f]{64}$")
WORKFLOW_DIR = PurePosixPath(".github/workflows")


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def uses_error(value: str, comment: str | None) -> str | None:
    """`uses:` の値と comment を見て、規則に合わなければ理由を返す。"""
    value = _unquote(value)
    if value.startswith("./"):
        return None
    if value.startswith("docker://"):
        if DOCKER_DIGEST.match(value):
            return None
        return f"docker の image は digest (sha256) で pin する: {value}"
    match = REMOTE_REF.match(value)
    if not match:
        return f"uses の参照を読めない: {value}"
    if not FULL_SHA.match(match.group("ref")):
        return f"外部の action は full SHA (40 桁) で pin する: {value}"
    if comment is None or not VERSION_COMMENT.match(comment):
        return f"pin の後ろに版の comment (例: # v1.2.3) を書く: {value}"
    return None


def scan_uses(text: str) -> tuple[list[tuple[int, str]], int]:
    """YAML の本文から `uses:` の行を探し、(行番号, 理由) の一覧と、見た `uses:` の数を返す。"""
    findings: list[tuple[int, str]] = []
    count = 0
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        match = USES_LINE.match(line)
        if match:
            count += 1
            error = uses_error(match.group("value"), match.group("comment"))
            if error:
                findings.append((number, error))
        elif USES_TOKEN.search(line):
            findings.append(
                (number, "uses の行を読めない (1 行に `uses: <参照>` の形で書く)")
            )
    return findings, count


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    keys = [key for key, _ in pairs]
    duplicated = sorted({key for key in keys if keys.count(key) > 1})
    if duplicated:
        raise ValueError(f"key が重複している: {', '.join(duplicated)}")
    return dict(pairs)


def json_error(text: str) -> str | None:
    """JSON として読めなければ理由を返す。"""
    try:
        json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    except ValueError as error:
        return f"JSON として読めない: {error}"
    return None


def classify(path: str) -> str | None:
    pure = PurePosixPath(path)
    if pure.suffix == ".json":
        return "json"
    if pure.parent == WORKFLOW_DIR and pure.suffix in (".yml", ".yaml"):
        return "yaml"
    if pure.name in ("action.yml", "action.yaml"):
        return "yaml"
    return None


def run(root: Path, paths: list[str]) -> int:
    """paths (root からの相対の path) を検査し、所見を出して exit code を返す。"""
    findings: list[tuple[str, int, str]] = []
    yaml_files = json_files = uses_count = 0
    for path in sorted(paths):
        kind = classify(path)
        if kind is None:
            continue
        try:
            text = (root / path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            findings.append((path, 1, f"file を読めない: {error}"))
            continue
        if kind == "json":
            json_files += 1
            error = json_error(text)
            if error:
                findings.append((path, 1, error))
        else:
            yaml_files += 1
            file_findings, count = scan_uses(text)
            uses_count += count
            findings.extend((path, number, message) for number, message in file_findings)

    for path, number, message in findings:
        print(f"::error file={path},line={number}::{message}")
    if yaml_files == 0 or uses_count == 0 or json_files == 0:
        print(
            "::error::検査する対象が無い"
            f" (workflow と action {yaml_files} 件、uses {uses_count} 件、JSON {json_files} 件)"
        )
        return 1
    print(
        f"self-check: workflow と action {yaml_files} 件、uses {uses_count} 件、"
        f"JSON {json_files} 件を見た。所見 {len(findings)} 件"
    )
    return 1 if findings else 0


def main(argv: list[str]) -> int:
    if argv:
        print("usage: self_check.py (引数はとらない)", file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parent.parent
    try:
        listed = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            check=True,
            capture_output=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"self-check: git の追跡している file を読めない: {error}", file=sys.stderr)
        return 2
    paths = [item.decode("utf-8") for item in listed.split(b"\0") if item]
    return run(root, paths)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
