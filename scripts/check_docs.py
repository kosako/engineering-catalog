#!/usr/bin/env python3
"""engineering-catalog の文書の検査。Markdown の見出し、番号付きの項目、link、code block は markdown-it-py で読む。

`uv run --locked -- python -I -B scripts/check_docs.py [root]` で走らせる。所見は 1 件を 1 行で、
`path:line: [検査] 何が。直し方` の形で出す。
所見が無ければ 0、あれば 1、file を読めなければ 2 で終わる。

例外の一覧は作らない。文書を直すか、下の表 (LAYERS、LIMITS) を理由とともに直す。

表の「条件」と「番号」の欄は、決まった形だけを受け付ける。文の中は、書いてある名前と番号があるかだけを見て、
並びや範囲の意味は読まない。文の良し悪しは review で見る。

「向き」は、今ある名前がそのまま書いてある所を見つける。Markdown は解釈せず、link、code、強調、code block を区別しない。
product の repo にも同じ名前がある path (names_file を見る) と、ほかの人の URL の中は数えない。
言い換えと、途中で切れた名前は見つけないので、review で見る。
"""

from __future__ import annotations

import posixpath
import re
import subprocess
import sys
from collections import Counter
from collections.abc import Iterator
from itertools import pairwise
from pathlib import Path, PurePosixPath
from typing import Any, NamedTuple
from urllib.parse import unquote

from markdown_it import MarkdownIt
from markdown_it.token import Token

# 層。文書と部品は、自分と同じか小さい番号の path だけを名指しする。"/" で終わる行は、その下の全部。
LAYERS = {
    "docs/principles.md": 1,
    "docs/requirements/": 2,
    "docs/guidelines/": 3,
    "docs/technologies/": 4,
    "docs/bundles/": 5,
    "actions/": 5,
    "templates/": 5,
    "README.md": 6,
    "AGENTS.md": 6,
    "CLAUDE.md": 6,
    "LICENSE": 6,
    "docs/README.md": 6,
    "docs/production-readiness.md": 6,
    "copier.yml": 6,
    "pyproject.toml": 6,
    "uv.lock": 6,
    "scripts/": 6,
    "tests/": 6,
    ".github/": 6,
    ".gitignore": 6,
}
# 文書の行数の上限。"/" で終わる行は、その directory の文書の全部で、名前のある行を先に使う。上げるときは、その PR に理由を書く。
LIMITS = {
    "README.md": 90,
    "AGENTS.md": 90,
    "CLAUDE.md": 1,
    "docs/README.md": 200,
    # 問いの表と、問いごとの決まりの表を、行き来しないで読めるように 1 枚に置く分だけ長い。
    "docs/production-readiness.md": 170,
    "docs/principles.md": 220,
    "docs/requirements/": 45,
    "docs/requirements/quality.type-check.md": 60,
    "docs/requirements/README.md": 140,
    "docs/guidelines/": 180,
    "docs/guidelines/design.auth-boundary.md": 210,
    "docs/guidelines/testing.writing-tests.md": 340,
    "docs/guidelines/testing.real-conditions.md": 380,
    "docs/technologies/README.md": 140,
    "docs/bundles/": 260,
    # 設定の file 4 つを、1 回で貼れる形で持つ分だけ長い。
    "docs/bundles/node-npm.md": 270,
}
PRINCIPLES = "docs/principles.md"
INDEX = "docs/README.md"
ENTRY = "docs/production-readiness.md"
REQUIREMENTS = "docs/requirements/README.md"
BOUNDARIES = "docs/guidelines/design.boundaries.md"
TECHNOLOGIES = "docs/technologies/README.md"
BUNDLES = "docs/bundles/README.md"
GUIDE_HEAD, GUIDE_ITEMS, QUESTIONS = 50, 10, 25

