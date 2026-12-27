"""README の「版の約束」にある名前と、template が配る守りの値を固定する。

ここが落ちる変更は、使っている product に届く。意図した変更なら、release の説明の頭に書く。
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path
from typing import Any

import yaml
from component import isolated_git, render
from copier import run_copy, run_update

ROOT = Path(__file__).resolve().parents[2]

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
