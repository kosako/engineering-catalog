"""部品 python-uv-ci が、mypy の前に走らせる確認。product の pyproject.toml の [tool.mypy] の、全体の設定を見る。

usage: check_mypy_config.py [<repo の root>]   (省くと今の directory)

mypy は、設定が抜けていても成功で終わることがある (型の書き漏れを見ない、library の誤りを全部消す、別の設定 file を読む、
など)。検査が弱まったまま CI が通らないように、次の 5 つを先に見て、外れていれば理由を出して exit 1 で終わる。

1. pyproject.toml より先に読まれる mypy.ini と .mypy.ini が無い。
2. mypy が uv.lock にある。
3. [tool.mypy] に files がある。
4. disallow_untyped_defs が true になっている (strict = true でもよい)。
5. 型の情報が無い library の誤りと、型の書き漏れの誤りを、全体で消していない。ignore_errors も全体で使っていない。

見ないもの: 例外 ([[tool.mypy.overrides]])、files と exclude が本体の全部を指すか、file の中の `# mypy:` の行、mypy の
debug 用の option (semantic_analysis_only など)。これらは review で見る (docs/bundles/python-uv.md)。この確認は、設定の
書き忘れと、よくある緩め方に気づくためのもので、検査を止められる書き方を全部は並べない。

値の読み方は mypy 2.4.1 に合わせている。真偽値は文字列でも書ける。一覧は "," で区切った文字列でも書ける。allow_untyped_defs
のような逆の名前も読む。同じ誤りを有効と無効の両方に書くと、有効が勝つ。

標準 library だけで動く。tomllib を使うので、Python 3.11 以上が要る。
"""

from __future__ import annotations

import os
import re
import sys
import tomllib
from pathlib import Path

PYPROJECT = "pyproject.toml"
LOCK = "uv.lock"
# mypy は、この 2 つの file を pyproject.toml より先に探し、あれば (中身が空でも) pyproject.toml の設定を読まない。
SHADOWING = ("mypy.ini", ".mypy.ini")
# 型の情報が無い library の誤りの名前と、その 2 つをまとめる名前。
IMPORT_CODES = ("import-untyped", "import-not-found")
IMPORT_PARENT = "import"
UNTYPED_DEF_CODE = "no-untyped-def"
# mypy が真偽値として読む文字列。ほかの値は、mypy が知らせて無視する。
BOOLEANS = {
    "1": True,
    "yes": True,
    "true": True,
    "on": True,
    "0": False,
    "no": False,
    "false": False,
    "off": False,
}
DOCUMENT = "docs/bundles/python-uv.md"
# 部品を呼んだ版 (commit の SHA、tag、branch)。action.yml が渡す。
REF_VARIABLE = "COMPONENT_REF"
REF = re.compile(r"[0-9A-Za-z._/-]+")


def _flag(mypy: dict[str, object], name: str) -> bool | None:
    """全体の真偽値の設定を読む。書いていなければ None。

    mypy と同じく、頭に no_ を付けた名前と、disallow_ を allow_ に替えた名前を、逆の値として読む。同じ設定を何度か
    書いてあれば、後に書いたものが勝つ。
    """
    opposites = {"no_" + name, name.removeprefix("dis")} - {name}
    result = None
    for key, written in mypy.items():
        value = BOOLEANS.get(str(written).lower())
        if value is None or (key != name and key not in opposites):
            continue
        result = value if key == name else not value
    return result


def _items(value: object) -> set[str]:
    """一覧の設定を読む。mypy と同じく、"," で区切った文字列も一覧として読む。空白だけの項目は捨てる。

    文字列でない項目が 1 つでもあれば、mypy はその設定を丸ごと無視するので、何も書いていないものとして扱う。
    """
    items = value.split(",") if isinstance(value, str) else value
    if not isinstance(items, list) or not all(isinstance(item, str) for item in items):
        return set()
    return {item.strip() for item in items} - {""}


def _is_disabled(mypy: dict[str, object], code: str, parent: str | None = None) -> bool:
    """誤りの名前 code を、全体で消しているか。mypy と同じく有効の指定が勝ち、まとめる名前 (parent) の指定も効く。"""
    enabled = _items(mypy.get("enable_error_code"))
    disabled = _items(mypy.get("disable_error_code")) - enabled
    return code not in enabled and (code in disabled or parent in disabled)


