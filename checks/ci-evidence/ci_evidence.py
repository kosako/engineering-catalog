#!/usr/bin/env python3
"""点検 ci-evidence: product の commit が、engineering-catalog の要求をどこまで満たすかを、証拠をもとに出す。

usage: ci_evidence.py <owner/repo> [<commit の 40 桁の SHA>] [--json]

- 手元で動かす。GitHub は gh の今の認証で、GET だけを呼ぶ。何も書き換えない。結果は端末に出すだけで、file には
  残さない (評価を public な所に置かないため)。
- 版ごとの要求の条件は、この engineering-catalog の clone の tag から読む。手元の tag が古いと最新の版を取り違えるので、
  remote の tag と比べて知らせる。先に `git fetch --tags` をしておく。
- 見る条件は、testing.ci-test-evidence の 1〜5 と、quality.lint-format の 4 (整形の検査) だけ。ほかの条件は「見ていない」
  と出す。
- 判定は pass / fail / unknown / error。見送り、この版に無い、まだ取り込んでいない、見ていない、は unknown の理由として
  出す。どれも合格には数えない。

exit code: 0 = fail と error が無い / 1 = fail か error がある / 2 = 使い方の誤り、基になる情報を読めない。

PyYAML と markdown-it-py が要る:
uv run --no-project --with pyyaml==6.0.2 --with markdown-it-py==4.2.0 -- python -I -B checks/ci-evidence/ci_evidence.py <owner/repo>
"""

from __future__ import annotations

import base64
import io
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

# 条件の番号の読み方は、要求の文書の形の確かめ (check_requirements) と同じものを使う。YAML は true と false だけを
# 真偽値と読む (template の出力の確かめと同じ)。
import check_requirements  # noqa: E402
from check_rendered_python_uv import _Loader as YamlLoader  # noqa: E402

CATALOG_REPO = "kosako/engineering-catalog"
COMPONENT = "kosako/engineering-catalog/actions/python-uv-ci@"
COMPONENT_ACTION = "actions/python-uv-ci/action.yml"
REQUIREMENTS_DIR = "docs/requirements"
RECORD = ".github/engineering-catalog.yaml"
TEST_CHECK = "test"
ARTIFACT = "python-uv-ci-junit-test"
RETENTION = timedelta(days=14)
RETENTION_SLACK = timedelta(hours=1)
MAX_ZIP = 20 * 1024 * 1024
MAX_XML = 20 * 1024 * 1024

FULL_SHA = re.compile(r"[0-9a-f]{40}")
REPO_NAME = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
VERSION = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
REMOVED = re.compile(r"\(外した: v\d+\.\d+\.\d+\)")

TESTING = "testing.ci-test-evidence"
LINT = "quality.lint-format"
JUDGED = {(TESTING, n) for n in range(1, 6)} | {(LINT, 4)}

PASS, FAIL, UNKNOWN, ERROR = "pass", "fail", "unknown", "error"


class ApiError(Exception):
    """GitHub の API を読めなかった。"""


class NotFound(ApiError):
    """GitHub の API が 404 を返した。"""


