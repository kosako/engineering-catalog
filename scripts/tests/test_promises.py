"""README の「版の約束」にある名前と、template が配る守りの値を固定する。

ここが落ちる変更は、使っている product に届く。意図した変更なら、release の説明の頭に書く。
"""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
import tempfile
import tomllib
import unittest
from datetime import date
from itertools import pairwise
from pathlib import Path
from typing import Any

import yaml
from component import isolated_git, render
from copier import run_copy, run_update

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import check_docs  # noqa: E402

# 部品の入力と既定。
INPUTS = {
    "python-uv-ci": {"format-check": "true", "type-check": "true", "pytest-args": "-q"},
    "node-npm-ci": {"lint-check": "true", "format-check": "true", "type-check": "true"},
}
# 部品 node-npm-ci が、product の package.json に求める script の名前。
SCRIPTS = {"lint", "format:check", "typecheck", "test:ci"}
# template が更新の道具に見せる依存の種類。
ECOSYSTEMS = {
    "python-uv": {"uv", "github-actions"},
    "node-npm": {"npm", "github-actions"},
}
HEADINGS = {
    "docs/bundles/python-uv.md": {"型の検査を始める", "検査を見送る"},
    "docs/bundles/node-npm.md": {"型の検査を始める", "検査を見送る"},
    "docs/requirements/README.md": {"記録の file の形", "外すときの記録の置き場"},
}
# 要求の文書の節。ほかの repo の監査が、この見出しで条件を読む。
SECTIONS = ["目的", "当てはまる repo", "満たす条件", "確かめ方", "外すとき"]
# 要求の ID と、条件の数。条件は最後に足し、外すときも番号を残すので、数は減らない。
CONDITIONS = {
    "ci.hardened-workflow": 6,
    "deps.update-automation": 4,
    "quality.lint-format": 4,
    "quality.type-check": 5,
    "testing.ci-test-evidence": 5,
}
# 考え方の数。DP-1 から欠けずに並ぶ。
PRINCIPLES = 13
GUIDELINES = {
    "data.lifecycle",
    "design.auth-boundary",
    "design.boundaries",
    "design.failure-handling",
    "llm.product",
    "ops.running",
    "product.experience",
    "security.product",
    "testing.real-conditions",
    "testing.writing-tests",
}
PROPERTIES = {"data", "people", "network", "unattended", "external", "ui", "publish", "llm"}
TECHNOLOGIES = {
    "copier",
    "dependabot",
    "github-actions",
    "launchd-batch",
    "node-test",
    "obsidian",
    "pydantic",
    "pytest",
    "python",
    "sqlite",
    "telegram-bot-api",
    "typescript",
    "vitest",
}
# 記録の file の、例外 1 件の項目と型。
EXCEPTION = {
    "requirement": str,
    "condition": int,
    "decision": str,
    "reason": str,
    "review_when": date,
    "issue": int,
}
# 技術 1 件の項目。
TECHNOLOGY = {"id", "why", "alternatives", "review_when", "detail"}