PARSER = MarkdownIt("commonmark").enable("table")
OUTSIDE = r"agent-tools|production レール"
# URL は、空白、括弧、引用の印、読点か句点で終わる。<> で囲んだものは > で終わる。括弧の対応は見ない。
URL = re.compile(
    r"(?<=<)[a-z][a-z0-9+.-]*://[^\s<>]+|[a-z][a-z0-9+.-]*://[^\s<>()\[\]\"'`|。、「」（）]+"
)
OWN = "://github.com/kosako/"
OWN_FILE = re.compile(
    r"https?://github\.com/kosako/engineering-catalog/(?:blob|tree)/([^/]+)/([^#?]+)[^#]*(?:#(.*))?"
)
# path に使う文字の並び。前に link の印 (「](」) があれば、それも取る。
TOKEN = re.compile(r"(\]\(<?)?(?<![A-Za-z0-9_./-])([A-Za-z0-9_.][A-Za-z0-9_./-]*)")
# 全角の英数字も番号の続きとして取り、無い番号にする。
PRINCIPLE = re.compile(r"(?<![A-Za-z0-9])DP-[A-Za-z0-9\uFF10-\uFF19\uFF21-\uFF3A\uFF41-\uFF5A]+")
COUNTER = "[つ個本件行回枚章節段番種点問年月日桁]"
QUESTION = re.compile(r"(?<![A-Za-z0-9])[A-Z]\d+(?![A-Za-z0-9])")
# 組み合わせの表の「条件」の欄。link か、link の無い ID に、番号を「、」で並べる。
CELL = re.compile(r"(?:\[(\S+)\]\(\S+\)|(\S+)) の (\d+(?:、\d+)*)")
PROPERTY = re.compile(r"性質 ((?:`[a-z]+`(?:、| と | か )?)+)|^\| *[A-Z]\d+ (`[a-z]+`) *\|")
# 「満たす条件」の節の形。見出しのすぐ下に「1. 」の形の list が 1 つ、その後に文。どちらの文も plain で見る。
CONDITIONS = re.compile(
    r"ordered_list_open0\."
    r"(?: list_item_open1\.[1-9]\d*(?: paragraph_open2 plain3)+)+"
    r"(?: paragraph_open0 plain1)*"
)
# 「今の状態」の列を持つ要求と、書いてよい値。意味は、要求の README の「書き方」にある。
STATED = re.compile(r"(?:quality|testing)\.")
STATES = ("部品が満たす", "組み合わせによる")
# 問いの数を書いた文。
EACH = re.compile(r"A の (\d+) 問と、当たる性質の (\d+) 問ずつ")
LISTED = re.compile(r"「並べる物」のある (\d+) 問では")
KIND = re.compile(r"\s+- (?:機械|test|記録|review): \S")

SUFFIXES = "md|ya?ml|json|toml|py|ts|js|db|xml"

Lines = list[tuple[int, str]]
Found = Iterator[tuple[str, int, str]]  # path、行、所見と直し方


class Finding(NamedTuple):
    path: str
    line: int
    check: str
    message: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line}: [{self.check}] {self.message}"


def layer(path: str) -> int | None:
    for prefix, number in LAYERS.items():
        if path == prefix.rstrip("/") or (prefix.endswith("/") and path.startswith(prefix)):
            return number
    return None


def names_file(token: str) -> bool:
    """文の中の文字が、この repo の path と言えるか。

    product の repo にも同じ名前がある path (root の file や directory、.github/ の下) は数えない。
    """
    if token.startswith(".github"):
        return token == ".github/workflows/self-check.yml"
    return "/" in token or token == "copier.yml"


def own_file(url: str) -> tuple[str, str, str, str] | None:
    """この repo の file を指す URL の、書いてある文字、版、path、見出し。"""
    m = OWN_FILE.fullmatch(url)
    return (url, m[1], unquote(m[2]).rstrip("/"), unquote(m[3] or "")) if m else None


def own_files(line: str) -> list[tuple[str, str, str, str]]:
    """文の中の、この repo の file を指す URL を own_file で読む。

    <> で囲んだ URL は書いてあるまま、ほかは終わりの強調と句読点を除いて読む。
    """
    urls = (
        m[0] if line[: m.start()].endswith("<") else m[0].rstrip("_*.,:;")
        for m in URL.finditer(line)
    )
    return [own for url in urls if (own := own_file(url))]


def plain(token: Token) -> bool:
    """ふつうの字と、行の中の code だけの文か。英数字、かな、漢字のどれかを 1 字は持つ。"""
    children = token.children or []
    written = "".join(c.content for c in children)
    return all(c.type in ("text", "code_inline", "softbreak") for c in children) and bool(
        re.search(r"[0-9A-Za-zぁ-ゖァ-ヺ一-鿿]", written)
    )


