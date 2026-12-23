"""README の「版の約束」にある名前と、template が配る守りの値を固定する。

ここが落ちる変更は、使っている product に届く。意図した変更なら、release の説明の頭に書く。
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import tomllib
import unittest
import warnings
from pathlib import Path
from typing import Any
from unittest import mock

import yaml
from copier import run_copy, run_update
from copier.errors import DirtyLocalWarning

ROOT = Path(__file__).resolve().parents[2]

# 部品の入力と既定。
INPUTS = {
    "python-uv-ci": {"format-check": "true", "type-check": "true", "pytest-args": "-q"},
}
# template が更新の道具に見せる依存の種類。
ECOSYSTEMS = {
    "python-uv": {"uv", "github-actions"},
}
HEADINGS = {
    "docs/bundles/python-uv.md": {"型の検査を始める", "検査を見送る"},
    "docs/requirements/README.md": {"記録の file の形", "外すときの記録の置き場"},
}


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
            for line in re.findall(r"uses: kosako/engineering-catalog/.*", text):
                self.assertTrue(line.endswith(" # {{ _copier_answers._commit }}"), line)
        self.assertEqual(len(checkouts), 1, checkouts)
        self.assertRegex(checkouts.pop(), r"^actions/checkout@[0-9a-f]{40} # v[0-9.]+$")


class TemplateTest(unittest.TestCase):
    """template を、今の作業 tree から描いて見る。"""

    def setUp(self) -> None:
        # user の git の設定 (hook や署名) を、描く repo に効かせない。
        identity = {
            f"GIT_{role}_{key}": value
            for role in ("AUTHOR", "COMMITTER")
            for key, value in (("NAME", "test"), ("EMAIL", "test@example.invalid"))
        }
        patch = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, **identity})
        patch.start()
        self.addCleanup(patch.stop)
        # commit していない変更も、描いて見る。
        warnings.simplefilter("ignore", DirtyLocalWarning)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.product = Path(directory.name).resolve() / "product"

    def test_ci(self) -> None:
        for template in ECOSYSTEMS:
            with self.subTest(template=template):
                product = self.product / template
                run_copy(str(ROOT), product, {"template": template}, vcs_ref="HEAD", quiet=True)
                self.check_ci(load(product / ".github/workflows/ci.yml"), template + "-ci")
                self.check_dependabot(load(product / ".github/dependabot.yml"), template)

    def check_ci(self, ci: Any, component: str) -> None:
        # PyYAML は、key の on を真偽値の true と読む。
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
        for update in updates.values():
            self.assertEqual(update["directory"], "/")
            self.assertEqual(update["cooldown"], {"default-days": 7})
            self.assertEqual(
                update["groups"],
                {
                    "minor-and-patch": {"update-types": ["minor", "patch"]},
                    "security": {"applies-to": "security-updates", "patterns": ["*"]},
                },
            )

    def test_update_from_v0_3_0(self) -> None:
        # v0.3.0 は ci.yml を template が書く形だった。pin を先に上げ、自分の job を足した repo でも競合しない。名前を変えた
        # repo に ci.yml を作り直すこともしない。
        for name in ("ci.yml", "test.yml"):
            with self.subTest(name=name):
                self.check_update(self.product / name, name)

    def check_update(self, product: Path, name: str) -> None:
        answers = {"template": "python-uv", "type_check": False}
        run_copy(str(ROOT), product, answers, vcs_ref="v0.3.0", defaults=True, quiet=True)
        workflows = product / ".github/workflows"
        pinned, count = re.subn(
            r"(python-uv-ci)@.+",
            rf"\1@{'0' * 40} # v9.9.9",
            (workflows / "ci.yml").read_text(encoding="utf-8"),
        )
        self.assertEqual(count, 1)
        own_job = "  mine:\n    runs-on: ubuntu-24.04\n    steps:\n      - run: echo mine\n"
        (workflows / "ci.yml").rename(workflows / name)
        (workflows / name).write_text(pinned + own_job, encoding="utf-8")
        git(product, "init", "--quiet")
        git(product, "add", "--all")
        git(product, "commit", "--quiet", "--message", "adopt")

        run_update(product, vcs_ref="HEAD", defaults=True, overwrite=True, quiet=True)

        self.assertEqual([path.name for path in workflows.iterdir()], [name])
        self.assertEqual((workflows / name).read_text(encoding="utf-8"), pinned + own_job)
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
