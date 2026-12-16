"""部品 python-uv-ci が、mypy の前に走らせる確認。product の pyproject.toml の [tool.mypy] の、全体の設定を見る。

usage: check_mypy_config.py [<repo の root>]   (省くと今の directory)

mypy は、設定が抜けていても成功で終わることがある (型の書き漏れを見ない、library の誤りを全部消す、別の設定 file を読む、
など)。検査が弱まったまま CI が通らないように、次の 5 つを先に見て、外れていれば理由を出して exit 1 で終わる。

1. pyproject.toml より先に読まれる mypy.ini と .mypy.ini が無い。
2. mypy が uv.lock にある。
3. [tool.mypy] に files がある。
4. disallow_untyped_defs が true になっている (strict = true でもよい)。
5. 型の情報が無い library の誤りと、型の書き漏れの誤りを、全体で消していない。ignore_errors も全体で使っていない。

見ないもの: 例外 ([[tool.mypy.overrides]])、files と exclude が本体の全部を指すか、file の中の `# mypy:` の行。これらは
review で見る (docs/bundles/python-uv.md)。値の読み方 (真偽値を文字列で書ける、一覧を "," で区切って書ける) は、
mypy 2.4.1 に合わせている。

標準 library だけで動く。tomllib を使うので、Python 3.11 以上が要る。
"""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

PYPROJECT = "pyproject.toml"
LOCK = "uv.lock"
# mypy は、この 2 つの file を pyproject.toml より先に探し、あれば (中身が空でも) pyproject.toml の設定を読まない。
SHADOWING = ("mypy.ini", ".mypy.ini")
# 型の情報が無い library の誤りの名前。import は、ほかの 2 つをまとめる名前。
IMPORT_CODES = {"import", "import-untyped", "import-not-found"}
UNTYPED_DEF_CODE = "no-untyped-def"
GUIDE = (
    "始め方は engineering-catalog の docs/bundles/python-uv.md の「型の検査を始める」に、すぐに直せないときの見送り方は"
    "「検査を見送る」にある: https://github.com/kosako/engineering-catalog/blob/main/docs/bundles/python-uv.md"
)


def _is_true(value: object) -> bool:
    """mypy と同じく、true のほかに、真を表す文字列と 1 も真と読む。"""
    return str(value).lower() in {"1", "yes", "true", "on"}


def _codes(value: object) -> set[str]:
    """誤りの名前の一覧を読む。mypy と同じく、"," で区切った文字列も一覧として読む。"""
    items = value.split(",") if isinstance(value, str) else value if isinstance(value, list) else []
    return {str(item).strip() for item in items}


def _load(path: Path) -> dict[str, object] | None:
    """TOML の file を読む。読めなければ None。"""
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None


def _locked_names(lock: dict[str, object]) -> set[object]:
    packages = lock.get("package")
    return {p.get("name") for p in packages if isinstance(p, dict)} if isinstance(packages, list) else set()


def _check_section(mypy: object) -> list[str]:
    """[tool.mypy] の節の、全体の設定を見る。"""
    if not isinstance(mypy, dict):
        return ["[tool.mypy] の節が無い。files と disallow_untyped_defs を書く"]
    errors: list[str] = []
    if not mypy.get("files"):
        errors.append("[tool.mypy] に files が無い。検査する本体の場所を全部書く")
    if not _is_true(mypy.get("disallow_untyped_defs", mypy.get("strict", False))):
        errors.append("[tool.mypy] の disallow_untyped_defs が true でない。このままでは、型の書き漏れが検査から抜ける")
    disabled = _codes(mypy.get("disable_error_code"))
    if _is_true(mypy.get("ignore_missing_imports")) or disabled & IMPORT_CODES:
        errors.append(
            "[tool.mypy] に、型の情報が無い library の誤りを全体で消す設定がある。library ごとに"
            " [[tool.mypy.overrides]] で外す"
        )
    if UNTYPED_DEF_CODE in disabled:
        errors.append(f"[tool.mypy] に、型の書き漏れの誤り ({UNTYPED_DEF_CODE}) を全体で消す設定がある。その設定を消す")
    if _is_true(mypy.get("ignore_errors")):
        errors.append("[tool.mypy] の ignore_errors が true で、誤りが 1 件も出ない。その設定を消す")
    return errors


def check(root: Path) -> list[tuple[str, str]]:
    """外れている設定を、(file の名前, 誤りの文) の一覧で返す。"""
    errors = [
        (name, f"{name} があると、mypy は {PYPROJECT} の設定を読まない。設定を {PYPROJECT} の [tool.mypy] に移し、この file を消す")
        for name in SHADOWING
        if (root / name).exists()
    ]
    lock = _load(root / LOCK)
    if lock is None:
        errors.append((LOCK, f"{LOCK} を読めない"))
    elif "mypy" not in _locked_names(lock):
        errors.append((PYPROJECT, f"mypy が {LOCK} に無い。開発用の依存に入れる (uv add --dev mypy)"))
    project = _load(root / PYPROJECT)
    if project is None:
        errors.append((PYPROJECT, f"{PYPROJECT} を読めない"))
    else:
        tool = project.get("tool")
        section = tool.get("mypy") if isinstance(tool, dict) else None
        errors.extend((PYPROJECT, message) for message in _check_section(section))
    return errors


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        print("usage: check_mypy_config.py [<repo の root>]", file=sys.stderr)
        return 2
    errors = check(Path(argv[0]) if argv else Path("."))
    for name, message in errors:
        print(f"::error file={name}::型の検査の設定: {message}")
    if errors:
        print(f"::error::{GUIDE}")
        return 1
    print("mypy の全体の設定は、決めた形になっている")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