class Page:
    """Markdown の 1 枚を parser で読んだもの。"""

    def __init__(self, text: str) -> None:
        env: dict[str, Any] = {}
        tokens = PARSER.parse(text, env)
        # 「[x]: 先」の形の行。
        self.definitions = [r["map"][0] + 1 for r in env.get("references", {}).values()]
        hidden = ("fence", "code_block", "html_block")
        blocks = [t.map for t in tokens if t.type in hidden and t.map]
        code = {n for start, end in blocks for n in range(start + 1, end + 1)}
        # 行の番号と文。code block と HTML の中は空の行にする。
        self.lines = [(n, "" if n in code else s) for n, s in enumerate(text.splitlines(), 1)]
        # 見出しの行、段、題。引用と箇条書きの中のものは、節の始まりにしない。
        self.headings: list[tuple[int, int, str]] = []
        # 行の番号と、block の種類、深さ、書いた記号。list の項目は、番号まで。
        self.blocks = [
            (t.map[0] + 1, f"{'plain' if plain(t) else t.type}{t.level}{t.markup}{t.info}")
            for t in tokens
            if t.map
        ]
        # 番号付きの list の項目の、行の番号、項目の番号、文。list の中の list は含めない。
        self.items = [
            (item.map[0] + 1, int(item.info), text.content)
            for item, _, text in zip(tokens, tokens[1:], tokens[2:], strict=False)
            if item.type == "list_item_open" and item.level == 1 and item.info and item.map
        ]
        # 表の行。列の名前の行と、区切りの行も含める。
        tables = [t.map for t in tokens if t.type == "table_open" and t.map]
        self.rows = [n for start, end in tables for n in range(start + 1, end + 1)]
        # 画面に出る link の先、図の先、link の外の文。どれも行の番号を持つ。
        self.links: Lines = []
        self.images: Lines = []
        self.words: Lines = []
        # 段落の頭か、改行のすぐ後から始まる文。
        self.starts: Lines = []
        # GitHub が見出しに付ける anchor。
        self.anchors: set[str] = set()
        seen: Counter[str] = Counter()
        line = 0
        for before, token in pairwise([Token("", "", 0), *tokens]):
            line = token.map[0] + 1 if token.map else line
            children = token.children or []
            if before.type == "heading_open":
                if before.level == 0:
                    self.headings.append((line, int(before.tag[1:]), token.content.strip()))
                title = "".join(c.content for c in children if c.type in ("text", "code_inline"))
                slug = re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")
                self.anchors.add(f"{slug}-{seen[slug]}" if seen[slug] else slug)
                seen[slug] += 1
            linked = 0
            for last, child in pairwise([Token("softbreak", "", 0), *children]):
                line += child.type in ("softbreak", "hardbreak")
                linked += child.nesting if child.type.startswith("link_") else 0
                if child.type == "link_open":
                    self.links.append((line, str(child.attrGet("href"))))
                elif child.type == "image":
                    self.images.append((line, str(child.attrGet("src"))))
                elif child.type == "text" and not linked:
                    self.words.append((line, child.content))
                if child.type == "text" and last.type in ("softbreak", "hardbreak"):
                    self.starts.append((line, child.content))


def rows(lines: Lines) -> Iterator[tuple[int, dict[str, str]]]:
    """表の行を、列の名前から中身を引ける形で返す。全体が code の欄は、` を外す。"""
    header: list[str] = []
    for n, line in lines:
        if not line.startswith("|"):
            header = []
            continue
        cells = [
            re.sub(r"^`([^`]*)`$", r"\1", c.strip())
            for c in re.split(r"(?<!\\)\|", line.strip().removeprefix("|").removesuffix("|"))
        ]
        if not header:
            header = cells
        elif not re.fullmatch(r"[|: ]*-[|:\- ]*", line):
            # 列の足りない行は、Markdown と同じに、空の欄で埋める。
            yield n, dict(zip(header, cells + [""] * len(header), strict=False))


