"""test の結果 (JUnit XML) を読み、走った test が 1 件も無い run を落とす。どの stack の部品からも使う。

usage: check_junit.py <junit.xml>

testcase の要素を数え、skip でないものが 0 件なら exit 1 で終わる。testsuite の件数の属性は、道具によって欠けたり、
外側の testcase を含まなかったりするので使わない。test の成否は、test の道具の終了 code で見る。

node:test は、test の無い file を、file の path を名前にした testcase 1 つで書く。これは数えない。空の describe だけの
file は、test が 1 件ある形と見分けられず、合格になる。

標準 library だけで動く。macOS に付く Python 3.9 でも動く。
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET


def is_file(case: ET.Element) -> bool:
    """名前が、file の path の全体か、"/" で区切った末尾と同じか。"""
    name = case.get("name", "")
    return bool(name) and ("/" + case.get("file", "")).endswith("/" + name)


def problem(path: str) -> str | None:
    """落とす理由を返す。走った test があれば None。"""
    try:
        cases = [case for case in ET.parse(path).iter("testcase") if not is_file(case)]
    except (OSError, ET.ParseError, LookupError, ValueError) as error:
        # 後ろの 2 つは、XML の文字 code の宣言を読めないとき。
        return f"test の結果を読めない: {error}"
    if not cases:
        return "test が 0 件"
    if all(case.find("skipped") is not None for case in cases):
        return f"走った test が無い ({len(cases)} 件が全部 skip)"
    return None


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: check_junit.py <junit.xml>", file=sys.stderr)
        return 2
    error = problem(argv[0])
    if error:
        print(f"::error::{error}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
