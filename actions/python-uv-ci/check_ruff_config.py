"""部品 python-uv-ci が、ruff の前に走らせる確認。ruff が、共通の規則 ruff-base.toml を読む設定かを見る。

usage: check_ruff_config.py [<repo の root>]   (省くと今の directory)

ruff は、共通の規則を読んでいなくても成功で終わる。検査が弱まったまま CI が通らないように、次の 2 つを見る。

1. pyproject.toml の [tool.ruff] の extend が、ruff-base.toml を指す。
2. pyproject.toml より先に読まれる ruff.toml と .ruff.toml が無い。

共通の規則を置き換える設定 (select など)、検査から外す file、下の directory に置いた ruff の設定は見ない。これらは review で
見る。下の directory の設定は、その下で共通の規則を読まなくする。

標準 library だけで動く。tomllib を使うので、Python 3.11 以上が要る。
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path, PurePosixPath

PYPROJECT = "pyproject.toml"
BASE = "ruff-base.toml"
SHADOWING = ("ruff.toml", ".ruff.toml")


def _extend(root: Path) -> object:
    """[tool.ruff] の extend を返す。読めないか、書いていなければ None。"""
    try:
        project = tomllib.loads((root / PYPROJECT).read_text(encoding="utf-8"))
        return project["tool"]["ruff"]["extend"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def check(root: Path) -> list[tuple[str, str]]:
    """外れている設定を、(file の名前, 誤りの文) の一覧で返す。"""
    errors = [
        (
            name,
            f"{name} があると、ruff は {PYPROJECT} の設定を読まない。設定を移し、この file を消す",
        )
        for name in SHADOWING
        if (root / name).exists()
    ]
    extend = _extend(root)
    if not isinstance(extend, str) or PurePosixPath(extend) != PurePosixPath(BASE):
        errors.append((PYPROJECT, f'[tool.ruff] に extend = "{BASE}" が無い。共通の規則が効かない'))
    return errors


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        print("usage: check_ruff_config.py [<repo の root>]", file=sys.stderr)
        return 2
    errors = check(Path(argv[0]) if argv else Path("."))
    for name, message in errors:
        print(f"::error file={name}::ruff の設定: {message}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