class Docs:
    """path から中身を引ける file の一式と、文書どうしが参照しあう名前。"""

    def __init__(self, files: dict[str, str]) -> None:
        self.files = files
        self.known = set(files) | {str(p) for f in files for p in PurePosixPath(f).parents}
        self.markdown = {f: t for f, t in files.items() if f.endswith(".md")}
        self.pages = {f: Page(t) for f, t in self.markdown.items()}
        self.requirements = self._named("docs/requirements/")
        self.guidelines = self._named("docs/guidelines/")
        self.ids = self.requirements | self.guidelines
        self.stacks = self._named("docs/bundles/")
        self.conditions = {i: self.numbered(f, "満たす条件") for i, f in self.requirements.items()}
        self.numbers = {i: {got for _, got, _ in items} for i, items in self.conditions.items()}
        # 問いの表の行と、そのうち形の合う番号。
        self.questions = [r for r in rows(self.section(ENTRY, "問い")) if "番号" in r[1]]
        numbers = (
            re.fullmatch(r"([A-Z][0-9])(?: `[a-z]+`)?", r["番号"]) for _, r in self.questions
        )
        self.asked = [m[1] if m else "" for m in numbers]
        table = rows(self.section(REQUIREMENTS, "product の性質"))
        self.properties = {name for _, row in table if (name := row.get("ID"))}
        self.kinds = "|".join(sorted({i.split(".")[0] for i in self.ids})) or "(?!)"
        # 「<要求の ID> の 1、2」か「条件 1 から 4」。後ろに数え方の字が付く数は、番号でない。
        ids = "|".join(map(re.escape, self.requirements)) or "(?!)"
        self.reference = re.compile(
            rf"(?:({ids})`?(?:\]\([^)]*\))? の ?(?:条件 ?)?|条件 )(`?\d[\d\s`、,〜～とから]*{COUNTER}?)"
        )

    def _named(self, directory: str) -> dict[str, str]:
        """directory の文書を、ID (file の名前から .md を除いたもの) から引けるようにする。"""
        found = {PurePosixPath(f).stem: f for f in self.markdown if f.startswith(directory)}
        return {i: f for i, f in found.items() if i != "README"}

    def prose(self, path: str) -> Lines:
        return self.pages[path].lines if path in self.pages else []

    def section(self, path: str, title: str) -> Lines:
        """見出し title から、同じか上の段の次の見出しの前まで。無ければ空。"""
        headings = self.pages[path].headings if path in self.pages else []
        for i, (start, level, name) in enumerate(headings):
            if name == title:
                end = next((n for n, other, _ in headings[i + 1 :] if other <= level), sys.maxsize)
                return [(n, line) for n, line in self.prose(path) if start <= n < end]
        return []

    def numbered(self, path: str, title: str) -> list[tuple[int, int, str]]:
        """見出し title の節にある、番号付きの項目の、行の番号、項目の番号、文。"""
        lines = {n for n, _ in self.section(path, title)}
        return [item for item in self.pages[path].items if item[0] in lines]

    def resolve(self, path: str, targets: Lines) -> Iterator[tuple[int, str, str, str]]:
        """この repo を指す link の、行、書いてある文字、指す path、見出し。URL は main を指すものだけ。"""
        for n, target in targets:
            if own := own_file(target):
                url, ref, to, fragment = own
                if ref == "main":
                    yield n, url, to, fragment
            elif not re.match(r"[a-z][a-z0-9+.-]*:|//", target):
                to, _, fragment = target.partition("#")
                to = posixpath.join(posixpath.dirname(path), unquote(to)) if to else path
                yield n, unquote(target), posixpath.normpath(to), unquote(fragment)

    def mentioned(self, f: str, line: str) -> set[str]:
        """f の 1 行に名前のある、この repo の path。ID は、その文書の path にする。

        Markdown としては読まない。path に使う文字の並びごとに、今ある名前と照らす。並びの端の _ は強調とみなす。
        """
        line = unquote(line)
        here = posixpath.dirname(f)
        found = {to for _, _, to, _ in own_files(line)}
        for m in TOKEN.finditer(line):
            for token in (m[2], m[2].lstrip("_").rstrip("_.")):
                if not m[1] and not token.strip("./"):
                    continue
                root, near = posixpath.normpath(token), posixpath.normpath(f"{here}/{token}")
                name = posixpath.basename(token).removesuffix(".md")
                found.add(self.ids.get(name, ""))
                # product にも同じ名前がある path は、link か、「./」か「../」で始まるときだけ数える。
                if names_file(root):
                    found.add(root)
                explicit = m[1] or token.startswith(("./", "../"))
                if explicit or (root not in self.known and ("/" in token or "." in token)):
                    found.add(near)
        return found & (self.known - {"."})

    def named(self, line: str) -> set[str]:
        """文の中に名前のある要求と指針の path。link の先に書いた名前も拾う。"""
        found = re.findall(rf"(?<![\w.-])(?:{self.kinds})\.[a-z][a-z-]*", line)
        return {self.ids[i] for i in found if i in self.ids}

    def question_numbers(self, line: str) -> set[str]:
        """文の中の、問いの表と同じ文字で始まる番号。表に無い番号も返す。"""
        letters = {i[0] for i in self.asked if i}
        return {i for i in QUESTION.findall(line) if i[0] in letters}


