"""test の結果 (JUnit XML) を読み、走った test が 1 件も無い run を落とす。どの stack の部品からも使う。

usage: check_junit.py <junit.xml>

走った test が 0 件なら exit 1 で終わる。test の成否は、test の道具の終了 code で見る。

skip でない testcase を数えるだけでは足りない。走っていないものを testcase に書く道具があるためである。
- pytest の --setup-only と --setup-plan は、走らせない test も書く。testsuite の件数の属性には入れない。
- node:test は、空の describe と、test の無い file も書く。終わりの comment の件数には、describe を入れない。
そこで、道具が書いた件数があれば、testcase の数と比べて小さい方を使う。無ければ testcase だけで数える。

標準 library だけで動く。macOS に付く Python 3.9 でも動く。
"""

from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter

NODE_COUNT = re.compile(r"\s*(pass|fail) (\d+)\s*")


def node_files(cases: list[ET.Element]) -> list[ET.Element]:
    """node:test が、test の無い file を表す testcase。

    名前が file の path の全体か、"/" で区切った末尾と同じで、その file の testcase がほかに無い。同じ名前を付けた test か
    空の describe が 1 つだけの file とは見分けられないので、走っていない方に数える。
    """
    per_file = Counter(case.get("file") for case in cases)
    return [
        case
        for case in cases
        if case.get("name")
        and f"/{case.get('file')}".endswith(f"/{case.get('name')}")
        and per_file[case.get("file")] == 1
        and case.find("skipped") is None
    ]


def count_ran(root: ET.Element) -> int:
    """走った test の数。"""
    # node:test の集計。test が自分で出した comment も並ぶので、最後のものを使う。
    comments = (NODE_COUNT.fullmatch(node.text or "") for node in root if node.tag is ET.Comment)
    summary = {found[1]: int(found[2]) for found in comments if found}
    if len(summary) == 2:
        cases = list(root.iter("testcase"))
        files = len(node_files(cases))
        ran = sum(case.find("skipped") is None for case in cases)
        return min(ran, sum(summary.values())) - files
    total = 0
    for parent in root.iter():
        ran = sum(case.find("skipped") is None for case in parent.findall("testcase"))
        tests, skipped = parent.get("tests"), parent.get("skipped")
        if tests is not None and skipped is not None:
            ran = min(ran, int(tests) - int(skipped))
        total += max(ran, 0)
    return total


def problem(path: str) -> str | None:
    """落とす理由を返す。走った test があれば None。"""
    try:
        parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
        root = ET.parse(path, parser).getroot()
        ran = count_ran(root)
    except (OSError, ET.ParseError, LookupError, ValueError) as error:
        # 後ろの 2 つは、XML の文字 code の宣言か、件数の属性を読めないとき。
        return f"test の結果を読めない: {error}"
    if ran > 0:
        return None
    cases = list(root.iter("testcase"))
    skipped = sum(case.find("skipped") is not None for case in cases)
    return f"走った test が無い (testcase は {len(cases)} 件、そのうち skip は {skipped} 件)"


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
