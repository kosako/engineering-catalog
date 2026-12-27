"""部品 node-npm-ci を見本に当て、わざと壊した見本が、決めた step で止まることを見る。

見本の devEngines.runtime に合う Node.js が PATH に要る。
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import yaml
from component import ROOT, SHELL, WORKERS, render, run_component

ACTION = ROOT / "actions/node-npm-ci"
FIXTURE = ROOT / "tests/fixtures/node-npm"
DOCUMENT = ROOT / "docs/bundles/node-npm.md"

TEST = "test/sample.test.ts"
UNUSED = {"src/unused.ts": "const unused = 1;\n\nexport {};\n"}
# 型を使う規則は、別の package が動かす。その package が抜けても気づけるように、別に見る。
FLOATING = {"src/floating.ts": "async function run(): Promise<void> {}\n\nrun();\n"}
MISFORMATTED = {"src/extra.ts": "export const value = 'a'\n"}
MISTYPED = {"src/extra.ts": 'export const value: number = "a";\n'}
FAILED = 'import { test } from "node:test";\n\ntest("落ちる", () => {\n  throw new Error();\n});\n'
SKIPPED = 'import { test } from "node:test";\n\ntest("飛ばす", { skip: true }, () => {});\n'
EMPTY_DESCRIBE = 'import { describe } from "node:test";\n\ndescribe("空", () => {});\n'
# file の指定が 1 つも当たらない。node:test は成功で終わる。
NO_MATCH = (
    'node --test --test-reporter=junit --test-reporter-destination="$JUNIT_FILE" "none/*.test.ts"'
)
# product の .npmrc が、開発用の依存を外し、無い script を合格にする。
LOOSE_NPMRC = {".npmrc": "omit=dev\nif-present=true\n"}
NO_CHECKS = {"lint-check": "false", "format-check": "false", "type-check": "false"}


def package(**changes: Any) -> dict[str, str]:
    """見本の package.json の、一番上の key を替えたもの。None は消す。"""
    before = json.loads((FIXTURE / "package.json").read_text(encoding="utf-8"))
    after = {key: value for key, value in (before | changes).items() if value is not None}
    return {"package.json": json.dumps(after, indent=2) + "\n"}


def scripts(**changes: str | None) -> dict[str, str]:
    """script を替えたもの。名前の ":" は "_" で書く。"""
    before = json.loads((FIXTURE / "package.json").read_text(encoding="utf-8"))["scripts"]
    after = before | {name.replace("_", ":"): text for name, text in changes.items()}
    return package(scripts={name: text for name, text in after.items() if text is not None})


def block(heading: str) -> str:
    """文書の、見出しのすぐ下の block。間に別の見出しがあるか、sh でなければ落ちる。"""
    text = DOCUMENT.read_text(encoding="utf-8")
    words = r"(?:(?!#|```).*\n)*"
    found = re.search(
        rf"^#+ {re.escape(heading)}\n{words}```sh\n((?:(?!```).*\n)*)```$", text, re.M
    )
    assert found, heading
    return found[1]


class DocumentTest(unittest.TestCase):
    """文書の command が書く設定は、CI が通している見本と同じ。"""

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        self.project = self.home / "project"
        self.project.mkdir()
        self.expected = json.loads((FIXTURE / "package.json").read_text(encoding="utf-8"))

    def run_script(self, script: str) -> Any:
        """空の project で走らせ、書かれた package.json を返す。user の npm の設定と環境変数は渡さない。"""
        given = {"PATH": os.environ["PATH"], "HOME": str(self.home)}
        subprocess.run([*SHELL, script], cwd=self.project, env=given, check=True)
        return json.loads((self.project / "package.json").read_text(encoding="utf-8"))

    def test_start(self) -> None:
        # template と依存は network から入れるので、その 2 つの行の間だけを走らせる。true は、前の行の「&&」を受ける。
        _, _, rest = block("始める").partition(" gh:kosako/engineering-catalog . &&\n")
        script, install, _ = rest.partition("\nnpm install ")
        self.assertTrue(install)
        written = self.run_script(f"name=demo-app\n{script}\ntrue")
        del self.expected["devDependencies"]
        self.assertEqual(written, self.expected | {"name": "demo-app"})
        names = {str(p.relative_to(self.project)) for p in self.project.rglob("*") if p.is_file()}
        # lock は、依存を入れる行が作る。
        listed = subprocess.check_output(["git", "ls-files"], cwd=FIXTURE, text=True).split()
        self.assertEqual(names, set(listed) - {"package-lock.json"})
        for name in names - {"package.json"}:
            with self.subTest(name=name):
                self.assertEqual((self.project / name).read_bytes(), (FIXTURE / name).read_bytes())

    def test_adopt(self) -> None:
        (self.project / "package.json").write_text("{}\n", encoding="utf-8")
        written = self.run_script(block("3. script と Node の版を書く"))
        self.assertEqual(set(written["scripts"]), {"lint", "format:check", "typecheck", "test:ci"})
        self.assertLessEqual(written["scripts"].items(), self.expected["scripts"].items())
        self.assertEqual(written["devEngines"], self.expected["devEngines"])


class ComponentTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.rendered = Path(directory.name) / "product"
        render("node-npm", self.rendered)

    def run_with(self, files: dict[str, str], given: dict[str, str]) -> tuple[str | None, str]:
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            shutil.copytree(self.rendered, project, dirs_exist_ok=True)
            shutil.copytree(
                FIXTURE, project, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node_modules")
            )
            for name, text in files.items():
                (project / name).write_text(text, encoding="utf-8")
            return run_component(ACTION, project, given)

    def test_where_it_stops(self) -> None:
        other_runtime = package(devEngines={"runtime": {"name": "bun", "version": ">=1"}})
        out_of_range = package(devEngines={"runtime": {"name": "node", "version": "<1"}})
        other_version = package(devDependencies={"prettier": "3.0.0"})
        cases: list[tuple[str | None, dict[str, str], dict[str, str]]] = [
            (None, {}, {}),
            (None, LOOSE_NPMRC, {}),
            ("Check inputs", {}, {"lint-check": "yes"}),
            ("Check inputs", {}, {"format-check": "yes"}),
            ("Check inputs", {}, {"type-check": ""}),
            ("Check the Node.js version range", package(devEngines=None), {}),
            ("Check the Node.js version range", other_runtime, {}),
            ("Install dependencies", out_of_range, {}),
            ("Install dependencies", other_version, {}),
            ("Lint", LOOSE_NPMRC | scripts(lint=None), {}),
            ("Lint", UNUSED, {}),
            ("Lint", FLOATING, {}),
            ("Format check", LOOSE_NPMRC | scripts(format_check=None), {}),
            ("Format check", MISFORMATTED, {}),
            ("Type check", LOOSE_NPMRC | scripts(typecheck=None), {}),
            ("Type check", MISTYPED, {}),
            ("Test", LOOSE_NPMRC | scripts(test_ci=None), {}),
            ("Test", {TEST: FAILED}, {}),
            ("Check that tests ran", scripts(test_ci=NO_MATCH), {}),
            ("Check that tests ran", {TEST: SKIPPED}, {}),
            ("Check that tests ran", {TEST: EMPTY_DESCRIBE}, {}),
            ("Check that tests ran", scripts(test_ci="node --test"), {}),
            # 2 つを見送っても、残りの検査は止まらない。
            ("Lint", UNUSED, NO_CHECKS | {"lint-check": "true"}),
            ("Format check", MISFORMATTED, NO_CHECKS | {"format-check": "true"}),
            ("Type check", MISTYPED, NO_CHECKS | {"type-check": "true"}),
            (None, UNUSED | MISFORMATTED | MISTYPED, NO_CHECKS),
        ]
        with ThreadPoolExecutor(WORKERS) as pool:
            results = pool.map(lambda case: self.run_with(case[1], case[2]), cases)
            for (step, files, given), (stopped, output) in zip(cases, results, strict=True):
                with self.subTest(step=step, files=files, given=given):
                    self.assertEqual(stopped, step, output)

    def test_expressions_stay_out_of_the_scripts(self) -> None:
        action = yaml.safe_load((ACTION / "action.yml").read_text(encoding="utf-8"))
        for step in action["runs"]["steps"]:
            self.assertNotIn("${{", step.get("run", ""))


if __name__ == "__main__":
    unittest.main()
