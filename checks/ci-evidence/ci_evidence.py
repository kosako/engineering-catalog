#!/usr/bin/env python3
"""点検 ci-evidence: product の commit が、engineering-catalog の要求をどこまで満たすかを、証拠をもとに出す。

usage: ci_evidence.py <owner/repo> [<commit の 40 桁の SHA>] [--json]

- 手元で動かす。GitHub は gh の今の認証で、GET だけを呼ぶ。何も書き換えない。結果は端末に出すだけで、file には
  残さない (評価を public な所に置かないため)。
- 版ごとの要求の条件は、この engineering-catalog の clone の tag から読む。手元の tag が古いと最新の版を取り違えるので、
  remote の tag と比べて知らせる。先に `git fetch --tags` をしておく。
- 見る条件は、testing.ci-test-evidence の 1〜5、quality.lint-format の 4 (整形の検査)、quality.type-check の 1 (型の検査)
  だけ。ほかの条件は「見ていない」と出す。
- 判定は pass / fail / unknown / error。見送り、この版に無い、まだ取り込んでいない、見ていない、は unknown の理由として
  出す。どれも合格には数えない。証跡や記録を確かめられないときも、pass にしない。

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
import tempfile
import threading
import urllib.parse
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from xml.parsers import expat

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

# 条件の番号の読み方は、要求の文書の形の確かめ (check_requirements) と同じものを使う。
import check_requirements  # noqa: E402


class TemplateYamlLoader(yaml.SafeLoader):
    """YAML 1.2 と同じく、true と false だけを真偽値と読む loader。key の on を真偽値と読まない。"""


TemplateYamlLoader.yaml_implicit_resolvers = {
    first: [(tag, pattern) for tag, pattern in resolvers if tag != "tag:yaml.org,2002:bool"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
TemplateYamlLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF")
)

CATALOG_REPO = "kosako/engineering-catalog"
COMPONENT = "kosako/engineering-catalog/actions/python-uv-ci@"
COMPONENT_ACTION = "actions/python-uv-ci/action.yml"
REQUIREMENTS_DIR = "docs/requirements"
RECORD = ".github/engineering-catalog.yaml"
CI_WORKFLOW = ".github/workflows/ci.yml"
TEST_CHECK = "test"
ARTIFACT = "python-uv-ci-junit-test"
RETENTION = timedelta(days=14)
RETENTION_SLACK = timedelta(hours=1)
# artifact が、採った check の回で作られたかを見るときの、終わりの後の余裕 (upload の終わりの遅れ)。始まる前の余裕は
# 認めない。やり直しは前の回が終わってから始まるので、前の回の artifact は必ず最新の回の始まりより前に作られる。
AFTER_COMPLETION_SLACK = timedelta(minutes=2)
MAX_JSON = 20 * 1024 * 1024
MAX_ZIP = 20 * 1024 * 1024
MAX_XML = 20 * 1024 * 1024
TIMEOUT_SECONDS = 120
PAGE_SIZE = 100
MAX_PAGES = 20

FULL_SHA = re.compile(r"[0-9a-f]{40}")
REPO_NAME = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
VERSION = re.compile(r"v(\d+)\.(\d+)\.(\d+)")
REMOVED = re.compile(r"\(外した: v\d+\.\d+\.\d+\)")

TESTING = "testing.ci-test-evidence"
LINT = "quality.lint-format"
TYPE = "quality.type-check"


@dataclass(frozen=True)
class OptionalCheck:
    """部品の入力で見送れる検査。要求の条件 1 つに当たる。"""

    requirement: str
    condition: int
    input: str  # 部品の入力
    question: str  # template の質問 (.copier-answers.yml の key)
    label: str  # 判定の理由に書く名前


OPTIONAL_CHECKS = (
    OptionalCheck(LINT, 4, "format-check", "format_check", "整形の検査"),
    OptionalCheck(TYPE, 1, "type-check", "type_check", "型の検査"),
)
OPTIONAL_BY_CONDITION = {(c.requirement, c.condition): c for c in OPTIONAL_CHECKS}
JUDGED = {(TESTING, n) for n in range(1, 6)} | set(OPTIONAL_BY_CONDITION)

PASS, FAIL, UNKNOWN, ERROR = "pass", "fail", "unknown", "error"


class YamlLoader(TemplateYamlLoader):
    """人が書いた YAML を読む loader (read_yaml から使う)。template の出力の確かめの読み方を、次の 2 つだけ変える。

    - 同じ key が 2 回ある mapping と、`<<` (ほかの mapping の取り込み) を誤りにする。PyYAML は後の値だけを残すので、前に
      書いた見送りが消えても気づけない。
    - 日付の形の値を、文字列のまま読む。PyYAML は日付に変え、無い日付 (2 月 29 日など) があると例外を出す。
    """

    def construct_mapping(self, node: yaml.Node, deep: bool = False) -> dict:
        keys = [key for key, _ in node.value] if isinstance(node, yaml.MappingNode) else []
        if any(key.tag == "tag:yaml.org,2002:merge" for key in keys):
            raise yaml.constructor.ConstructorError(None, None, "<< (ほかの mapping の取り込み) は読まない", node.start_mark)
        mapping = super().construct_mapping(node, deep)
        if len(mapping) != len(keys):  # 値に変えた後で同じになる key (1 と 0x1 など) も、ここで分かる
            raise yaml.constructor.ConstructorError(None, None, "同じ key が 2 回ある mapping", node.start_mark)
        return mapping


YamlLoader.yaml_implicit_resolvers = {
    first: [(tag, pattern) for tag, pattern in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for first, resolvers in TemplateYamlLoader.yaml_implicit_resolvers.items()
}


# YAML を読めないときの例外。PyYAML は、数の形をした値 (0x_ など) を変換できないとき、ValueError を出す。
YAML_ERRORS = (yaml.YAMLError, ValueError)


def read_yaml(text: str) -> object:
    """人が書いた YAML を読む。型を明示する書き方 (`!!int` などのタグ) は、読まずに誤りにする。

    タグは、重複した key や `<<` を隠したり、変換のときにさまざまな例外を出したりする。読む file のどれにも要らない。
    """
    for token in yaml.scan(text):
        if isinstance(token, yaml.TagToken):
            raise yaml.YAMLError(f"型を明示する書き方 (タグ) は読まない ({token.start_mark.line + 1} 行目)")
    return yaml.load(text, Loader=YamlLoader)


class ApiError(Exception):
    """GitHub の API や手元の clone を読めなかった。"""


class NotFound(ApiError):
    """GitHub の API が 404 を返した。"""


def read_limited(command: list[str], limit: int, timeout: float = TIMEOUT_SECONDS) -> bytes:
    """command の標準出力を、受け取りながら limit byte までで読む。超えたら止めて ApiError にする。"""
    with tempfile.TemporaryFile() as errors:
        try:
            process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors)
        except OSError as error:
            raise ApiError(f"{command[0]} を動かせない: {error}") from error
        timer = threading.Timer(timeout, process.kill)
        timer.start()
        chunks: list[bytes] = []
        total = 0
        too_big = False
        try:
            assert process.stdout is not None
            while True:
                chunk = process.stdout.read(65536)
                if not chunk:
                    break
                total += len(chunk)
                if total > limit:
                    too_big = True
                    process.kill()
                    break
                chunks.append(chunk)
        finally:
            if process.stdout is not None:
                process.stdout.close()
            code = process.wait()
            timed_out = not timer.is_alive() and not too_big and code != 0
            timer.cancel()
        if too_big:
            raise ApiError(f"応答が大きすぎる ({limit} byte を超えた)")
        if code != 0:
            if timed_out:
                raise ApiError(f"{timeout} 秒の内に終わらない")
            errors.seek(0)
            lines = errors.read(4096).decode("utf-8", "replace").strip().splitlines()
            first = lines[0] if lines else f"exit {code}"
            if "HTTP 404" in first or "Not Found" in first:
                raise NotFound(first)
            raise ApiError(first)
        return b"".join(chunks)


class GhApi:
    """gh の今の認証で、GitHub の API を GET だけで読む。"""

    def _command(self, path: str) -> list[str]:
        return ["gh", "api", "--method", "GET", "-H", "Accept: application/vnd.github+json", path]

    def get_json(self, path: str) -> object:
        try:
            return json.loads(read_limited(self._command(path), MAX_JSON))
        except json.JSONDecodeError as error:
            raise ApiError(f"JSON として読めない: {error}") from error

    def get_bytes(self, path: str, limit: int) -> bytes:
        return read_limited(self._command(path), limit)


def get_all(api: GhApi, path: str, key: str | None) -> list:
    """一覧の API を、最後のページまで読む。key は一覧の入る key (応答が list そのものなら None)。

    ページが MAX_PAGES を超えるとき、または total_count と読んだ数が合わないときは、判定を確定しないよう ApiError にする。
    """
    items: list = []
    total = None
    separator = "&" if "?" in path else "?"
    for page in range(1, MAX_PAGES + 1):
        data = api.get_json(f"{path}{separator}per_page={PAGE_SIZE}&page={page}")
        if key is None:
            chunk = data
        else:
            chunk = data.get(key) if isinstance(data, dict) else None
            count = data.get("total_count") if isinstance(data, dict) else None
            total = count if isinstance(count, int) else total
        if not isinstance(chunk, list):
            raise ApiError(f"一覧の形が違う: {path}")
        items.extend(chunk)
        if len(chunk) < PAGE_SIZE:
            break
    else:
        raise ApiError(f"一覧が {MAX_PAGES} ページを超え、読みきれない: {path}")
    if total is not None and len(items) != total:
        raise ApiError(f"一覧の数が合わない ({len(items)} 件、total_count は {total} 件): {path}")
    return items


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

    def component_inputs(self, tag: str) -> dict[str, object] | None:
        """版の tag の部品の、入力ごとの既定の値を返す (既定が無い入力は None)。部品を読めなければ None。"""
        text = self.show(tag, COMPONENT_ACTION)
        if text is None:
            return None
        try:
            action = read_yaml(text)
        except YAML_ERRORS:
            return None
        inputs = action.get("inputs") if isinstance(action, dict) else None
        if not isinstance(inputs, dict):
            return None
        return {str(name): value.get("default") if isinstance(value, dict) else None for name, value in inputs.items()}


def version_key(tag: str) -> tuple[int, int, int]:
    match = VERSION.fullmatch(tag)
    assert match
    return (int(match.group(1)), int(match.group(2)), int(match.group(3)))


def to_bool(value: object) -> bool | None:
    """部品の入力の true / false を読む ("true" と true のどちらも)。ほかは (式を含めて) None。"""
    if value is True or value == "true":
        return True
    if value is False or value == "false":
        return False
    return None


@dataclass
class Product:
    """product の commit の file から読んだこと。"""

    pin: str | None = None
    # 部品の step の with: に書いた、検査を走らせるかの入力と、書いたままの値。採用した版の部品がその入力を持つかは、
    # ここでは分からないので、値の読み取りは optional_check_state でする。
    inputs: dict[str, object] = field(default_factory=dict)
    check_reflects: bool = False  # check test の成否を、部品の結果とみなせるか
    check_reason: str = ""  # みなせない理由
    answers_commit: str | None = None
    # .copier-answers.yml にある、検査を走らせるかの質問の答え (真偽値のものだけ)
    answers: dict[str, bool] = field(default_factory=dict)
    defers: dict[tuple[str, int], dict] = field(default_factory=dict)
    record_error: bool = False  # 記録の file を読めないか、形が違う
    problems: list[str] = field(default_factory=list)


def load_yaml(text: str, where: str, problems: list[str]) -> object:
    try:
        return read_yaml(text)
    except YAML_ERRORS as error:
        problems.append(f"{where} を YAML として読めない: {error}")
        return None


def _check_reflects(job_key: str, job: dict, step: dict) -> str:
    """check test の成否を部品の結果とみなせないなら、理由を返す (みなせるなら空)。"""
    if job_key != TEST_CHECK:
        return f"部品が job {TEST_CHECK} に無い (job {job_key})"
    if "name" in job and job["name"] != TEST_CHECK:
        return f"job {TEST_CHECK} の名前を替えている"
    for where, mapping in (("job", job), ("部品の step", step)):
        for key in ("if", "continue-on-error"):
            if key in mapping:
                return f"{where}に {key} がある"
    return ""


def read_product(ci_text: str, answers_text: str | None, record_text: str | None) -> Product:
    product = Product()
    ci = load_yaml(ci_text, "ci.yml", product.problems)
    found: list[tuple[str, dict, dict]] = []
    jobs = ci.get("jobs") if isinstance(ci, dict) else None
    for job_key, job in (jobs or {}).items() if isinstance(jobs, dict) else []:
        steps = job.get("steps") if isinstance(job, dict) else None
        for step in steps if isinstance(steps, list) else []:
            if isinstance(step, dict) and isinstance(step.get("uses"), str) and step["uses"].startswith(COMPONENT):
                found.append((str(job_key), job, step))
    if len(found) != 1:
        product.problems.append(f"ci.yml: 部品 python-uv-ci を呼ぶ step が 1 つではない ({len(found)} 個)")
        product.check_reason = "部品の step を 1 つに決められない"
    else:
        job_key, job, step = found[0]
        ref = step["uses"][len(COMPONENT) :]
        if FULL_SHA.fullmatch(ref):
            product.pin = ref
        else:
            product.problems.append(f"ci.yml: 部品の pin が 40 桁の SHA でない: {ref}")
        inputs = step.get("with")
        if isinstance(inputs, dict):
            product.inputs = {check.input: inputs[check.input] for check in OPTIONAL_CHECKS if check.input in inputs}
        product.check_reason = _check_reflects(job_key, job, step)
        product.check_reflects = not product.check_reason
    if answers_text is not None:
        answers = load_yaml(answers_text, ".copier-answers.yml", product.problems)
        if isinstance(answers, dict):
            commit = answers.get("_commit")
            product.answers_commit = commit if isinstance(commit, str) else None
            product.answers = {
                check.question: answers[check.question]
                for check in OPTIONAL_CHECKS
                if isinstance(answers.get(check.question), bool)
            }
    if record_text is not None:
        _read_record(record_text, product)
    return product


def _read_record(record_text: str, product: Product) -> None:
    """記録の file を読む。読めないか形が違えば、record_error を立てる (見送りの有無を確定しない)。"""
    problems: list[str] = []
    record = load_yaml(record_text, RECORD, problems)
    exceptions = record.get("exceptions") if isinstance(record, dict) else None
    if not isinstance(record, dict) or record.get("schema_version") != 1 or not isinstance(exceptions, list):
        problems.append(f"{RECORD}: schema_version が 1 で exceptions の一覧を持つ形でない")
        exceptions = []
    for item in exceptions:
        if not isinstance(item, dict):
            problems.append(f"{RECORD}: exceptions の項目が mapping でない")
            continue
        key = (item.get("requirement"), item.get("condition"))
        valid_key = isinstance(key[0], str) and isinstance(key[1], int) and not isinstance(key[1], bool)
        if item.get("decision") != "defer" or not valid_key:
            problems.append(f"{RECORD}: 読めない項目 (requirement、condition、decision: defer が要る): {key}")
            continue
        if not isinstance(item.get("issue"), int) or isinstance(item.get("issue"), bool):
            problems.append(f"{RECORD}: {key[0]} {key[1]} の見送りに、戻す Issue の番号が無い")
            continue
        product.defers[(key[0], key[1])] = item
    if problems:
        product.record_error = True
        product.problems.extend(problems)


@dataclass
class Evidence:
    """見る commit の CI の証跡。"""

    check_status: str | None = None  # check test の status。check が無ければ None
    check_conclusion: str | None = None
    run_id: int | None = None
    run_head: str | None = None
    run_from_ci: bool = False  # run が .github/workflows/ci.yml から動いたか
    artifact: dict | None = None
    usable: bool = False  # artifact を、見る commit の終わった run の証跡として使えるか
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
    """JUnit XML から、test、skip、失敗、error の数だけを読む (test の名前や message は読まない)。

    expat で読み、DOCTYPE と ENTITY の宣言は、文字の符号化 (UTF-8 か UTF-16 か) に関わらず handler で拒む。
    """
    parser = expat.ParserCreate()
    totals = {"tests": 0, "skipped": 0, "failures": 0, "errors": 0}
    stack: list[str] = []

    def reject(*_: object) -> None:
        raise ValueError("junit.xml に DOCTYPE か ENTITY がある (読まない)")

    def start(name: str, attrs: dict[str, str]) -> None:
        depth = len(stack)
        stack.append(name)
        if depth == 0 and name not in ("testsuites", "testsuite"):
            raise ValueError(f"junit.xml の root が testsuites でも testsuite でもない: {name}")
        if (depth == 0 and name == "testsuite") or (depth == 1 and stack[0] == "testsuites" and name == "testsuite"):
            for key in totals:
                value = attrs.get(key, "0")
                if not value.isdigit():
                    raise ValueError(f"junit.xml の {key} が数でない: {value!r}")
                totals[key] += int(value)

    def end(_: str) -> None:
        stack.pop()

    parser.StartDoctypeDeclHandler = reject
    parser.EntityDeclHandler = reject
    parser.UnparsedEntityDeclHandler = reject
    parser.ExternalEntityRefHandler = reject
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    try:
        parser.Parse(data, True)
    except expat.ExpatError as error:
        raise ValueError(f"junit.xml を XML として読めない: {error}") from error
    return totals


def collect_evidence(api: GhApi, repo: str, sha: str) -> Evidence:
    evidence = Evidence()
    try:
        checks = get_all(api, f"repos/{repo}/commits/{sha}/check-runs?check_name={TEST_CHECK}&filter=latest", "check_runs")
        checks = [c for c in checks if isinstance(c, dict) and c.get("head_sha") == sha]
        if len(checks) != 1:
            if len(checks) > 1:
                evidence.problems.append(f"check {TEST_CHECK} が {len(checks)} 個あり、決めきれない")
            return evidence
        check = checks[0]
        evidence.check_status = check.get("status")
        evidence.check_conclusion = check.get("conclusion")
        suite = (check.get("check_suite") or {}).get("id")
        runs = get_all(api, f"repos/{repo}/actions/runs?head_sha={sha}", "workflow_runs")
        matched = [r for r in runs if isinstance(r, dict) and r.get("check_suite_id") == suite]
        if len(matched) != 1:
            evidence.problems.append(f"check {TEST_CHECK} の run を決めきれない ({len(matched)} 個)")
            return evidence
        run = matched[0]
        evidence.run_id = run.get("id")
        evidence.run_head = run.get("head_sha")
        evidence.run_from_ci = run.get("path") == CI_WORKFLOW
        artifacts = get_all(api, f"repos/{repo}/actions/runs/{evidence.run_id}/artifacts", "artifacts")
        named = [a for a in artifacts if isinstance(a, dict) and a.get("name") == ARTIFACT]
        if len(named) > 1:
            evidence.problems.append(f"artifact {ARTIFACT} が {len(named)} 個あり、決めきれない")
            return evidence
        if not named:
            return evidence
        artifact = named[0]
        evidence.artifact = artifact
        workflow_run = artifact.get("workflow_run") or {}
        evidence.usable = (
            evidence.check_status == "completed"
            and evidence.run_from_ci
            and evidence.run_head == sha
            and workflow_run.get("head_sha") == sha
            and workflow_run.get("id") == evidence.run_id
            and _made_during(artifact, check)
        )
        if not evidence.usable or artifact.get("expired"):
            return evidence
        size = artifact.get("size_in_bytes")
        if not isinstance(size, int) or size > MAX_ZIP:
            evidence.problems.append(f"artifact の大きさが分からないか、上限 ({MAX_ZIP} byte) を超える: {size!r}")
            return evidence
        data = api.get_bytes(f"repos/{repo}/actions/artifacts/{artifact.get('id')}/zip", MAX_ZIP)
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


def _made_during(artifact: dict, check: dict) -> bool:
    """artifact が、採った check (最新の回) が動いていた間に作られたか。やり直す前の回の artifact を使わないため。"""
    created = _parse_time(artifact.get("created_at"))
    started, completed = _parse_time(check.get("started_at")), _parse_time(check.get("completed_at"))
    if created is None or started is None or completed is None:
        return False
    return started <= created <= completed + AFTER_COMPLETION_SLACK


def judge_testing(evidence: Evidence, sha: str, product: Product) -> dict[int, tuple[str, str]]:
    """testing.ci-test-evidence の 1〜5 を判定する。どの版でも同じ証跡を使う。"""
    broken = bool(evidence.problems)
    result: dict[int, tuple[str, str]] = {}
    if evidence.check_status is None:
        result[1] = (ERROR, "check を読めない") if broken else (UNKNOWN, f"check {TEST_CHECK} が無い")
    elif evidence.check_status != "completed":
        result[1] = (UNKNOWN, f"check {TEST_CHECK} が終わっていない ({evidence.check_status})")
    elif not evidence.run_from_ci:
        result[1] = (UNKNOWN, f"check {TEST_CHECK} の run が {CI_WORKFLOW} から動いていない")
    elif evidence.run_head != sha:
        result[1] = (UNKNOWN, f"check {TEST_CHECK} の run が、見る commit の run でない")
    elif not product.check_reflects:
        result[1] = (UNKNOWN, f"check {TEST_CHECK} の成否を、部品の結果とみなせない ({product.check_reason})")
    elif evidence.check_conclusion == "success":
        result[1] = (PASS, f"check {TEST_CHECK} が success")
    elif evidence.check_conclusion in ("failure", "timed_out"):
        result[1] = (FAIL, f"check {TEST_CHECK} が {evidence.check_conclusion}")
    else:
        result[1] = (UNKNOWN, f"check {TEST_CHECK} が {evidence.check_conclusion}")

    artifact = evidence.artifact
    if artifact is None:
        if broken:
            result[2] = (ERROR, "run の artifact を読めない")
        elif evidence.run_id is None:
            result[2] = (UNKNOWN, "この commit の run が無い")
        elif evidence.check_status != "completed":
            result[2] = (UNKNOWN, "run が終わっていない")
        else:
            result[2] = (FAIL, f"run に artifact {ARTIFACT} が無い")
    elif not evidence.usable:
        result[2] = (UNKNOWN, "見る commit の ci.yml の、最新の回の終わった run の artifact でない (証跡に使わない)")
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
        if broken:
            reason = (ERROR, "test の結果を読めない")
        elif artifact is not None and not evidence.usable:
            reason = (UNKNOWN, "見る commit の ci.yml の、最新の回の終わった run の test の結果が無い")
        # run が無い・終わっていないときは、条件 2 と同じ理由にする (artifact の有無の話にしない)。
        elif evidence.run_id is None:
            reason = (UNKNOWN, "この commit の run が無い")
        elif evidence.check_status != "completed":
            reason = (UNKNOWN, "run が終わっていない")
        else:
            reason = (UNKNOWN, "test の結果が無い (artifact が無いか、期限が過ぎた)")
        result[3] = reason
        result[4] = reason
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
        same = evidence.run_head == sha
        if artifact is not None:
            workflow_run = artifact.get("workflow_run") or {}
            same = same and workflow_run.get("head_sha") == sha and workflow_run.get("id") == evidence.run_id
        result[5] = (PASS, "同じ commit の run") if same else (FAIL, "run の commit が、見る commit と違う")
    return result


def optional_check_state(
    check: OptionalCheck, product: Product, inputs: dict[str, object] | None, notes: list[str]
) -> tuple[bool | None, bool]:
    """(CI の部品がその検査を走らせるか、ci.yml で見送っているか) を返す。走らせるかを読めなければ None。

    inputs は、採用した版の部品の入力と既定 (版が分からないか、部品を読めなければ None)。部品を読めないときは、ci.yml に
    書いた値を部品がどう扱うかも分からないので、値があっても読めないとする。その版の部品に入力が無ければ、検査そのものが
    無い。ci.yml に入力が書いてあっても、GitHub は知らせるだけで無視するので、走らせないと読む。
    """
    if inputs is None:
        return None, False
    if check.input not in inputs:
        return False, False
    if check.input not in product.inputs:
        return to_bool(inputs[check.input]), False
    written = product.inputs[check.input]
    runs = to_bool(written)  # 式などで読めなければ None (既定に戻さない)
    if runs is None:
        notes.append(f"ci.yml: 部品の入力 {check.input} が true か false でない (式は読まない): {written!r}")
    return runs, runs is False


def judge_optional_check(
    check: OptionalCheck,
    has_condition: bool,
    runs: bool | None,
    opted_out: bool,
    defer: dict | None,
    record_error: bool,
    ci_result: tuple[str, str],
) -> tuple[str, str]:
    """部品の入力で見送れる検査の条件を、1 つの版の基準で判定する。

    runs は CI の部品がその検査を走らせるか (読めなければ None)、opted_out は ci.yml で見送っているか。ci_result は
    testing.ci-test-evidence 1 の判定 (check test の成否を部品の結果とみなせるかを含む)。
    """
    if not has_condition:
        return (UNKNOWN, "この版に無い条件")
    if record_error:
        return (ERROR, "記録の file を読めない (見送りの有無を確定できない)")
    if runs is None:
        return (ERROR, f"{check.label}を走らせるかを読めない")
    if defer is not None:
        if not runs:
            return (UNKNOWN, f"見送り (#{defer.get('issue')}。合格に数えない)")
        return (UNKNOWN, f"食い違い: 記録の file に見送りがあるが、{check.label}は走っている")
    if not runs:
        if opted_out:
            return (FAIL, f"記録の無い見送り (ci.yml で {check.input} が false)")
        return (UNKNOWN, f"まだ取り込んでいない (pin の版の部品は{check.label}を走らせない)")
    state, reason = ci_result
    if state == PASS:
        return (PASS, f"{check.label}が走り、check が success")
    if state == FAIL:
        return (FAIL, f"{check.label}は走るが、{reason}")
    return (state if state == ERROR else UNKNOWN, f"{check.label}は走るが、{reason}")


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
    if adopted is None:
        # 採用した版を決められない (pin が無い、SHA でない、tag に当たらない、部品の step を決められない) ときは、部品が
        # 入力をどう扱うかも、check が何を意味するかも分からない。どちらも pass の根拠にしない。
        product.check_reflects = False
        product.check_reason = product.check_reason or "部品の pin の版が分からない"
    if product.answers_commit and adopted and product.answers_commit != adopted:
        notes.append(f"template の版 ({product.answers_commit}) と部品の pin の版 ({adopted}) が違う (copier update の前など)")

    # 版の分からない部品が入力をどう扱うかは分からないので、採用した版を決められないときは読まない。
    component_inputs = catalog.component_inputs(adopted) if adopted else None
    states = {check: optional_check_state(check, product, component_inputs, notes) for check in OPTIONAL_CHECKS}
    for check, (runs, _) in states.items():
        answer = product.answers.get(check.question)
        if answer is not None and runs is not None and answer != runs:
            notes.append(
                f"食い違い: .copier-answers.yml の {check.question} ({str(answer).lower()}) と、"
                f"ci.yml で{check.label}を走らせるか ({str(runs).lower()}) が違う"
            )

    testing = judge_testing(evidence, sha, product)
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
                    check = OPTIONAL_BY_CONDITION[(name, number)]
                    cells.append(
                        judge_optional_check(
                            check,
                            has,
                            *states[check],
                            product.defers.get((name, number)),
                            product.record_error,
                            testing[1],
                        )
                    )
            rows.append((name, str(number), cells[0], cells[1]))
        if unseen:
            rows.append((name, _span(unseen), (UNKNOWN, "見ていない"), (UNKNOWN, "見ていない")))
    for name, number in product.defers:
        if (name, number) not in JUDGED:
            notes.append(f"{RECORD}: {name} {number} の見送りは、この点検では見ていない")
        elif not any(number in (conditions or {}).get(name, set()) for conditions in bases.values()):
            missing = "採用した版にも最新の版にも無い条件を指している"
            if bases["adopted"] is None:
                missing = "最新の版に無い条件を指している (採用した版は分からない)"
            notes.append(f"{RECORD}: {name} {number} の見送りは、{missing}")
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
        tags = get_all(api, f"repos/{CATALOG_REPO}/tags", None)
    except ApiError:
        return None
    names = [t.get("name") for t in tags if isinstance(t, dict)]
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
            if not isinstance(branch, str) or not branch:
                raise ApiError("default branch を読めない")
            head = api.get_json(f"repos/{repo}/commits/{urllib.parse.quote(branch, safe='')}")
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
