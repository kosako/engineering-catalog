"""test の結果 (JUnit XML) を読み、走った test が 1 件も無い run を落とす。どの stack の部品からも使う。

usage: check_junit.py <junit.xml>

testcase の要素を数え、skip でないものが 0 件なら exit 1 で終わる。test の成否は、test の道具の終了 code で見る。
testsuite の件数の属性は、道具によって欠けたり、外側の testcase を含まなかったりするので、数には使わない。
走っていない testcase を書く道具が 2 つあるので、次だけは除く。

- pytest の --setup-only と --setup-plan は、走らせない test も testcase に書く。件数の属性が 0 の testsuite の中は数えない。
- node:test は、test の無い file を、file の path を名前にした testcase で書く。空の describe も testcase で書くが、
  そのときは終わりの comment の件数が 0 になる。

標準 library だけで動く。macOS に付く Python 3.9 でも動く。
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET


def is_node_file(case: ET.Element) -> bool:
    """node:test が file を表す testcase か。名前が、file の path の全体か、"/" で区切った末尾と同じになる。"""
    name = case.get("name", "")
    path = "/" + case.get("file", "")
    return case.get("classname") == "test" and bool(name) and path.endswith("/" + name)


def tests(root: ET.Element) -> list[ET.Element]:
    """走ったか、skip した testcase。"""
    if any(
        node.tag is ET.Comment and (node.text or "").strip() == "tests 0" for node in root.iter()
    ):
        return []
    empty = [suite for suite in root.iter("testsuite") if suite.get("tests") == "0"]
    planned = {case for suite in empty for case in suite.iter("testcase")}
    return [c for c in root.iter("testcase") if c not in planned and not is_node_file(c)]


def problem(path: str) -> str | None:
    """落とす理由を返す。走った test があれば None。"""
    try:
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        cases = tests(ET.parse(path, parser).getroot())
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