def check_direction(docs: Docs) -> Found:
    """内側は、外側の path、ID、問いの番号、組み合わせの名前、ほかの repo の名前を書かない。"""
    names = "|".join(map(re.escape, docs.stacks)) or "(?!)"
    stack = re.compile(rf"(?<![A-Za-z0-9-])(?:{names})(?![A-Za-z0-9])")
    # ほかの repo の道具の名前は、目次の境目の節に書いてあるものを使う。
    border = "\n".join(line for _, line in docs.section(INDEX, "agent-tools との境目"))
    tools = re.findall(r"`(personal-[a-z-]+)`", border)
    outside = re.compile("|".join([OUTSIDE, *(rf"{re.escape(t)}(?![a-z-])" for t in tools)]))
    for f, text in docs.files.items():
        own = layer(f)
        if own is None:
            yield f, 1, "層の表に無い。置き場を変えるか、scripts/check_docs.py の LAYERS に足す"
        if own is None or own == 6:
            continue
        # ほかの人の URL の中は、どの名前も数えない。
        text = URL.sub(lambda m: m[0] if OWN in m[0] else " ", text)
        for n, line in enumerate(text.splitlines(), 1):
            outer = sorted(t for t in docs.mentioned(f, line) if (layer(t) or 6) > own)
            for to in outer:
                yield f, n, f"層 {own} から層 {layer(to) or 6} の {to} を指す。消すか外側へ移す"
            if "問い" in line and (asked := docs.question_numbers(line)):
                yield f, n, f"問いの番号 {min(asked)} がある。{ENTRY} からこの文書を引く"
            if own < 5 and not outer and (m := stack.search(line)):
                yield f, n, f"組み合わせの名前 {m[0]} がある。組み合わせの文書へ移す"
            if m := outside.search(line):
                yield f, n, f"ほかの repo の名前 {m[0]} がある。{INDEX} の境目の節へ移す"


def check_links(docs: Docs) -> Found:
    """相対の link と、この repo の main を指す URL の先に、file と見出しがある。画面に出るものだけを見る。

    link は `[x](先)` の形だけを使い、脚注は使わない。先を分けて書くと、行だけを読むほかの検査が、指す文書を読めないため。
    """
    for f, text in docs.files.items():
        page = docs.pages.get(f)
        for n in page.definitions if page else []:
            yield f, n, "`[x]: 先` の形で書いている。link は `[x](先)` に直し、脚注は文の中に書く"
        for n, line in page.words if page else []:
            if "[^" in line:
                yield f, n, "脚注を使っている。文の中に書く"
        found = list(docs.resolve(f, [*page.links, *page.images])) if page else []
        for n, line in page.words if page else enumerate(text.splitlines(), 1):
            own = own_files(line)
            found += [(n, url, to, fragment) for url, ref, to, fragment in own if ref == "main"]
        for n, target, to, fragment in found:
            if to not in docs.known:
                yield f, n, f"{target} の先に file が無い。今の path に直す"
            elif fragment and to in docs.pages and fragment not in docs.pages[to].anchors:
                yield f, n, f"{target} の見出しが {to} に無い。今の見出しに直す"


def check_numbers(docs: Docs) -> Found:
    """「満たす条件」と「守ること」の番号が、1 から欠けずに並ぶ。問いの番号は重ならず、上限を超えない。"""
    groups = ((docs.requirements, "満たす条件"), (docs.guidelines, "守ること"))
    for f, title in ((f, title) for group, title in groups for f in group.values()):
        items = docs.numbered(f, title)
        if not items:
            yield f, 1, f"節「{title}」に番号付きの項目が無い。「1. 」の形で書く"
        for want, (n, got, _) in enumerate(items, 1):
            if got != want:
                yield f, n, f"「{title}」の {want} 番目が {got} になっている。1 から順に振る"
                break
        lines = {n for n, _ in docs.section(f, title)}
        for n, start in docs.pages[f].starts:
            if n in lines and re.match(r"\s*\d+ ?[.)．）](?!\d)", start):
                yield f, n, "番号で始まる行が、前の文の続きになっている。行の頭の空白を消す"
    for f in docs.requirements.values():
        page, title = docs.pages[f], "満たす条件"
        lines = {n for n, _ in docs.section(f, title)[1:]}
        shape = " ".join(kind for n, kind in page.blocks if n in lines)
        once = [level for _, level, name in page.headings if name == title] == [2]
        if not (once and CONDITIONS.fullmatch(shape)):
            yield (
                f,
                1,
                f"「{title}」が、1 つだけの「1. 」の形の list と、その後の文でない。その形に直す",
            )
    seen: set[str] = set()
    for count, ((n, _), i) in enumerate(zip(docs.questions, docs.asked, strict=True), 1):
        if not i:
            yield ENTRY, n, "問いの番号が「A1」か「B1 `data`」の形でない。その形に直す"
        elif i in seen:
            yield ENTRY, n, f"問いの番号 {i} が 2 回出る。空いている番号に替える"
        if count == QUESTIONS + 1:
            yield ENTRY, n, f"問いが {QUESTIONS} 個を超える。足すなら 1 つ外す"
        seen.add(i)