def load(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def git(directory: Path, *args: str) -> str:
    command = ["git", "-C", str(directory), *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


class PromisesTest(unittest.TestCase):
    def test_components(self) -> None:
        self.assertEqual(
            {path.parent.name for path in ROOT.glob("actions/*/action.yml")}, set(INPUTS)
        )
        for component, inputs in INPUTS.items():
            with self.subTest(component=component):
                action = load(ROOT / "actions" / component / "action.yml")
                self.assertEqual({k: v["default"] for k, v in action["inputs"].items()}, inputs)
                self.assertFalse(any(spec["required"] for spec in action["inputs"].values()))
                count, keep = action["runs"]["steps"][-2:]
                self.assertTrue(keep["uses"].startswith("actions/upload-artifact@"))
                self.assertEqual(keep["if"], "always()")
                self.assertEqual(keep["with"]["name"], component + "-junit-${{ github.job }}")
                self.assertEqual(keep["with"]["retention-days"], 14)
                self.assertEqual(keep["with"]["path"], count["env"]["RESULTS"])

    def test_npm_scripts(self) -> None:
        steps = load(ROOT / "actions/node-npm-ci/action.yml")["runs"]["steps"]
        called = {
            name
            for step in steps
            for name in re.findall(r"npm run (?:--\S+ )*(\S+)", step.get("run", ""))
        }
        self.assertEqual(called, SCRIPTS)
        self.assertEqual(
            [step["name"] for step in steps if "JUNIT_FILE" in step.get("env", {})], ["Test"]
        )
        installs = [
            line for s in steps for line in s.get("run", "").splitlines() if "npm ci" in line
        ]
        self.assertEqual(len(installs), 1)
        self.assertIn("--ignore-scripts", installs[0])

    def test_template_has_to_be_chosen(self) -> None:
        question = load(ROOT / "copier.yml")["template"]
        self.assertEqual(set(question["choices"]), set(ECOSYSTEMS))
        self.assertEqual({path.name for path in (ROOT / "templates").iterdir()}, set(ECOSYSTEMS))
        self.assertNotIn("default", question)

    def test_shared_lint_rules(self) -> None:
        text = (ROOT / "templates/python-uv/ruff-base.toml").read_text(encoding="utf-8")
        rules = tomllib.loads(text)
        self.assertEqual(rules["line-length"], 100)
        self.assertEqual(rules["lint"]["select"], ["E", "F", "W", "I", "UP", "B", "SIM"])

    def test_headings(self) -> None:
        # 前の版の部品が出す誤りの文と、ほかの repo の道具が、この見出しを指す。
        for path, wanted in HEADINGS.items():
            text = (ROOT / path).read_text(encoding="utf-8")
            self.assertLessEqual(wanted, set(re.findall(r"^#+ (.+)$", text, re.M)), path)

    def test_requirement_sections(self) -> None:
        paths = [p for p in ROOT.glob("docs/requirements/*.md") if p.name != "README.md"]
        self.assertTrue(paths)
        for path in paths:
            with self.subTest(path=path.name):
                text = path.read_text(encoding="utf-8")
                self.assertEqual(re.findall(r"^## (.+)$", text, re.M), SECTIONS)

    def test_ids(self) -> None:
        # 足したら、上の一覧にも足す。消すか名前を変えると、product の記録が、別のものを指すか、何も指さなくなる。
        docs = check_docs.Docs(check_docs.read(ROOT))
        self.assertEqual({i: len(items) for i, items in docs.conditions.items()}, CONDITIONS)
        self.assertEqual(set(docs.guidelines), GUIDELINES)
        titles = [title for _, _, title in docs.pages[check_docs.PRINCIPLES].headings]
        principles = [title for title in titles if title.startswith("DP-")]
        self.assertEqual(principles, [f"DP-{n}" for n in range(1, PRINCIPLES + 1)])
        for path, title, wanted in (
            (check_docs.REQUIREMENTS, "product の性質", PROPERTIES),
            (check_docs.TECHNOLOGIES, "表", TECHNOLOGIES),
        ):
            with self.subTest(path=path):
                listed = [row["ID"] for _, row in check_docs.rows(docs.section(path, title))]
                self.assertEqual(sorted(listed), sorted(wanted))

    def test_record_file(self) -> None:
        def sample(path: str, heading: str) -> Any:
            text = (ROOT / path).read_text(encoding="utf-8")
            found = re.search(rf"^#+ {heading}$.*?^```yaml\n(.*?)^```$", text, re.M | re.S)
            assert found, heading
            return yaml.safe_load(found[1])

        exception = sample(check_docs.REQUIREMENTS, "記録の file の形")
        self.assertEqual(set(exception), {"schema_version", "exceptions"})
        self.assertEqual(len(exception["exceptions"]), 1)
        selection = sample(check_docs.TECHNOLOGIES, "選定の記録の形")
        self.assertEqual([set(i) for i in selection["selection"]["technologies"]], [TECHNOLOGY])
        self.assertEqual(selection["exceptions"], [])
        own = load(ROOT / ".github/engineering-catalog.yaml")
        for record in (exception, selection, own):
            # 型まで見る。True は 1 と等しく、[4] も項目の名前だけなら同じに見える。
            self.assertIs(type(record["schema_version"]), int)
            self.assertIs(type(record["exceptions"]), list)
            self.assertEqual(record["schema_version"], 1)
            for item in record["exceptions"]:
                # review_when は、日付でも文でもよい。YAML は日付を date と読む。
                when = type(item["review_when"])
                self.assertIn(when, (str, date))
                found = {name: type(value) for name, value in item.items()}
                self.assertEqual(found, EXCEPTION | {"review_when": when})
        for record in (selection, own):
            self.assertEqual(set(record), {"schema_version", "selection", "exceptions"})
            self.assertEqual(set(record["selection"]), {"fit", "technologies"})
            self.assertIs(type(record["selection"]["fit"]), str)
            self.assertIs(type(record["selection"]["technologies"]), list)
            for item in record["selection"]["technologies"]:
                # detail は、詳しい記録が無ければ行ごと消してよい。
                self.assertEqual(set(item) | {"detail"}, TECHNOLOGY)
                self.assertLessEqual({type(value) for value in item.values()}, {str, date})

    def test_json_has_one_value_per_key(self) -> None:
        """json は、重なった key の最後だけを残し、NaN も通す。どちらも、読む道具で値が変わる。"""

        def once(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
            self.assertEqual(len(pairs), len(dict(pairs)), [key for key, _ in pairs])
            return dict(pairs)

        listed = subprocess.check_output(["git", "ls-files", "-z", "*.json"], cwd=ROOT, text=True)
        paths = listed.split("\0")[:-1]
        self.assertIn(".github/repo-baseline.json", paths)
        for path in paths:
            with self.subTest(path=path):
                text = (ROOT / path).read_text(encoding="utf-8")
                json.loads(text, object_pairs_hook=once, parse_constant=self.fail)

    def test_required_checks_are_jobs(self) -> None:
        baseline = json.loads((ROOT / ".github/repo-baseline.json").read_text(encoding="utf-8"))
        jobs = load(ROOT / ".github/workflows/self-check.yml")["jobs"]
        self.assertEqual(set(baseline["required_checks"]), set(jobs))

    def test_uv_version_is_the_same_everywhere(self) -> None:
        # setup-uv の version は Dependabot が上げないので、片方だけの上げ忘れをここで止める。
        files = [ROOT / ".github/workflows/self-check.yml", *ROOT.glob("actions/*/action.yml")]
        texts = [path.read_text(encoding="utf-8") for path in files]
        found = [
            v for t in texts for v in re.findall(r'setup-uv@.*\n +with:\n +version: "(.+)"', t)
        ]
        self.assertEqual(len(found), sum(text.count("setup-uv@") for text in texts))
        self.assertEqual(len(set(found)), 1, found)

    def test_template_pins(self) -> None:
        # template の file は .jinja なので、Dependabot が上げない。checkout の pin の上げ忘れと、版の comment の抜けを止める。
        templates = list(ROOT.glob("templates/*/.github/workflows/ci.yml.jinja"))
        self.assertEqual(len(templates), len(ECOSYSTEMS))
        checkouts = set()
        for path in [ROOT / ".github/workflows/self-check.yml", *templates]:
            text = path.read_text(encoding="utf-8")
            checkouts |= set(re.findall(r"actions/checkout@.*", text))
            if path in templates:
                name = path.relative_to(ROOT / "templates").parts[0]
                pin = "@{{ _copier_conf.vcs_ref_hash }} # {{ _copier_answers._commit }}"
                self.assertEqual(
                    re.findall(r"uses: kosako/(.*)", text),
                    [f"engineering-catalog/actions/{name}-ci{pin}"],
                )
        self.assertEqual(len(checkouts), 1, checkouts)
        self.assertRegex(checkouts.pop(), r"^actions/checkout@[0-9a-f]{40} # v[0-9.]+$")

    def test_template_actions_are_not_grouped(self) -> None:
        # template にもある外部の action を上げる Dependabot の PR は、上の test で必ず落ちる。まとまりに入れると、ほかの更新も止まる。
        uses: set[str] = set()
        for path in ROOT.glob("templates/*/.github/workflows/ci.yml.jinja"):
            uses |= set(re.findall(r"uses: ([^@\s]+)@", path.read_text(encoding="utf-8")))
        shared = sorted(name for name in uses if not name.startswith("kosako/"))
        self.assertEqual(shared, ["actions/checkout"])
        updates = load(ROOT / ".github/dependabot.yml")["updates"]
        (actions,) = (u for u in updates if u["package-ecosystem"] == "github-actions")
        self.assertEqual(set(actions["groups"]), {"minor-and-patch", "security"})
        for name, group in actions["groups"].items():
            with self.subTest(group=name):
                self.assertEqual(group["exclude-patterns"], shared)

    def test_bundles_share_their_names(self) -> None:
        # 文書、部品、template、見本が同じ名前を使い、入口の 3 つの文書から着ける。
        names = set(ECOSYSTEMS)
        documents = {path.stem for path in ROOT.glob("docs/bundles/*.md")} - {"README"}
        self.assertEqual(documents, names)
        self.assertEqual({component.removesuffix("-ci") for component in INPUTS}, names)
        # 見本の directory には、組み合わせでないもの (junit、zizmor) もある。
        self.assertLessEqual(names, {path.name for path in ROOT.glob("tests/fixtures/*")})
        docs = check_docs.Docs(check_docs.read(ROOT))
        for path in ("README.md", check_docs.INDEX, check_docs.BUNDLES):
            links = {to for _, _, to, _ in docs.resolve(path, docs.pages[path].links)}
            with self.subTest(path=path):
                self.assertLessEqual({f"docs/bundles/{name}.md" for name in names}, links)

    def test_commands_name_one_version(self) -> None:
        # 文書の command の版は Dependabot が上げない。直し忘れると、始めた product に古い template が入る。
        def number(version: str) -> tuple[int, ...]:
            return tuple(int(part) for part in version.removeprefix("v").split("."))

        texts = [path.read_text(encoding="utf-8") for path in ROOT.glob("docs/bundles/*.md")]
        tokens = [token for text in texts for token in check_docs.PARSER.parse(text)]
        blocks = [token.content for token in tokens if token.type in ("fence", "code_block")]
        lines = [line for block in blocks for line in block.splitlines() if "copier" in line]
        found = set()
        for args in (shlex.split(line, comments=True) for line in lines):
            if not {"copy", "update"} & set(args):
                continue
            # 版の無い command と、2 つ書いた command を、数えずに通さない。
            copier = [arg.partition("==")[2] for arg in args if arg.startswith("copier==")]
            ref = [value for name, value in pairwise(args) if name == "--vcs-ref"]
            self.assertEqual((len(copier), len(ref)), (1, 1), args)
            found.add((copier[0], ref[0]))
        self.assertEqual(len(found), 1, found)
        ((copier_version, version),) = found
        tags = git(ROOT, "tag", "--list", "v*").split()
        self.assertTrue(tags, "版の tag が無い。git fetch --tags で取る")
        self.assertGreaterEqual(number(version), max(map(number, tags)))
        oldest = load(ROOT / "copier.yml")["_min_copier_version"]
        self.assertGreaterEqual(number(copier_version), number(oldest))


class TemplateTest(unittest.TestCase):
    """template を、今の作業 tree から描いて見る。"""

    def setUp(self) -> None:
        self.enterContext(isolated_git())
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.product = Path(directory.name).resolve() / "product"

    def test_ci(self) -> None:
        for template in ECOSYSTEMS:
            with self.subTest(template=template):
                product = self.product / template
                render(template, product)
                self.check_ci(product / ".github/workflows/ci.yml", template + "-ci")
                self.check_dependabot(load(product / ".github/dependabot.yml"), template)
                self.check_answers(load(product / ".copier-answers.yml"), template)

    def check_ci(self, path: Path, component: str) -> None:
        ci = load(path)
        # PyYAML は、key の on を真偽値の true と読む。
        self.assertIn("\non:\n", path.read_text(encoding="utf-8"))
        # 組み合わせの文書の「自分の CI の隣に置く」の sed が、この行を書いてあるまま探して置き換える。
        self.assertIn("\nname: CI\n", path.read_text(encoding="utf-8"))
        self.assertEqual(ci[True], {"pull_request": None, "push": {"branches": ["main"]}})
        self.assertEqual(ci["permissions"], {"contents": "read"})
        self.assertEqual(
            ci["concurrency"],
            {
                "group": "${{ github.workflow }}-"
                "${{ github.event.pull_request.number || github.run_id }}",
                "cancel-in-progress": True,
            },
        )
        self.assertEqual(set(ci["jobs"]), {"test"})
        job = ci["jobs"]["test"]
        self.assertEqual(set(job), {"runs-on", "timeout-minutes", "steps"})
        self.assertEqual(job["runs-on"], "ubuntu-24.04")
        self.assertEqual(job["timeout-minutes"], 15)
        checkout, call = job["steps"]
        for step in (checkout, call):
            self.assertEqual(set(step), {"uses", "with"})
        self.assertRegex(checkout["uses"], r"^actions/checkout@[0-9a-f]{40}$")
        self.assertEqual(checkout["with"], {"persist-credentials": False})
        self.assertRegex(
            call["uses"], rf"^kosako/engineering-catalog/actions/{component}@[0-9a-f]{{40}}$"
        )
        checks = {name: "true" for name in INPUTS[component] if name.endswith("-check")}
        self.assertEqual(call["with"], checks)

    def check_dependabot(self, config: Any, template: str) -> None:
        self.assertEqual(config["version"], 2)
        updates = {update["package-ecosystem"]: update for update in config["updates"]}
        self.assertEqual(set(updates), ECOSYSTEMS[template])
        self.assertEqual(len(updates), len(config["updates"]))
        for update in updates.values():
            # 知らない key は、更新を止める設定かもしれないので許さない。
            keys = {"package-ecosystem", "directory", "schedule", "cooldown", "groups"}
            self.assertEqual(set(update), keys)
            self.assertEqual(update["directory"], "/")
            self.assertIn(update["schedule"]["interval"], {"weekly", "monthly"})
            self.assertEqual(update["cooldown"], {"default-days": 7})
            self.assertEqual(
                update["groups"],
                {
                    "minor-and-patch": {"update-types": ["minor", "patch"]},
                    "security": {"applies-to": "security-updates", "patterns": ["*"]},
                },
            )

    def check_answers(self, answers: Any, template: str) -> None:
        self.assertEqual(answers["template"], template)
        self.assertTrue(answers["_commit"])

    def test_update_from_v0_3_0(self) -> None:
        # v0.3.0 は ci.yml を template が書く形だった。何も変えていない repo でも、ci.yml を消さない。pin を先に上げ、自分の
        # job を足した repo でも競合しない。名前を変えた repo に、ci.yml を作り直すこともしない。
        own_job = "  mine:\n    runs-on: ubuntu-24.04\n    steps:\n      - run: echo mine\n"
        for name, own in (("ci.yml", ""), ("ci.yml", own_job), ("test.yml", own_job)):
            with self.subTest(name=name, own=own):
                self.check_update(self.product / f"{len(own)}-{name}", name, own)

    def check_update(self, product: Path, name: str, own: str) -> None:
        answers = {"template": "python-uv", "type_check": False}
        run_copy(str(ROOT), product, answers, vcs_ref="v0.3.0", defaults=True, quiet=True)
        workflows = product / ".github/workflows"
        before = (workflows / "ci.yml").read_text(encoding="utf-8")
        if own:
            before, count = re.subn(r"(python-uv-ci)@.+", rf"\1@{'0' * 40} # v9.9.9", before)
            self.assertEqual(count, 1)
        (workflows / "ci.yml").rename(workflows / name)
        (workflows / name).write_text(before + own, encoding="utf-8")
        git(product, "init", "--quiet")
        git(product, "add", "--all")
        git(product, "commit", "--quiet", "--message", "adopt")

        run_update(product, vcs_ref="HEAD", defaults=True, overwrite=True, quiet=True)

        self.assertEqual([path.name for path in workflows.iterdir()], [name])
        self.assertEqual((workflows / name).read_text(encoding="utf-8"), before + own)
        answers = load(product / ".copier-answers.yml")
        self.check_answers(answers, "python-uv")
        self.assertNotEqual(answers["_commit"], "v0.3.0")
        changed = {line[3:] for line in git(product, "status", "--porcelain").splitlines()}
        self.assertLessEqual(
            changed, {".copier-answers.yml", ".github/dependabot.yml", "ruff-base.toml"}
        )
        self.assertNotIn("<<<<<<<", "".join((product / name).read_text() for name in changed))

    def test_copy_keeps_the_workflow_of_the_product(self) -> None:
        path = self.product / ".github/workflows/ci.yml"
        path.parent.mkdir(parents=True)
        path.write_text("name: mine\n", encoding="utf-8")
        answers = {"template": "python-uv"}
        run_copy(str(ROOT), self.product, answers, vcs_ref="HEAD", overwrite=True, quiet=True)
        self.assertEqual(path.read_text(encoding="utf-8"), "name: mine\n")
        self.assertTrue((self.product / "ruff-base.toml").exists())


if __name__ == "__main__":
    unittest.main()