def _load(path: Path) -> dict[str, object] | None:
    """TOML の file を読む。読めなければ None。"""
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None


def _locked_names(lock: dict[str, object]) -> set[object]:
    packages = lock.get("package")
    return (
        {p.get("name") for p in packages if isinstance(p, dict)}
        if isinstance(packages, list)
        else set()
    )


def _check_section(mypy: object) -> list[str]:
    """[tool.mypy] の節の、全体の設定を見る。"""
    if not isinstance(mypy, dict):
        return ["[tool.mypy] の節が無い。files と disallow_untyped_defs を書く"]
    errors: list[str] = []
    if not _items(mypy.get("files")):
        errors.append("[tool.mypy] に files が無い。検査する本体の場所を全部書く")
    disallow = _flag(mypy, "disallow_untyped_defs")
    if disallow is None:  # 個別に書いた値は、行の順に関わらず strict に勝つ
        disallow = BOOLEANS.get(str(mypy.get("strict")).lower(), False)
    if not disallow:
        errors.append(
            "[tool.mypy] の disallow_untyped_defs が true でない。このままでは、型の書き漏れが検査から抜ける"
        )
    if (
        _flag(mypy, "ignore_missing_imports")
        or _flag(mypy, "follow_untyped_imports")
        or any(_is_disabled(mypy, code, IMPORT_PARENT) for code in IMPORT_CODES)
    ):
        errors.append(
            "[tool.mypy] に、型の情報が無い library の誤りを全体で消す設定がある。library ごとに"
            " [[tool.mypy.overrides]] で外す"
        )
    if _is_disabled(mypy, UNTYPED_DEF_CODE):
        errors.append(
            f"[tool.mypy] に、型の書き漏れの誤り ({UNTYPED_DEF_CODE}) を全体で消す設定がある。その設定を消す"
        )
    if _flag(mypy, "ignore_errors"):
        errors.append("[tool.mypy] に、誤りを全部消す設定 (ignore_errors) がある。その設定を消す")
    return errors


def check(root: Path) -> list[tuple[str, str]]:
    """外れている設定を、(file の名前, 誤りの文) の一覧で返す。"""
    errors = [
        (
            name,
            f"{name} があると、mypy は {PYPROJECT} の設定を読まない。設定を {PYPROJECT} の [tool.mypy] に移し、この file を消す",
        )
        for name in SHADOWING
        if (root / name).exists()
    ]
    lock = _load(root / LOCK)
    if lock is None:
        errors.append((LOCK, f"{LOCK} を読めない"))
    elif "mypy" not in _locked_names(lock):
        errors.append(
            (PYPROJECT, f"mypy が {LOCK} に無い。開発用の依存に入れる (uv add --dev mypy)")
        )
    project = _load(root / PYPROJECT)
    if project is None:
        errors.append((PYPROJECT, f"{PYPROJECT} を読めない"))
    else:
        tool = project.get("tool")
        section = tool.get("mypy") if isinstance(tool, dict) else None
        errors.extend((PYPROJECT, message) for message in _check_section(section))
    return errors


def guide(ref: str) -> str:
    """直し方の案内。呼ぶ側が使っている版の文書を指す。

    版が空か、英数字と . _ / - のほかの字を含むなら、main の文書を指す。
    """
    version = ref if REF.fullmatch(ref) else "main"
    return (
        f"始め方は engineering-catalog の {DOCUMENT} の「型の検査を始める」に、すぐに直せないときの見送り方は"
        f"「検査を見送る」にある: https://github.com/kosako/engineering-catalog/blob/{version}/{DOCUMENT}"
    )


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        print("usage: check_mypy_config.py [<repo の root>]", file=sys.stderr)
        return 2
    errors = check(Path(argv[0]) if argv else Path("."))
    for name, message in errors:
        print(f"::error file={name}::型の検査の設定: {message}")
    if errors:
        print(f"::error::{guide(os.environ.get(REF_VARIABLE, ''))}")
        return 1
    print("mypy の全体の設定は、決めた形になっている")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