def check_names(docs: Docs) -> Found:
    """ID、条件の番号、問いの番号、考え方の番号、性質、役割が、持ち主の文書にある。"""
    headings = docs.pages[PRINCIPLES].headings if PRINCIPLES in docs.pages else []
    principles = {m[0] for _, _, title in headings if (m := re.match(r"DP-[0-9]+(?!\S)", title))}
    roles = {r.get("役割") for _, r in rows(docs.section(BOUNDARIES, "役割の表"))} | {"なし"}
    code_id = re.compile(rf"`((?:{docs.kinds})\.(?!(?:{SUFFIXES})`)[a-z][a-z-]*)`")
    for f, text in docs.markdown.items():
        for n, line in enumerate(text.splitlines(), 1):
            for m in docs.reference.finditer(line):
                # ID の無い「条件 2」は、その要求の文書の中でだけ、自分の条件を指す。
                i = m[1] or PurePosixPath(f).stem
                known = docs.numbers.get(i, set())
                for number in re.findall(rf"\d+(?!\d| *{COUNTER})", m[2]) if known else []:
                    if int(number) not in known:
                        yield f, n, f"{i} の {number} という条件は無い。要求の ID と番号に直す"
            if f == ENTRY or "問い" in line:
                for i in sorted(docs.question_numbers(line) - set(docs.asked)):
                    yield f, n, f"問い {i} が表に無い。今ある番号に直す"
            for i in set(code_id.findall(line)) - set(docs.ids):
                yield f, n, f"{i} という要求も指針も無い。今ある ID に直す"
            for dp in set(PRINCIPLE.findall(line)) - principles - {"DP-n"}:
                yield f, n, f"{dp} が {PRINCIPLES} に無い。今ある番号に、半角で直す"
            for name in {x for m in PROPERTY.finditer(line) for x in re.findall(r"`(\w+)`", m[0])}:
                if name not in docs.properties:
                    yield f, n, f"性質 {name} が {REQUIREMENTS} の表に無い。今ある ID に直す"
    for n, row in rows(docs.prose(TECHNOLOGIES)):
        for role in set(row.get("役割", "なし").split("、")) - roles:
            yield TECHNOLOGIES, n, f"役割「{role}」が {BOUNDARIES} の表に無い。表の名前に直す"


def check_values(docs: Docs) -> Found:
    """決まった値で書く欄に、持ち主の節にある値だけを書く。空の欄も落とす。"""
    written = [line.strip() for _, line in docs.section(REQUIREMENTS, "書き方")]
    for state in STATES:
        if not any(line.startswith(f"- {state}: ") for line in written):
            yield (
                REQUIREMENTS,
                1,
                f"「書き方」に、今の状態「{state}」の説明が無い。書くか STATES を直す",
            )
    for i, f in docs.requirements.items():
        # 「今の状態」の列を持つのは、組み合わせが満たす、この 2 種類だけ。
        for n, row in rows(docs.section(f, "確かめ方")) if STATED.match(i) else ():
            if (value := row.get("今の状態", "")) not in STATES:
                yield (
                    f,
                    n,
                    f"今の状態「{value}」が、{REQUIREMENTS} の「書き方」に無い。ある値に直す",
                )
    # 意味の無い値は、ある値に数えない。
    defined = rows(docs.section(TECHNOLOGIES, "推奨度"))
    grades = {row["値"] for _, row in defined if row.get("値") and row.get("意味")}
    table = list(rows(docs.section(TECHNOLOGIES, "表")))
    if not table:
        yield TECHNOLOGIES, 1, "節「表」に、技術の行が無い。見出しを「表」に戻す"
    for n, row in table:
        if (value := row.get("推奨度", "")) not in grades:
            yield TECHNOLOGIES, n, f"推奨度「{value}」が「推奨度」の表に無い。ある値に直す"


