#!/usr/bin/env python3
"""template python-uv を当てた結果を、YAML として読んで確かめる (engineering-catalog の CI で使う)。

usage: check_rendered_python_uv.py <template を当てた directory> <部品の pin が指すべき 40 桁の SHA> \
           <format_check: true|false> <type_check: true|false>

3 つ目と 4 つ目の引数は、質問 format_check と type_check の答えとして当てた値。.copier-answers.yml の答えがこれと同じかを
見て、ci.yml の期待値もこの値で選ぶ (答えだけから選ぶと、質問の既定が誤って変わっても気づけないため)。

確かめることは 2 つ。
- 要求 ci.hardened-workflow と deps.update-automation の条件に当たる値 (docs/requirements/)。外れたときに、どの条件
  かが分かる。
- template が描いたそのままの ci.yml と dependabot.yml が、決めた中身 (この file の期待値) と丸ごと同じであること。
  key が 1 つ増えても、値が 1 つ変わっても止まる。template を変えるときは、期待値も同じ PR で直す。product が後から
  足す変更は、この確かめの対象ではない。
文字列の検索ではなく、YAML の構造と値で見る (comment に同じ文字列があっても通らない)。例外は、部品の pin の行の
まわりで、目印の comment の行と file の末尾 (空行や改行) は YAML では読めないので、file の行として見る (check_pin_neighbors)。

PyYAML が要る。CI では `uv run --no-project --with pyyaml==6.0.2 -- python ...` で入れる。
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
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
# 部品の pin の行のすぐ上と下に置く目印の行。版をまたいで変えない。pin の行のすぐ隣の行が変わると、Dependabot が先に
# pin を上げた repo で、copier update が pin の行と競合する (Copier 9.19.1 で確かめた)。
PIN_ABOVE = "      # ---- engineering-catalog の部品 (この step は template が書く) ----"
PIN_BELOW = "        # ---- 入力は Copier の質問の答えから template が書く ----"
# 部品の step の最後 (入力があればその後) に置く目印の行。版をまたいで変えない。この行が無いか変わると、すぐ下に自分の
# job を足した repo で、見送りの答えを変えるたびに copier update が競合する (同じく確かめた)。
STEP_END = "      # ---- 部品の step はここまで。この repo の step と job は、この行より下に足す ----"
# Dependabot の schedule.interval が受け付ける値 (cron は template では使わない)。
INTERVALS = {"daily", "weekly", "monthly", "quarterly", "semiannually", "yearly"}


@dataclass(frozen=True)
class Answers:
    """template を当てたときの、検査を走らせるかの質問の答え。"""

    format_check: bool
    type_check: bool

    def component_inputs(self) -> dict[str, str]:
        """見送る検査について、部品の step に書く入力 (どちらも走らせるなら空)。"""
        answers = {"format-check": self.format_check, "type-check": self.type_check}
        return {name: "false" for name, runs in answers.items() if not runs}


def _uses_ref(uses: str) -> str | None:
    """外部の uses の @ の後ろを返す。手元の action (./) は None。"""
    if uses.startswith("./"):
        return None
    return uses.rpartition("@")[2] if "@" in uses else ""


def check_ci(ci: object, head: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(ci, dict):
        return ["ci.yml: 中身が mapping でない"]
    on = ci.get("on")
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


def expected_after_pin(answers: Answers) -> list[str]:
    """部品の pin の行の後ろから file の末尾までの、決めた行 (最後の空の要素は、末尾の改行 1 つを表す)。"""
    inputs = [f'          {name}: "{value}"' for name, value in answers.component_inputs().items()]
    return [PIN_BELOW, *(["        with:", *inputs] if inputs else []), STEP_END, ""]


def check_pin_neighbors(text: str, answers: Answers) -> list[str]:
    """部品の pin の行のすぐ上が目印の行か、pin の行の後ろから file の末尾までが決めた行と同じかを見る。

    pin の行の後ろには、目印の行、答えで書く入力の行、step の最後の目印の行だけがあり、file は改行 1 つで終わる。余分な
    空行や末尾の改行の欠けも、ここで止まる。
    """
    lines = text.split("\n")
    found = [i for i, line in enumerate(lines) if COMPONENT in line and not line.lstrip().startswith("#")]
    if len(found) != 1:
        return [f"ci.yml: 部品の pin の行が 1 つではない ({len(found)} 個)"]
    i = found[0]
    errors: list[str] = []
    if i == 0 or lines[i - 1] != PIN_ABOVE:
        errors.append("ci.yml: 部品の pin の行のすぐ上が、決めた目印の行でない (版をまたいで変えない行)")
    after = lines[i + 1 :]
    expected = expected_after_pin(answers)
    if after != expected:
        errors.append(
            "ci.yml: 部品の pin の行から file の末尾までが、決めた行と違う"
            f" (目印の行、入力の行、step の最後の目印の行、末尾の改行 1 つ。今の行: {after!r}、決めた行: {expected!r})"
        )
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


def check_answers(recorded: object, answers: Answers) -> list[str]:
    if not isinstance(recorded, dict):
        return [".copier-answers.yml: 中身が mapping でない"]
    errors: list[str] = []
    if recorded.get("template") != "python-uv":
        errors.append(".copier-answers.yml: template が python-uv でない")
    if not recorded.get("_commit"):
        errors.append(".copier-answers.yml: _commit (当てた版) が無い")
    for name, given in (("format_check", answers.format_check), ("type_check", answers.type_check)):
        if recorded.get(name) is not given:
            errors.append(
                f".copier-answers.yml: {name} が当てた答え ({str(given).lower()}) と違う: {recorded.get(name)!r}"
            )
    return errors


# template が描くそのままの中身 (期待値)。template を変えるときは、ここも同じ PR で直す。そこで変更が意図したものかを
# review で見る。checkout の pin は template に書いてあり、Dependabot が上げない (.jinja の file のため) ので、template の
# pin を手で上げるときは、ここも直す。
CHECKOUT = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"
_GROUPS = {
    "minor-and-patch": {"update-types": ["minor", "patch"]},
    "security": {"applies-to": "security-updates", "patterns": ["*"]},
}
EXPECTED_DEPENDABOT = {
    "version": 2,
    "updates": [
        {
            "package-ecosystem": "uv",
            "directory": "/",
            "schedule": {"interval": "weekly"},
            "cooldown": {"default-days": 7},
            "groups": _GROUPS,
        },
        {
            "package-ecosystem": "github-actions",
            "directory": "/",
            "schedule": {"interval": "monthly"},
            "cooldown": {"default-days": 7},
            "groups": _GROUPS,
        },
    ],
}


def expected_ci(head: str, answers: Answers) -> dict:
    # 検査を見送るときだけ、部品の step に入力を書く (質問 format_check か type_check の答えが false)。
    component: dict = {"uses": COMPONENT + head}
    if answers.component_inputs():
        component["with"] = answers.component_inputs()
    return {
        "name": "CI",
        "on": {"pull_request": None, "push": {"branches": ["main"]}},
        "permissions": READ_ONLY,
        "concurrency": {"group": CONCURRENCY_GROUP, "cancel-in-progress": True},
        "jobs": {
            "test": {
                "runs-on": "ubuntu-24.04",
                "timeout-minutes": 15,
                "steps": [
                    {"uses": CHECKOUT, "with": {"persist-credentials": False}},
                    component,
                ],
            }
        },
    }


def _differences(actual: object, expected: object, where: str) -> list[str]:
    """actual と expected の違う所を、key の道筋で返す。"""
    if isinstance(actual, dict) and isinstance(expected, dict):
        found: list[str] = []
        for key in sorted(set(actual) | set(expected), key=str):
            path = f"{where}.{key}"
            if key not in actual:
                found.append(f"{path} が無い")
            elif key not in expected:
                found.append(f"{path} が余分にある")
            else:
                found.extend(_differences(actual[key], expected[key], path))
        return found
    if isinstance(actual, list) and isinstance(expected, list):
        if len(actual) != len(expected):
            return [f"{where} の数が違う ({len(actual)} 個、決めた形は {len(expected)} 個)"]
        found = []
        for index, (left, right) in enumerate(zip(actual, expected)):
            found.extend(_differences(left, right, f"{where}[{index}]"))
        return found
    if actual != expected or type(actual) is not type(expected):
        return [f"{where} の値が違う ({actual!r}、決めた形は {expected!r})"]
    return []


def check_ci_snapshot(ci: object, head: str, answers: Answers) -> list[str]:
    """template が描いたそのままの ci.yml が、決めた中身と丸ごと同じかを見る。"""
    if not isinstance(ci, dict):
        return []  # check_ci が知らせる
    return [f"ci.yml (決めた中身と違う): {d}" for d in _differences(ci, expected_ci(head, answers), "ci")]


def check_dependabot_snapshot(config: object) -> list[str]:
    """template が描いたそのままの dependabot.yml が、決めた中身と丸ごと同じかを見る。"""
    if not isinstance(config, dict):
        return []  # check_dependabot が知らせる
    return [
        f"dependabot.yml (決めた中身と違う): {d}"
        for d in _differences(config, EXPECTED_DEPENDABOT, "dependabot")
    ]


class _Loader(yaml.SafeLoader):
    """YAML 1.2 と同じく、true と false だけを真偽値と読む loader。

    PyYAML の SafeLoader は YAML 1.1 の規則で on、off、yes、no も真偽値と読むので、key の on と true の区別が
    つかなくなる (GitHub Actions の on を true に替えても見逃す)。key を書かれたとおりに比べるために替える。
    """


_Loader.yaml_implicit_resolvers = {
    first: [(tag, pattern) for tag, pattern in resolvers if tag != "tag:yaml.org,2002:bool"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF")
)


def _load(path: Path) -> tuple[object, str | None]:
    try:
        with path.open(encoding="utf-8") as handle:
            return yaml.load(handle, Loader=_Loader), None
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as error:
        return None, f"{path.name}: 読めない: {error}"


def run(root: Path, head: str, answers: Answers) -> list[str]:
    errors: list[str] = []
    checks = (
        (
            root / ".github/workflows/ci.yml",
            lambda data: check_ci(data, head) + check_ci_snapshot(data, head, answers),
        ),
        (root / ".github/dependabot.yml", lambda data: check_dependabot(data) + check_dependabot_snapshot(data)),
        (root / ".copier-answers.yml", lambda data: check_answers(data, answers)),
    )
    for path, check in checks:
        data, error = _load(path)
        errors.extend([error] if error else check(data))
    ci_path = root / ".github/workflows/ci.yml"
    try:
        errors.extend(check_pin_neighbors(ci_path.read_text(encoding="utf-8"), answers))
    except (OSError, UnicodeDecodeError):
        pass  # 読めないことは、上の YAML の読み込みが知らせる
    ruff_base = root / "ruff-base.toml"
    if not ruff_base.is_file() or ruff_base.stat().st_size == 0:
        errors.append("ruff-base.toml が無いか空")
    return errors


def main(argv: list[str]) -> int:
    if len(argv) != 4 or not FULL_SHA.fullmatch(argv[1]) or not set(argv[2:]) <= {"true", "false"}:
        print(
            "usage: check_rendered_python_uv.py <directory> <40 桁の SHA> <format_check> <type_check> (答えは true か false)",
            file=sys.stderr,
        )
        return 2
    errors = run(Path(argv[0]), argv[1], Answers(format_check=argv[2] == "true", type_check=argv[3] == "true"))
    for error in errors:
        print(f"::error::{error}")
    if errors:
        return 1
    print("rendered: template python-uv の結果は、決めた形になっている")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
