#!/usr/bin/env python3
"""template python-uv を当てた結果を、YAML として読んで確かめる (engineering-catalog の CI で使う)。

usage: check_rendered_python_uv.py <template を当てた directory> <部品の pin が指すべき 40 桁の SHA>

確かめることは 2 つ。
- 要求 ci.hardened-workflow と deps.update-automation の条件に当たる値 (docs/requirements/)。外れたときに、どの条件
  かが分かる。
- template が描いたそのままの出力が、決めた形と同じであること (key の集まり、job の数、step の並び)。key が 1 つ
  増えても止まるので、部品の step に if や continue-on-error を足す、Dependabot の PR の数を 0 にする、といった
  抜けも通らない。product が後から足す変更は、この確かめの対象ではない。
文字列の検索ではなく、YAML の構造と値で見る (comment に同じ文字列があっても通らない)。

PyYAML が要る。CI では `uv run --no-project --with pyyaml==6.0.2 -- python ...` で入れる。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

COMPONENT = "kosako/engineering-catalog/actions/python-uv-ci@"
FULL_SHA = re.compile(r"[0-9a-f]{40}")
# PR の番号で group を分け、PR の無い push は run ごとの group にする式 (ci.hardened-workflow の 5)。順を入れ替えると、
# PR でも run ごとの group になり、古い run を取り消せない。
CONCURRENCY_GROUP = "${{ github.workflow }}-${{ github.event.pull_request.number || github.run_id }}"
READ_ONLY = {"contents": "read"}
# template が使ってよい runner。GitHub が用意する Ubuntu の label だけを許す (self-hosted runner は、label の名前から
# は見分けられないので、許す側を決める。ci.hardened-workflow の 6)。private な repo を agent-tools #803 の手元の runner に
# 向ける式を template に入れるときは、この一覧と確かめ方も合わせて直す。
GITHUB_RUNNERS = {"ubuntu-latest", "ubuntu-24.04", "ubuntu-22.04"}
# Dependabot の schedule.interval が受け付ける値 (cron は template では使わない)。
INTERVALS = {"daily", "weekly", "monthly", "quarterly", "semiannually", "yearly"}


def _uses_ref(uses: str) -> str | None:
    """外部の uses の @ の後ろを返す。手元の action (./) は None。"""
    if uses.startswith("./"):
        return None
    return uses.rpartition("@")[2] if "@" in uses else ""


def check_ci(ci: object, head: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(ci, dict):
        return ["ci.yml: 中身が mapping でない"]
    # PyYAML は YAML 1.1 の規則で、key の on を True と読む。
    on = ci.get("on", ci.get(True))
    if not isinstance(on, dict) or "pull_request" not in on or "push" not in on:
        errors.append("ci.yml: on に pull_request と push が無い")
    if ci.get("permissions") != READ_ONLY:
        errors.append("ci.yml: permissions が contents: read だけになっていない (ci.hardened-workflow の 1)")
    concurrency = ci.get("concurrency")
    if not isinstance(concurrency, dict):
        errors.append("ci.yml: concurrency が無い (ci.hardened-workflow の 5)")
    else:
        if concurrency.get("cancel-in-progress") is not True:
            errors.append("ci.yml: concurrency の cancel-in-progress が true でない (ci.hardened-workflow の 5)")
        if concurrency.get("group") != CONCURRENCY_GROUP:
            errors.append("ci.yml: concurrency の group が決めた式と違う (PR の番号で分け、push は run ごと)")
    jobs = ci.get("jobs")
    if not isinstance(jobs, dict) or not jobs:
        return errors + ["ci.yml: jobs が無い"]
    if not isinstance(jobs.get("test"), dict):
        errors.append("ci.yml: job test が無い (check の名前が変わる)")
    # 部品は、必須の check になる job test の中で 1 回だけ呼ぶ。別の job に移ると、test が部品を動かさずに通りうる。
    components_by_job: dict[str, list[str]] = {}
    for name, job in jobs.items():
        if not isinstance(job, dict):
            errors.append(f"ci.yml: job {name} が mapping でない")
            continue
        errors.extend(_check_job(name, job))
        steps = job.get("steps")
        if isinstance(steps, list):
            components_by_job[name] = [
                s["uses"]
                for s in steps
                if isinstance(s, dict) and isinstance(s.get("uses"), str) and s["uses"].startswith(COMPONENT)
            ]
    in_test = components_by_job.get("test", [])
    elsewhere = sum(len(v) for k, v in components_by_job.items() if k != "test")
    if len(in_test) != 1 or elsewhere:
        errors.append(
            f"ci.yml: 部品 python-uv-ci を呼ぶ step が、job test の中に 1 つだけではない"
            f" (test に {len(in_test)} 個、ほかの job に {elsewhere} 個)"
        )
    elif in_test[0] != COMPONENT + head:
        errors.append(f"ci.yml: 部品の pin が template の commit を指していない: {in_test[0]}")
    return errors


def _check_job(name: str, job: dict) -> list[str]:
    """1 つの job を、ci.hardened-workflow の条件で見る。"""
    errors: list[str] = []
    if "permissions" in job and job["permissions"] != READ_ONLY:
        errors.append(f"ci.yml: job {name} の権限が contents: read を超える (ci.hardened-workflow の 1)")
    timeout = job.get("timeout-minutes")
    if isinstance(timeout, bool) or not isinstance(timeout, int) or timeout <= 0:
        errors.append(f"ci.yml: job {name} に正の timeout-minutes が無い (ci.hardened-workflow の 4)")
    runs_on = job.get("runs-on")
    if not isinstance(runs_on, str) or runs_on not in GITHUB_RUNNERS:
        errors.append(
            f"ci.yml: job {name} の runner が、GitHub が用意する Ubuntu の label でない (ci.hardened-workflow の 6)"
        )
    steps = job.get("steps")
    if not isinstance(steps, list):
        return errors + [f"ci.yml: job {name} に steps が無い"]
    uses_steps = [s for s in steps if isinstance(s, dict) and isinstance(s.get("uses"), str)]
    for step in uses_steps:
        ref = _uses_ref(step["uses"])
        if ref is not None and not FULL_SHA.fullmatch(ref):
            errors.append(f"ci.yml: job {name} の外部の action が 40 桁の SHA で pin されていない: {step['uses']}")
    checkouts = [s for s in uses_steps if s["uses"].startswith("actions/checkout@")]
    for step in checkouts:
        options = step.get("with")
        if not isinstance(options, dict) or options.get("persist-credentials") is not False:
            errors.append(f"ci.yml: job {name} の checkout が credential を残す (ci.hardened-workflow の 2)")
    if name == "test" and not checkouts:
        errors.append("ci.yml: job test に checkout の step が無い")
    return errors


def check_dependabot(config: object) -> list[str]:
    if not isinstance(config, dict):
        return ["dependabot.yml: 中身が mapping でない"]
    errors: list[str] = []
    if config.get("version") != 2:
        errors.append("dependabot.yml: version が 2 でない")
    updates = config.get("updates")
    if not isinstance(updates, list):
        return errors + ["dependabot.yml: updates が無い"]
    by_ecosystem = {u.get("package-ecosystem"): u for u in updates if isinstance(u, dict)}
    for ecosystem in ("uv", "github-actions"):
        update = by_ecosystem.get(ecosystem)
        if update is None:
            errors.append(f"dependabot.yml: {ecosystem} を見ていない (deps.update-automation の 2)")
            continue
        if update.get("directory") != "/":
            errors.append(f"dependabot.yml: {ecosystem} の directory が / でない (repo の root を見ない)")
        schedule = update.get("schedule")
        if not isinstance(schedule, dict) or schedule.get("interval") not in INTERVALS:
            errors.append(f"dependabot.yml: {ecosystem} の確かめる間隔が、Dependabot の受け付ける値でない")
        cooldown = update.get("cooldown")
        if not isinstance(cooldown, dict) or cooldown.get("default-days") != 7:
            errors.append(f"dependabot.yml: {ecosystem} の cooldown が 7 日でない (deps.update-automation の 3)")
        groups = update.get("groups")
        groups = groups if isinstance(groups, dict) else {}
        minor_and_patch = groups.get("minor-and-patch")
        if not isinstance(minor_and_patch, dict) or sorted(minor_and_patch.get("update-types") or []) != [
            "minor",
            "patch",
        ]:
            errors.append(f"dependabot.yml: {ecosystem} で minor と patch をまとめていない (deps.update-automation の 4)")
        security = groups.get("security")
        if (
            not isinstance(security, dict)
            or security.get("applies-to") != "security-updates"
            or security.get("patterns") != ["*"]
        ):
            errors.append(f"dependabot.yml: {ecosystem} で security updates をまとめていない (deps.update-automation の 4)")
    return errors


def check_answers(answers: object) -> list[str]:
    if not isinstance(answers, dict):
        return [".copier-answers.yml: 中身が mapping でない"]
    errors: list[str] = []
    if answers.get("template") != "python-uv":
        errors.append(".copier-answers.yml: template が python-uv でない")
    if not answers.get("_commit"):
        errors.append(".copier-answers.yml: _commit (当てた版) が無い")
    return errors


def _keys(mapping: dict) -> set[str]:
    # PyYAML は YAML 1.1 の規則で、key の on を True と読むので、名前に戻して比べる。
    return {"on" if key is True else str(key) for key in mapping}


def check_ci_shape(ci: object, head: str) -> list[str]:
    """template が描いたそのままの ci.yml が、決めた形と同じかを見る。"""
    if not isinstance(ci, dict):
        return []  # check_ci が知らせる
    errors: list[str] = []
    if _keys(ci) != {"name", "on", "permissions", "concurrency", "jobs"}:
        errors.append(f"ci.yml (形): top level の key が決めた形と違う: {sorted(_keys(ci))}")
    jobs = ci.get("jobs")
    if not isinstance(jobs, dict) or _keys(jobs) != {"test"}:
        return errors + ["ci.yml (形): job が test の 1 つだけでない"]
    test = jobs["test"]
    if not isinstance(test, dict) or _keys(test) != {"runs-on", "timeout-minutes", "steps"}:
        return errors + ["ci.yml (形): job test の key が決めた形と違う (if や continue-on-error などが足されている)"]
    steps = test["steps"]
    if not isinstance(steps, list) or len(steps) != 2:
        return errors + ["ci.yml (形): job test の step が、checkout と部品の 2 つでない"]
    checkout, component = steps
    if (
        not isinstance(checkout, dict)
        or _keys(checkout) != {"uses", "with"}
        or not str(checkout.get("uses", "")).startswith("actions/checkout@")
        or checkout.get("with") != {"persist-credentials": False}
    ):
        errors.append("ci.yml (形): 1 つ目の step が、credential を残さない checkout だけになっていない")
    if not isinstance(component, dict) or _keys(component) != {"uses"} or component.get("uses") != COMPONENT + head:
        errors.append("ci.yml (形): 2 つ目の step が、部品を呼ぶだけの step になっていない (if や continue-on-error を含む)")
    return errors


def check_dependabot_shape(config: object) -> list[str]:
    """template が描いたそのままの dependabot.yml が、決めた形と同じかを見る。"""
    if not isinstance(config, dict):
        return []  # check_dependabot が知らせる
    errors: list[str] = []
    if _keys(config) != {"version", "updates"}:
        errors.append(f"dependabot.yml (形): top level の key が決めた形と違う: {sorted(_keys(config))}")
    updates = config.get("updates")
    if not isinstance(updates, list) or len(updates) != 2:
        return errors + ["dependabot.yml (形): updates が uv と github-actions の 2 つでない"]
    expected = {"package-ecosystem", "directory", "schedule", "cooldown", "groups"}
    for update in updates:
        if not isinstance(update, dict) or _keys(update) != expected:
            name = update.get("package-ecosystem") if isinstance(update, dict) else "?"
            errors.append(
                f"dependabot.yml (形): {name} の key が決めた形と違う (open-pull-requests-limit や ignore などが足されている)"
            )
            continue
        if not isinstance(update["schedule"], dict) or _keys(update["schedule"]) != {"interval"}:
            errors.append(f"dependabot.yml (形): {update['package-ecosystem']} の schedule が interval だけでない")
        if not isinstance(update["cooldown"], dict) or _keys(update["cooldown"]) != {"default-days"}:
            errors.append(f"dependabot.yml (形): {update['package-ecosystem']} の cooldown が default-days だけでない")
        if not isinstance(update["groups"], dict) or _keys(update["groups"]) != {"minor-and-patch", "security"}:
            errors.append(f"dependabot.yml (形): {update['package-ecosystem']} の groups が決めた 2 つでない")
    return errors


def _load(path: Path) -> tuple[object, str | None]:
    try:
        with path.open(encoding="utf-8") as handle:
            return yaml.safe_load(handle), None
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        return None, f"{path.name}: 読めない: {error}"


def run(root: Path, head: str) -> list[str]:
    errors: list[str] = []
    checks = (
        (root / ".github/workflows/ci.yml", lambda data: check_ci(data, head) + check_ci_shape(data, head)),
        (root / ".github/dependabot.yml", lambda data: check_dependabot(data) + check_dependabot_shape(data)),
        (root / ".copier-answers.yml", check_answers),
    )
    for path, check in checks:
        data, error = _load(path)
        errors.extend([error] if error else check(data))
    ruff_base = root / "ruff-base.toml"
    if not ruff_base.is_file() or ruff_base.stat().st_size == 0:
        errors.append("ruff-base.toml が無いか空")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 2 or not FULL_SHA.fullmatch(argv[1]):
        print("usage: check_rendered_python_uv.py <directory> <40 桁の SHA>", file=sys.stderr)
        return 2
    errors = run(Path(argv[0]), argv[1])
    for error in errors:
        print(f"::error::{error}")
    if errors:
        return 1
    print("rendered: template python-uv の結果は、決めた形になっている")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