def check_counts(docs: Docs) -> Found:
    """問いの数が、「問い」の節の文に書いた数と合う。product は、文の数を頼りに答えるためである。"""
    lines = docs.section(ENTRY, "問い")
    each = [(n, m) for n, line in lines for m in EACH.finditer(line)]
    listed = [(n, m) for n, line in lines for m in LISTED.finditer(line)]
    for form, read in (
        ("A の 9 問と、当たる性質の 2 問ずつ", each),
        ("「並べる物」のある 7 問では", listed),
    ):
        if len(read) != 1:
            yield ENTRY, 1, f"「{form}」の形の文が 1 つでない。この形で、1 つだけ書く"
    found: Counter[str] = Counter()
    for (n, row), i in zip(docs.questions, docs.asked, strict=True):
        marked = re.search(r"`([a-z]+)`", row["番号"])
        common = i.startswith("A")
        # 番号の形でない行は、検査「番号」が落とす。
        if i and common == bool(marked):
            yield ENTRY, n, f"問い {i} の性質を直す。A の問いには書かず、ほかの問いには書く"
        found[""] += common
        if marked:
            found[marked[1]] += 1
    for n, m in each:
        for name in ["", *sorted(docs.properties)]:
            if found[name] != int(m[2] if name else m[1]):
                what = f"性質 {name} の問い" if name else "A の問い"
                yield ENTRY, n, f"{what}が表に {found[name]} 個ある。文の数か表を直す"
    # 同じ決まりの問いは、「E1、E2」のように 1 行にまとめてある。
    special = [
        (n, i, bool(row["並べる物"]))
        for n, row in rows(lines)
        if "並べる物" in row
        for i in row.get("問い", "").split("、")
    ]
    times = Counter(i for _, i, _ in special)
    for n, i, _ in special:
        if not i or i not in docs.asked or times[i] > 1:
            yield ENTRY, n, f"問いごとの決まりの「{i}」が、問いの表に無いか、2 回出る。1 回だけ書く"
    for n, m in listed:
        if (count := sum(there for _, _, there in special)) != int(m[1]):
            yield ENTRY, n, f"「並べる物」のある問いが {count} 個ある。文の数か表を直す"


def check_coverage(docs: Docs) -> Found:
    """要求の「確かめ方」と、共通の表に組み合わせの表を合わせたものに、条件が 1 回ずつ出る。"""
    active = {
        i: [number for _, number, text in items if not text.startswith("(外した")]
        for i, items in docs.conditions.items()
    }
    want = {(i, number) for i, numbers in active.items() for number in numbers}
    for i, f in docs.requirements.items():
        table = rows(docs.section(f, "確かめ方"))
        if [row.get("条件") for _, row in table] != [str(number) for number in active[i]]:
            yield (
                f,
                1,
                "「確かめ方」の表の条件が、「満たす条件」と合わない。1 行に 1 つずつ順に書く",
            )

    tables = {path: rows(docs.section(path, "要求をどう満たすか")) for path in docs.stacks.values()}
    tables[BUNDLES] = rows(docs.section(BUNDLES, "stack に依らない満たし方"))
    cells: dict[str, list[tuple[str, int, int]]] = {path: [] for path in tables}
    for path, table in tables.items():
        for n, row in table:
            m = CELL.fullmatch(row.get("条件", "").replace("`", ""))
            if m and (i := m[1] or m[2]) in docs.requirements:
                numbers = [int(number) for number in m[3].split("、")]
                cells[path] += [(i, number, n) for number in numbers]
                for number in sorted(docs.numbers[i].intersection(numbers).difference(active[i])):
                    yield path, n, f"{i} の {number} は外した条件である。表から消す"
            else:
                yield path, n, "条件の欄が「<要求の ID> の 1、2」の形でない。その形に直す"
    shared = cells.pop(BUNDLES)
    for path, own in cells.items():
        seen: set[tuple[str, int]] = set()
        # 共通の表の中の重なりも、組み合わせの文書の 1 行目に出す。
        everything = [(i, number, 1) for i, number, _ in shared]
        for i, number, n in [*everything, *own]:
            if (i, number) in seen:
                yield path, n, f"{i} の {number} が、{BUNDLES} と合わせて 2 回出る。1 つに減らす"
            seen.add((i, number))
        if lost := "、".join(f"{i} の {number}" for i, number in sorted(want - seen)):
            yield path, 1, f"満たし方が無い: {lost}。この文書か {BUNDLES} の表に足す"


def check_index(docs: Docs) -> Found:
    """目次から、要求と指針の全部に link がある。"""
    links = docs.pages[INDEX].links if INDEX in docs.pages else []
    index = {to for _, _, to, _ in docs.resolve(INDEX, links)}
    for f in docs.ids.values():
        if f not in index:
            yield f, 1, f"{INDEX} に link が無い。当たる観点の行に足す"


