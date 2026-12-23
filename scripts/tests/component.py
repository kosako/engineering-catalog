"""部品 (composite action) の run の step を、GitHub と同じ shell の options で、見本の directory の中で順に走らせる。

GitHub の上では、止まった step の名前を外から読めず、同じ job で結果の artifact を 2 回残せないので、壊した見本は
これで見る。uses の step は飛ばす。
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path

import yaml

# 見本は 1 つずつ別の directory で動くので、並べて走らせる。数は、GitHub の runner の CPU の数に合わせた。
WORKERS = 4

SHELL = ["bash", "--noprofile", "--norc", "-e", "-o", "pipefail", "-c"]


def run_component(action: Path, project: Path, given: dict[str, str]) -> tuple[str | None, str]:
    """部品の directory と見本を受け取り、止まった step の名前とその出力を返す。最後まで通れば None と空の文字列。"""
    spec = yaml.safe_load((action / "action.yml").read_text(encoding="utf-8"))
    inputs = {name: item["default"] for name, item in spec["inputs"].items()} | given
    with tempfile.TemporaryDirectory() as temp:
        values = {f"inputs.{name}": value for name, value in inputs.items()} | {"runner.temp": temp}
        env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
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
