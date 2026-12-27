"""template を描き、部品 (composite action) の run の step を、GitHub と同じ shell の options で順に走らせる。

GitHub の上では、止まった step の名前を外から読めず、同じ job で結果の artifact を 2 回残せないので、壊した見本は
これで見る。uses の step は飛ばす。
"""

from __future__ import annotations

import os
import subprocess
import tempfile
import warnings
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

import yaml
from copier import run_copy
from copier.errors import DirtyLocalWarning

ROOT = Path(__file__).resolve().parents[2]

# 見本は 1 つずつ別の directory で動くので、並べて走らせる。数は、GitHub の runner の CPU の数に合わせた。
WORKERS = 4

SHELL = ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c"]

# 部品を呼んだ版の代わり。
ACTION_REF = "0123456789abcdef0123456789abcdef01234567"

# step に渡さない環境変数。VIRTUAL_ENV はこの repo の環境を指し、token は見本の道具に要らない。
WITHHELD = ("VIRTUAL_ENV", "GH_TOKEN", "GITHUB_TOKEN")


@contextmanager
def isolated_git() -> Iterator[None]:
    """user の git の設定 (hook や署名) を、描く repo に効かせない。commit していない変更も描けるようにする。"""
    identity = {
        f"GIT_{role}_{key}": value
        for role in ("AUTHOR", "COMMITTER")
        for key, value in (("NAME", "test"), ("EMAIL", "test@example.invalid"))
    }
    with (
        mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, **identity}),
        warnings.catch_warnings(),
    ):
        warnings.simplefilter("ignore", DirtyLocalWarning)
        yield


def render(template: str, product: Path) -> None:
    """今の作業 tree の template を、product に描く。"""
    with isolated_git():
        run_copy(str(ROOT), product, {"template": template}, vcs_ref="HEAD", quiet=True)


def run_component(action: Path, project: Path, given: dict[str, str]) -> tuple[str | None, str]:
    """部品の directory と見本を受け取り、止まった step の名前とその出力を返す。最後まで通れば None と空の文字列。"""
    spec = yaml.safe_load((action / "action.yml").read_text(encoding="utf-8"))
    inputs = {name: item["default"] for name, item in spec["inputs"].items()} | given
    with tempfile.TemporaryDirectory() as temp:
        values = {f"inputs.{name}": value for name, value in inputs.items()}
        values |= {"runner.temp": temp, "github.action_ref": ACTION_REF}
        env = {k: v for k, v in os.environ.items() if k not in WITHHELD}
        env["GITHUB_ACTION_PATH"] = str(action)
        for step in spec["runs"]["steps"]:
            if "uses" in step or not wanted(step.get("if"), values):
                continue
            step_env = {name: fill(text, values) for name, text in step.get("env", {}).items()}
            done = subprocess.run(
                [*SHELL, step["run"]],
                cwd=project,
                env=env | step_env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            if done.returncode:
                return str(step["name"]), done.stdout
    return None, ""


def wanted(condition: str | None, values: dict[str, str]) -> bool:
    if condition is None:
        return True
    name, value = condition.split(" == ")
    return values[name] == value.strip("'")


def fill(text: str, values: dict[str, str]) -> str:
    for name, value in values.items():
        text = text.replace("${{ " + name + " }}", value)
    return text