class GhApi:
    """gh の今の認証で、GitHub の API を GET だけで読む。"""

    def _run(self, path: str) -> bytes:
        try:
            done = subprocess.run(
                ["gh", "api", "--method", "GET", "-H", "Accept: application/vnd.github+json", path],
                capture_output=True,
                timeout=120,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ApiError(f"gh を動かせない: {error}") from error
        if done.returncode != 0:
            message = done.stderr.decode("utf-8", "replace").strip().splitlines()
            first = message[0] if message else f"exit {done.returncode}"
            if "HTTP 404" in first or "Not Found" in first:
                raise NotFound(first)
            raise ApiError(first)
        return done.stdout

    def get_json(self, path: str) -> object:
        try:
            return json.loads(self._run(path))
        except json.JSONDecodeError as error:
            raise ApiError(f"JSON として読めない: {error}") from error

    def get_bytes(self, path: str, limit: int) -> bytes:
        data = self._run(path)
        if len(data) > limit:
            raise ApiError(f"大きすぎる ({len(data)} byte)")
        return data


class Catalog:
    """engineering-catalog の手元の clone を、git で読むだけにする。"""

    def __init__(self, root: Path) -> None:
        self.root = root

    def _git(self, *args: str) -> str:
        try:
            done = subprocess.run(
                ["git", "-C", str(self.root), *args], check=True, capture_output=True, text=True, timeout=60
            )
        except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            raise ApiError(f"engineering-catalog の clone を読めない: git {' '.join(args)}: {error}") from error
        return done.stdout

    def versions(self) -> list[str]:
        """手元の版の tag (vX.Y.Z) を、古い順に返す。"""
        tags = [t for t in self._git("tag", "--list", "v*").split() if VERSION.fullmatch(t)]
        return sorted(tags, key=version_key)

    def tags_at(self, sha: str) -> list[str]:
        """commit を指す版の tag を、古い順に返す。"""
        tags = [t for t in self._git("tag", "--points-at", sha, "--list", "v*").split() if VERSION.fullmatch(t)]
        return sorted(tags, key=version_key)

    def show(self, tag: str, path: str) -> str | None:
        try:
            return self._git("show", f"{tag}:{path}")
        except ApiError:
            return None

    def conditions(self, tag: str) -> dict[str, set[int]]:
        """版の tag で、要求ごとの今ある (外していない) 条件の番号を返す。"""
        listed = self._git("ls-tree", "--name-only", f"{tag}:{REQUIREMENTS_DIR}").split()
        found: dict[str, set[int]] = {}
        for name in listed:
            if not name.endswith(".md") or name == "README.md":
                continue
            text = self.show(tag, f"{REQUIREMENTS_DIR}/{name}") or ""
            items, error = check_requirements.parse_conditions(text)
            if error:
                raise ApiError(f"{tag} の {name} の条件を読めない: {error}")
            found[name[: -len(".md")]] = {number for number, line in items if not REMOVED.match(line)}
        return found

    def component_default(self, tag: str) -> bool | None:
        """版の tag の部品の、入力 format-check の既定を返す。読めなければ None。"""
        text = self.show(tag, COMPONENT_ACTION)
        if text is None:
            return None
        try:
            action = yaml.load(text, Loader=YamlLoader)
        except yaml.YAMLError:
            return None
        try:
            default = action["inputs"]["format-check"]["default"]
        except (KeyError, TypeError):
            return None
        return to_bool(default)


def version_key(tag: str) -> tuple[int, int, int]:
    match = VERSION.fullmatch(tag)
    assert match
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def to_bool(value: object) -> bool | None:
    """部品の入力の true / false を読む ("true" と true のどちらも)。ほかは None。"""
    if value is True or value == "true":
        return True
    if value is False or value == "false":
        return False
    return None


@dataclass
class Product:
    """product の commit の file から読んだこと。"""

    pin: str | None = None
    format_input: bool | None = None  # 部品の step の with: format-check (書いていなければ None)
    format_input_raw: object = None
    answers_commit: str | None = None
    answers_format: bool | None = None  # .copier-answers.yml の format_check (無ければ None)
    defers: dict[tuple[str, int], dict] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


def load_yaml(text: str, where: str, problems: list[str]) -> object:
    try:
        return yaml.load(text, Loader=YamlLoader)
    except yaml.YAMLError as error:
        problems.append(f"{where} を YAML として読めない: {error}")
        return None


def read_product(ci_text: str, answers_text: str | None, record_text: str | None) -> Product:
    product = Product()
    ci = load_yaml(ci_text, "ci.yml", product.problems)
    steps = []
    jobs = ci.get("jobs") if isinstance(ci, dict) else None
    for job in (jobs or {}).values() if isinstance(jobs, dict) else []:
        for step in job.get("steps") or [] if isinstance(job, dict) else []:
            if isinstance(step, dict) and isinstance(step.get("uses"), str) and step["uses"].startswith(COMPONENT):
                steps.append(step)
    if len(steps) != 1:
        product.problems.append(f"ci.yml: 部品 python-uv-ci を呼ぶ step が 1 つではない ({len(steps)} 個)")
    else:
        ref = steps[0]["uses"][len(COMPONENT) :]
        if FULL_SHA.fullmatch(ref):
            product.pin = ref
        else:
            product.problems.append(f"ci.yml: 部品の pin が 40 桁の SHA でない: {ref}")
        inputs = steps[0].get("with")
        if isinstance(inputs, dict) and "format-check" in inputs:
            product.format_input_raw = inputs["format-check"]
            product.format_input = to_bool(inputs["format-check"])
            if product.format_input is None:
                product.problems.append(f"ci.yml: 部品の入力 format-check が true か false でない: {inputs['format-check']!r}")
    if answers_text is not None:
        answers = load_yaml(answers_text, ".copier-answers.yml", product.problems)
        if isinstance(answers, dict):
            commit = answers.get("_commit")
            product.answers_commit = commit if isinstance(commit, str) else None
            fmt = answers.get("format_check")
            product.answers_format = fmt if isinstance(fmt, bool) else None
    if record_text is not None:
        record = load_yaml(record_text, RECORD, product.problems)
        exceptions = record.get("exceptions") if isinstance(record, dict) else None
        if not isinstance(record, dict) or record.get("schema_version") != 1 or not isinstance(exceptions, list):
            product.problems.append(f"{RECORD}: schema_version が 1 で exceptions の一覧を持つ形でない")
            exceptions = []
        for item in exceptions:
            if not isinstance(item, dict):
                product.problems.append(f"{RECORD}: exceptions の項目が mapping でない")
                continue
            key = (item.get("requirement"), item.get("condition"))
            if item.get("decision") != "defer" or not isinstance(key[0], str) or not isinstance(key[1], int):
                product.problems.append(f"{RECORD}: 読めない項目 (requirement、condition、decision: defer が要る): {key}")
                continue
            if not isinstance(item.get("issue"), int):
                product.problems.append(f"{RECORD}: {key[0]} {key[1]} の見送りに、戻す Issue の番号が無い")
            product.defers[(key[0], key[1])] = item
    return product


@dataclass
class Evidence:
    """見る commit の CI の証跡。"""

    check: str | None = None  # check test の conclusion。check が無ければ None
    check_count: int = 0
    run_id: int | None = None
    run_head: str | None = None
    artifact: dict | None = None
    junit: dict | None = None
    problems: list[str] = field(default_factory=list)


def read_junit_zip(data: bytes) -> bytes:
    if len(data) > MAX_ZIP:
        raise ValueError(f"artifact が大きすぎる ({len(data)} byte)")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        try:
            info = archive.getinfo("junit.xml")
        except KeyError as error:
            raise ValueError("artifact に junit.xml が無い") from error
        if info.file_size > MAX_XML:
            raise ValueError(f"junit.xml が大きすぎる ({info.file_size} byte)")
        with archive.open(info) as handle:
            content = handle.read(MAX_XML + 1)
    if len(content) > MAX_XML:
        raise ValueError("junit.xml が大きすぎる")
    return content


def parse_junit(data: bytes) -> dict[str, int]:
    """JUnit XML から、test、skip、失敗、error の数だけを読む (test の名前や message は読まない)。"""
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:
        raise ValueError("junit.xml に DOCTYPE か ENTITY がある (読まない)")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as error:
        raise ValueError(f"junit.xml を XML として読めない: {error}") from error
    if root.tag == "testsuite":
        suites = [root]
    elif root.tag == "testsuites":
        suites = root.findall("testsuite")
    else:
        raise ValueError(f"junit.xml の root が testsuites でも testsuite でもない: {root.tag}")
    totals = {"tests": 0, "skipped": 0, "failures": 0, "errors": 0}
    for suite in suites:
        for name in totals:
            value = suite.get(name, "0")
            if not value.isdigit():
                raise ValueError(f"junit.xml の {name} が数でない: {value!r}")
            totals[name] += int(value)
    return totals


def collect_evidence(api: GhApi, repo: str, sha: str) -> Evidence:
    evidence = Evidence()
    try:
        runs = api.get_json(f"repos/{repo}/commits/{sha}/check-runs?check_name={TEST_CHECK}&filter=latest&per_page=100")
        checks = runs.get("check_runs") if isinstance(runs, dict) else None
        checks = [c for c in checks or [] if isinstance(c, dict) and c.get("head_sha") == sha]
        evidence.check_count = len(checks)
        if len(checks) != 1:
            if len(checks) > 1:
                evidence.problems.append(f"check {TEST_CHECK} が {len(checks)} 個あり、決めきれない")
            return evidence
        check = checks[0]
        evidence.check = check.get("conclusion") if check.get("status") == "completed" else check.get("status")
        suite = (check.get("check_suite") or {}).get("id")
        listed = api.get_json(f"repos/{repo}/actions/runs?head_sha={sha}&per_page=100")
        runs_list = listed.get("workflow_runs") if isinstance(listed, dict) else None
        matched = [r for r in runs_list or [] if isinstance(r, dict) and r.get("check_suite_id") == suite]
        if len(matched) != 1:
            evidence.problems.append(f"check {TEST_CHECK} の run を決めきれない ({len(matched)} 個)")
            return evidence
        run = matched[0]
        evidence.run_id = run.get("id")
        evidence.run_head = run.get("head_sha")
        listed = api.get_json(f"repos/{repo}/actions/runs/{evidence.run_id}/artifacts?per_page=100")
        artifacts = listed.get("artifacts") if isinstance(listed, dict) else None
        named = [a for a in artifacts or [] if isinstance(a, dict) and a.get("name") == ARTIFACT]
        if len(named) > 1:
            evidence.problems.append(f"artifact {ARTIFACT} が {len(named)} 個あり、決めきれない")
            return evidence
        if not named:
            return evidence
        evidence.artifact = named[0]
        if named[0].get("expired"):
            return evidence
        data = api.get_bytes(f"repos/{repo}/actions/artifacts/{named[0].get('id')}/zip", MAX_ZIP)
        evidence.junit = parse_junit(read_junit_zip(data))
    except NotFound as error:
        evidence.problems.append(f"GitHub の API で見つからない: {error}")
    except (ApiError, ValueError, zipfile.BadZipFile) as error:
        evidence.problems.append(f"CI の証跡を読めない: {error}")
    return evidence


def _parse_time(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def judge_testing(evidence: Evidence, sha: str) -> dict[int, tuple[str, str]]:
    """testing.ci-test-evidence の 1〜5 を判定する。どの版でも同じ証跡を使う。"""
    broken = bool(evidence.problems)
    result: dict[int, tuple[str, str]] = {}
    if evidence.check is None:
        result[1] = (ERROR, "check を読めない") if broken else (UNKNOWN, f"check {TEST_CHECK} が無い")
    elif evidence.check == "success":
        result[1] = (PASS, f"check {TEST_CHECK} が success")
    elif evidence.check in ("failure", "timed_out"):
        result[1] = (FAIL, f"check {TEST_CHECK} が {evidence.check}")
    else:
        result[1] = (UNKNOWN, f"check {TEST_CHECK} が {evidence.check}")

    artifact = evidence.artifact
    if artifact is None:
        if broken or evidence.run_id is None:
            result[2] = (ERROR if broken else UNKNOWN, "run の artifact を読めない")
        else:
            result[2] = (FAIL, f"run に artifact {ARTIFACT} が無い")
    elif artifact.get("expired"):
        result[2] = (UNKNOWN, "artifact の保存期間 (14 日) が過ぎた")
    else:
        created, expires = _parse_time(artifact.get("created_at")), _parse_time(artifact.get("expires_at"))
        if created is None or expires is None:
            result[2] = (ERROR, "artifact の保存期間を読めない")
        elif expires - created >= RETENTION - RETENTION_SLACK:
            result[2] = (PASS, f"artifact が {round((expires - created) / timedelta(days=1))} 日残る")
        else:
            result[2] = (FAIL, f"artifact が {round((expires - created) / timedelta(days=1), 1)} 日しか残らない")

    junit = evidence.junit
    if junit is None:
        reason = "test の結果を読めない" if broken else "test の結果が無い (artifact が無いか、期限が過ぎた)"
        result[3] = (ERROR if broken else UNKNOWN, reason)
        result[4] = (ERROR if broken else UNKNOWN, reason)
    else:
        tests, skipped = junit["tests"], junit["skipped"]
        result[3] = (PASS, f"{tests} 件") if tests >= 1 else (FAIL, "test が 0 件")
        if tests == 0:
            result[4] = (FAIL, "test が 0 件")
        elif skipped < tests:
            result[4] = (PASS, f"skip {skipped} 件")
        else:
            result[4] = (FAIL, f"全部 skip ({skipped} 件)")

    if evidence.run_id is None:
        result[5] = (ERROR, "run を読めない") if broken else (UNKNOWN, "この commit の run が無い")
    else:
        heads = {evidence.run_head}
        if artifact is not None:
            heads.add((artifact.get("workflow_run") or {}).get("head_sha"))
        if heads == {sha}:
            result[5] = (PASS, "同じ commit の run")
        else:
            result[5] = (FAIL, "run の commit が、見る commit と違う")
    return result


def judge_lint4(
    has_condition: bool,
    runs_format: bool | None,
    explicit_false: bool,
    defer: dict | None,
    check: tuple[str, str],
) -> tuple[str, str]:
    """quality.lint-format の 4 (整形の検査) を、1 つの版の基準で判定する。

    runs_format は、CI の部品が整形の検査を走らせるか (ci.yml の部品の入力、無ければ pin の版の部品の既定)。
    """
    if not has_condition:
        return (UNKNOWN, "この版に無い条件")
    if runs_format is None:
        return (ERROR, "整形の検査を走らせるかを読めない")
    if defer is not None:
        if not runs_format:
            issue = defer.get("issue")
            return (UNKNOWN, f"見送り (#{issue}。合格に数えない)" if issue is not None else "見送り (合格に数えない)")
        return (UNKNOWN, "食い違い: 記録の file に見送りがあるが、整形の検査は走っている")
    if not runs_format:
        if explicit_false:
            return (FAIL, "記録の無い見送り (ci.yml で format-check が false)")
        return (UNKNOWN, "まだ取り込んでいない (pin の版の部品は整形の検査を走らせない)")
    state, reason = check
    if state == PASS:
        return (PASS, "整形の検査が走り、check が success")
    if state == FAIL:
        return (FAIL, f"整形の検査は走るが、{reason}")
    return (UNKNOWN, f"整形の検査は走るが、{reason}")


@dataclass
class Report:
    repo: str
    commit: str
    pin: str | None
    adopted: str | None
    template: str | None
    latest: str
    notes: list[str]
    rows: list[tuple[str, str, tuple[str, str], tuple[str, str]]]  # 要求、条件、採用した版、最新の版

    def code(self) -> int:
        states = {cell[0] for row in self.rows for cell in row[2:]}
        return 1 if states & {FAIL, ERROR} else 0


def build_report(
    repo: str, sha: str, product: Product, evidence: Evidence, catalog: Catalog, remote_latest: str | None
) -> Report:
    notes = [*product.problems, *evidence.problems]
    versions = catalog.versions()
    if not versions:
        raise ApiError("engineering-catalog の clone に版の tag が無い (git fetch --tags をする)")
    latest = versions[-1]
    if remote_latest is None:
        notes.append("remote の版の tag を読めなかった。手元の tag が古いと、最新の版を取り違える")
    elif version_key(remote_latest) > version_key(latest):
        notes.append(f"手元の tag が古い (remote は {remote_latest})。git fetch --tags をしてから動かす")
    adopted = None
    if product.pin is not None:
        tags = catalog.tags_at(product.pin)
        adopted = tags[-1] if tags else None
        if adopted is None:
            notes.append(f"部品の pin {product.pin[:7]} に当たる版の tag が無い (版が分からない)")
    if product.answers_commit and adopted and product.answers_commit != adopted:
        notes.append(f"template の版 ({product.answers_commit}) と部品の pin の版 ({adopted}) が違う (copier update の前など)")

    default = catalog.component_default(adopted) if adopted else None
    runs_format = product.format_input if product.format_input is not None else default
    if product.answers_format is not None and runs_format is not None and product.answers_format != runs_format:
        notes.append(
            f"食い違い: .copier-answers.yml の format_check ({str(product.answers_format).lower()}) と、"
            f"ci.yml で整形の検査を走らせるか ({str(runs_format).lower()}) が違う"
        )

    testing = judge_testing(evidence, sha)
    bases = {"adopted": catalog.conditions(adopted) if adopted else None, "latest": catalog.conditions(latest)}
    names = sorted(set(bases["latest"]) | set(bases["adopted"] or {}))
    rows = []
    for name in names:
        numbers = sorted(set(bases["latest"].get(name, set())) | set((bases["adopted"] or {}).get(name, set())))
        unseen: list[int] = []
        for number in numbers:
            if (name, number) not in JUDGED:
                unseen.append(number)
                continue
            if unseen:
                rows.append((name, _span(unseen), (UNKNOWN, "見ていない"), (UNKNOWN, "見ていない")))
                unseen = []
            cells = []
            for base in ("adopted", "latest"):
                conditions = bases[base]
                if conditions is None:
                    cells.append((ERROR, "版が分からない"))
                    continue
                has = number in conditions.get(name, set())
                if name == TESTING:
                    cells.append(testing[number] if has else (UNKNOWN, "この版に無い条件"))
                else:
                    cells.append(
                        judge_lint4(
                            has,
                            runs_format if product.pin else None,
                            product.format_input is False,
                            product.defers.get((name, number)),
                            testing[1],
                        )
                    )
            rows.append((name, str(number), cells[0], cells[1]))
        if unseen:
            rows.append((name, _span(unseen), (UNKNOWN, "見ていない"), (UNKNOWN, "見ていない")))
    for key in product.defers:
        if key not in JUDGED:
            notes.append(f"{RECORD}: {key[0]} {key[1]} の見送りは、この点検では見ていない")
    return Report(repo, sha, product.pin, adopted, product.answers_commit, latest, notes, rows)


def _span(numbers: list[int]) -> str:
    if numbers == list(range(numbers[0], numbers[-1] + 1)) and len(numbers) > 1:
        return f"{numbers[0]}〜{numbers[-1]}"
    return "、".join(str(n) for n in numbers)


def render(report: Report) -> str:
    lines = [
        f"{report.repo}  commit {report.commit[:7]}",
        f"  採用した版 (部品の pin): {report.adopted or '分からない'}"
        + (f" ({report.pin[:7]})" if report.pin else ""),
        f"  template の版 (.copier-answers.yml): {report.template or '無い'}",
        f"  最新の版 (手元の tag): {report.latest}",
        "",
    ]
    table = [("条件", "採用した版の基準", "最新の版の基準")] + [
        (f"{name} {number}", _cell(adopted), _cell(latest)) for name, number, adopted, latest in report.rows
    ]
    widths = [max(_width(row[i]) for row in table) for i in range(3)]
    for row in table:
        lines.append("  ".join(_pad(cell, widths[i]) for i, cell in enumerate(row)).rstrip())
    if report.notes:
        lines += ["", "注意:"] + [f"- {note}" for note in report.notes]
    return "\n".join(lines)


def _cell(cell: tuple[str, str]) -> str:
    return f"{cell[0]} ({cell[1]})"


def _width(text: str) -> int:
    return sum(2 if ord(ch) > 0x2E7F else 1 for ch in text)


def _pad(text: str, width: int) -> str:
    return text + " " * (width - _width(text))


def to_json(report: Report) -> str:
    return json.dumps(
        {
            "repo": report.repo,
            "commit": report.commit,
            "pin": report.pin,
            "adopted": report.adopted,
            "template": report.template,
            "latest": report.latest,
            "results": [
                {
                    "requirement": name,
                    "condition": number,
                    "adopted": {"result": adopted[0], "reason": adopted[1]},
                    "latest": {"result": latest[0], "reason": latest[1]},
                }
                for name, number, adopted, latest in report.rows
            ],
            "notes": report.notes,
        },
        ensure_ascii=False,
        indent=2,
    )


def read_file(api: GhApi, repo: str, sha: str, path: str) -> str | None:
    try:
        data = api.get_json(f"repos/{repo}/contents/{path}?ref={sha}")
    except NotFound:
        return None
    if not isinstance(data, dict) or data.get("type") != "file" or data.get("encoding") != "base64":
        raise ApiError(f"{path} を file として読めない")
    try:
        return base64.b64decode(data.get("content") or "").decode("utf-8")
    except (ValueError, UnicodeDecodeError) as error:
        raise ApiError(f"{path} を読めない: {error}") from error


def remote_latest(api: GhApi) -> str | None:
    try:
        tags = api.get_json(f"repos/{CATALOG_REPO}/tags?per_page=100")
    except ApiError:
        return None
    names = [t.get("name") for t in tags if isinstance(t, dict)] if isinstance(tags, list) else []
    versions = sorted((n for n in names if isinstance(n, str) and VERSION.fullmatch(n)), key=version_key)
    return versions[-1] if versions else None


def run(argv: list[str], api: GhApi | None = None, catalog: Catalog | None = None) -> int:
    as_json = "--json" in argv
    args = [a for a in argv if a != "--json"]
    if not 1 <= len(args) <= 2 or args[0].startswith("-") or not REPO_NAME.fullmatch(args[0]):
        print("usage: ci_evidence.py <owner/repo> [<commit の 40 桁の SHA>] [--json]", file=sys.stderr)
        return 2
    if len(args) == 2 and not FULL_SHA.fullmatch(args[1]):
        print("ci_evidence: commit は 40 桁の SHA で渡す", file=sys.stderr)
        return 2
    repo = args[0]
    api = api or GhApi()
    catalog = catalog or Catalog(ROOT)
    try:
        if len(args) == 2:
            sha = args[1]
        else:
            info = api.get_json(f"repos/{repo}")
            branch = info.get("default_branch") if isinstance(info, dict) else None
            head = api.get_json(f"repos/{repo}/commits/{branch}") if isinstance(branch, str) else None
            sha = head.get("sha") if isinstance(head, dict) else None
            if not isinstance(sha, str) or not FULL_SHA.fullmatch(sha):
                raise ApiError("default branch の commit を読めない")
        ci_text = read_file(api, repo, sha, ".github/workflows/ci.yml")
        if ci_text is None:
            raise ApiError(".github/workflows/ci.yml が無い")
        product = read_product(
            ci_text,
            read_file(api, repo, sha, ".copier-answers.yml"),
            read_file(api, repo, sha, RECORD),
        )
        report = build_report(repo, sha, product, collect_evidence(api, repo, sha), catalog, remote_latest(api))
    except ApiError as error:
        print(f"ci_evidence: {error}", file=sys.stderr)
        return 2
    print(to_json(report) if as_json else render(report))
    return report.code()


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