def check_asked(docs: Docs) -> Found:
    """入口の問いか、きっかけの表が、要求と指針の全部を引く。"""
    cells = [row.get("引く先", "") for _, row in docs.questions]
    cells += [row.get("開く所", "") for _, row in rows(docs.section(ENTRY, "出した後のきっかけ"))]
    asked = {f for cell in cells for f in docs.named(cell)}
    for f in docs.ids.values():
        if f not in asked:
            yield f, 1, f"{ENTRY} の問いからもきっかけからも引かれない。引く行を足すか消す"


def check_shape(docs: Docs) -> Found:
    """判断するときに読む分が指針の頭にあり、「守ること」の項目ごとに確認の種別がある。"""
    for f in docs.guidelines.values():
        head = docs.prose(f)[:GUIDE_HEAD]
        for field, value in (
            ("- 開くとき: ", r"\S"),
            ("- 考え方: ", r"DP-[0-9]+(?:、DP-[0-9]+)*$"),
        ):
            if not any(re.match(field + value, line) for _, line in head):
                yield f, 1, f"頭の {GUIDE_HEAD} 行に、決まった形の「{field}」が無い。題の下に書く"
        rules = [(n, line) for n, line in docs.section(f, "守ること") if line.strip()]
        items = docs.numbered(f, "守ること")
        if rules and rules[-1][0] > GUIDE_HEAD:
            yield f, rules[-1][0], f"「守ること」が {GUIDE_HEAD} 行目までに終わらない。例は下へ移す"
        if len(items) > GUIDE_ITEMS:
            yield f, items[GUIDE_ITEMS][0], f"「守ること」が {GUIDE_ITEMS} 個を超える。減らす"
        for (start, _, _), (end, _, _) in pairwise([*items, (sys.maxsize, 0, "")]):
            if not any(KIND.match(line) for n, line in rules if start <= n < end):
                yield f, start, "確認の種別が無い。下に「- test: 」など 4 つのどれかを書く"


def check_tables(docs: Docs) -> Found:
    """表の行が、行の頭の「|」で始まる。rows は、そうでない行を読まない。"""
    for f, page in docs.pages.items():
        for n in page.rows:
            if not page.lines[n - 1][1].startswith("|"):
                yield f, n, "表の行が、行の頭の「|」で始まらない。頭の空白を消し、「|」を書く"


def check_length(docs: Docs) -> Found:
    """文書ごとの行数の上限を超えない。"""
    for f, text in docs.markdown.items():
        count = len(text.splitlines())
        limit = LIMITS.get(f, LIMITS.get(f"{posixpath.dirname(f)}/"))
        if limit is None:
            yield f, 1, "上限の表に無い。消すか、scripts/check_docs.py の LIMITS に足す"
        elif count > limit:
            yield f, count, f"上限 {limit} 行を超える。減らすか、理由を書いて LIMITS を上げる"


CHECKS = {
    "向き": check_direction,
    "link": check_links,
    "番号": check_numbers,
    "名前": check_names,
    "値": check_values,
    "問いの数": check_counts,
    "網羅": check_coverage,
    "一覧": check_index,
    "引かれない文書": check_asked,
    "形": check_shape,
    "表": check_tables,
    "長さ": check_length,
}


def check(files: dict[str, str]) -> list[Finding]:
    docs = Docs(files)
    return sorted(Finding(f, n, k, text) for k, run in CHECKS.items() for f, n, text in run(docs))


def read(root: Path) -> dict[str, str]:
    """git が追跡する file と、まだ add していない file を読む。手元で消した file は除く。"""
    command = [
        "git",
        "-C",
        str(root),
        "ls-files",
        "-z",
        "--cached",
        "--others",
        "--exclude-standard",
    ]
    names = (
        subprocess.run(command, check=True, capture_output=True).stdout.decode("utf-8").split("\0")
    )
    files = {}
    for f in sorted(set(names)):
        if f and (root / f).is_file():
            try:
                files[f] = (root / f).read_text(encoding="utf-8")
            except UnicodeDecodeError as error:
                raise ValueError(f"{f} が UTF-8 でない ({error})") from error
    return files


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        print("usage: check_docs.py [root]", file=sys.stderr)
        return 2
    root = Path(argv[0]) if argv else Path(__file__).resolve().parent.parent
    try:
        files = read(root)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"check_docs: file を読めない: {error}", file=sys.stderr)
        return 2
    if not files:
        print(f"check_docs: 検査する file が 0 件。root を直す: {root}", file=sys.stderr)
        return 2
    findings = check(files)
    for finding in findings:
        print(finding)
    print(f"check_docs: file {len(files)} 件を見た。所見 {len(findings)} 件")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
