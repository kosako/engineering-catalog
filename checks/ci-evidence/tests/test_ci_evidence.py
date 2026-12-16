"""checks/ci-evidence/ci_evidence.py の test。PyYAML と markdown-it-py が要る。

uv run --no-project --with pyyaml==6.0.2 --with markdown-it-py==4.2.0 -- python -I -B -m unittest discover -s checks/ci-evidence/tests -v

GitHub の API は作り物 (FakeApi) に替え、network を使わない。engineering-catalog の版は、一時の git の repo に
tag を切って作る (CI の checkout には tag が無いため)。中身はすべて作り物で、実在の product の名前を使わない。
"""

from __future__ import annotations

import base64
import contextlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ci_evidence  # noqa: E402

CREATED = datetime(2026, 11, 29, 5, 24, 15, tzinfo=timezone.utc)
TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
REPO = "example/product"
SHA = "a" * 40
OTHER_SHA = "b" * 40

TESTING_DOC = """# testing.ci-test-evidence

## 満たす条件

1. test を走らせる。
2. 結果を残す。
3. 0 件を合格にしない。
4. 全部 skip を合格にしない。
5. 別の commit の run を使わない。
"""

LINT_V1 = """# quality.lint-format

## 満たす条件

1. lint を走らせる。
2. 同じ版の道具。
3. 共通の規則。
"""

LINT_V2 = LINT_V1 + "4. 整形の検査を走らせる。\n"
LINT_V3 = LINT_V1 + "4. (外した: v0.3.0) 整形の検査を走らせる。\n"

TYPE_DOC = """# quality.type-check

## 満たす条件

1. 型の検査を走らせる。
2. 同じ版の道具。
3. 本体の全部。
"""

ACTION = """name: python-uv-ci
inputs:
  format-check:
    default: "{default}"
  pytest-args:
    default: "-q"
runs:
  using: composite
  steps: []
"""


def _git(root: Path, *args: str) -> str:
    env = {
        **os.environ,
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }
    done = subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
        env=env,
    )
    return done.stdout.strip()


def make_catalog(
    directory: Path, versions: list[tuple[str, str, str]], type_checks: dict[str, str] | None = None
) -> dict[str, str]:
    """(tag, quality.lint-format の文書, 部品の format-check の既定) ごとに commit と tag を作り、tag → SHA を返す。

    type_checks は、型の検査を持つ版の、部品の type-check の既定。ここに無い版には、要求の文書も部品の入力も無い。
    """
    _git(directory, "init", "-q")
    shas = {}
    for tag, lint, default in versions:
        files = {
            "docs/requirements/README.md": "# 要求\n",
            "docs/requirements/testing.ci-test-evidence.md": TESTING_DOC,
            "docs/requirements/quality.lint-format.md": lint,
            "actions/python-uv-ci/action.yml": ACTION.format(default=default),
        }
        if tag in (type_checks or {}):
            files["docs/requirements/quality.type-check.md"] = TYPE_DOC
            files["actions/python-uv-ci/action.yml"] = files["actions/python-uv-ci/action.yml"].replace(
                "  pytest-args:", f'  type-check:\n    default: "{type_checks[tag]}"\n  pytest-args:'
            )
        for path, text in files.items():
            (directory / path).parent.mkdir(parents=True, exist_ok=True)
            (directory / path).write_text(text, encoding="utf-8")
        _git(directory, "add", "-A")
        _git(directory, "commit", "-q", "-m", tag)
        _git(directory, "tag", tag)
        shas[tag] = _git(directory, "rev-parse", "HEAD")
    return shas


def ci_yml(pin: str, format_check: str | None = None, type_check: str | None = None) -> str:
    text = (
        "name: CI\njobs:\n  test:\n    steps:\n"
        f"      - uses: actions/checkout@{'c' * 40}\n"
        f"      - uses: kosako/engineering-catalog/actions/python-uv-ci@{pin}\n"
    )
    inputs = {"format-check": format_check, "type-check": type_check}
    written = "".join(f"          {name}: {value}\n" for name, value in inputs.items() if value is not None)
    return text + (f"        with:\n{written}" if written else "")


def junit_zip(tests: int, skipped: int, member: str = "junit.xml", extra: str = "") -> bytes:
    xml = (
        f'<?xml version="1.0" encoding="utf-8"?>{extra}<testsuites name="pytest tests">'
        f'<testsuite name="pytest" errors="0" failures="0" skipped="{skipped}" tests="{tests}"></testsuite>'
        "</testsuites>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(member, xml)
    return buffer.getvalue()


def _content(text: str) -> dict:
    return {"type": "file", "encoding": "base64", "content": base64.b64encode(text.encode("utf-8")).decode()}


class FakeApi:
    def __init__(self) -> None:
        self.json: dict[str, object] = {}
        self.bytes: dict[str, bytes] = {}

    def get_json(self, path: str) -> object:
        if path not in self.json:
            raise ci_evidence.NotFound(path)
        value = self.json[path]
        if isinstance(value, Exception):
            raise value
        return value

    def get_bytes(self, path: str, limit: int) -> bytes:
        if path not in self.bytes:
            raise ci_evidence.NotFound(path)
        return self.bytes[path]


CHECKS = f"repos/{REPO}/commits/{SHA}/check-runs?check_name=test&filter=latest"
RUNS = f"repos/{REPO}/actions/runs?head_sha={SHA}"
ARTIFACTS = f"repos/{REPO}/actions/runs/12/artifacts"
TAGS = "repos/kosako/engineering-catalog/tags"


def page(path: str, number: int = 1) -> str:
    separator = "&" if "?" in path else "?"
    return f"{path}{separator}per_page=100&page={number}"


def product_api(
    ci: str,
    answers: str | None = None,
    record: str | None = None,
    conclusion: str = "success",
    status: str = "completed",
    zip_data: bytes | None = None,
    retention_days: int = 14,
    expired: bool = False,
    run_head: str = SHA,
    remote_tags: list[str] | None = None,
    size: int | None = None,
    run_path: str = ".github/workflows/ci.yml",
    artifact_created: datetime | None = None,
) -> FakeApi:
    api = FakeApi()
    base = f"repos/{REPO}/contents"
    api.json[f"{base}/.github/workflows/ci.yml?ref={SHA}"] = _content(ci)
    if answers is not None:
        api.json[f"{base}/.copier-answers.yml?ref={SHA}"] = _content(answers)
    if record is not None:
        api.json[f"{base}/.github/engineering-catalog.yaml?ref={SHA}"] = _content(record)
    check = {
        "head_sha": SHA,
        "status": status,
        "conclusion": conclusion,
        "check_suite": {"id": 7},
        "started_at": (CREATED - timedelta(minutes=1)).strftime(TIME_FORMAT),
        "completed_at": (CREATED + timedelta(seconds=10)).strftime(TIME_FORMAT),
    }
    api.json[page(CHECKS)] = {"total_count": 1, "check_runs": [check]}
    runs = [
        {"id": 11, "check_suite_id": 6, "head_sha": SHA, "path": "dynamic/dependabot/dependabot-updates"},
        {"id": 12, "check_suite_id": 7, "head_sha": run_head, "path": run_path},
    ]
    api.json[page(RUNS)] = {"total_count": 2, "workflow_runs": runs}
    zip_bytes = zip_data if zip_data is not None else junit_zip(2329, 0)
    artifact = {
        "id": 99,
        "name": "python-uv-ci-junit-test",
        "expired": expired,
        "size_in_bytes": len(zip_bytes) if size is None else size,
        "created_at": (artifact_created or CREATED).strftime(TIME_FORMAT),
        "expires_at": ((artifact_created or CREATED) + timedelta(days=retention_days, seconds=-1)).strftime(TIME_FORMAT),
        "workflow_run": {"id": 12, "head_sha": run_head},
    }
    api.json[page(ARTIFACTS)] = {"total_count": 1, "artifacts": [artifact]}
    api.bytes["repos/example/product/actions/artifacts/99/zip"] = zip_bytes
    api.json[page(TAGS)] = [{"name": t} for t in (remote_tags if remote_tags is not None else ["v0.1.0", "v0.2.0"])]
    return api


RECORD = """schema_version: 1
exceptions:
  - requirement: quality.lint-format
    condition: 4
    decision: defer
    reason: 整形を別の PR に分ける
    review_when: 2027-03-31
    issue: 42
"""

TYPE_RECORD = """schema_version: 1
exceptions:
  - requirement: quality.type-check
    condition: 1
    decision: defer
    reason: 今ある誤りを何本かの PR に分けて直す
    review_when: 2027-03-31
    issue: 43
"""

# 選定の記録の欄 (docs/technologies/README.md の「選定の記録の形」)。点検は読まない。
SELECTION = """selection:
  fit: 手元で 1 日 1 回動かす batch
  technologies:
    - id: example-store
      why: 利用者が 1 人で、1 台の中で読み書きが済むため
      alternatives: example-server と比べた。常駐の process が要るので選ばなかった
      review_when: 複数の machine から同時に書くようになったとき
      detail: docs/adr/0001-example-store.md
"""


class CheckerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.shas = make_catalog(self.root, [("v0.1.0", LINT_V1, "false"), ("v0.2.0", LINT_V2, "true")])
        self.catalog = ci_evidence.Catalog(self.root)

    def check(self, api: FakeApi, *extra: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ci_evidence.run([REPO, SHA, *extra], api=api, catalog=self.catalog)
        return code, out.getvalue(), err.getvalue()

    def row(self, output: str, condition: str) -> str:
        lines = [line for line in output.splitlines() if line.startswith(condition + " ")]
        self.assertEqual(len(lines), 1, output)
        return lines[0]


class VersionAndLintTest(CheckerTestCase):
    def test_before_adoption(self) -> None:
        # pin が v0.1.0 のまま。採用した版に条件 4 は無く、最新の版ではまだ取り込んでいない。
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.1.0"]), answers="_commit: v0.1.0\n"))
        self.assertEqual(code, 0, out)
        self.assertIn("採用した版 (部品の pin): v0.1.0", out)
        self.assertIn("最新の版 (手元の tag): v0.2.0", out)
        row = self.row(out, "quality.lint-format 4")
        self.assertIn("unknown (この版に無い条件)", row)
        self.assertIn("まだ取り込んでいない", row)
        self.assertNotIn("pass", row)

    def test_transition_with_record_is_defer(self) -> None:
        # 移る途中: ci.yml に見送りの 2 行を写し、記録もある。答えにはまだ format_check が無い。
        api = product_api(ci_yml(self.shas["v0.1.0"], '"false"'), answers="_commit: v0.1.0\n", record=RECORD)
        code, out, _ = self.check(api)
        self.assertEqual(code, 0, out)
        row = self.row(out, "quality.lint-format 4")
        self.assertIn("見送り (#42。合格に数えない)", row)
        self.assertNotIn("食い違い", out)

    def test_transition_without_record_fails(self) -> None:
        api = product_api(ci_yml(self.shas["v0.1.0"], "false"), answers="_commit: v0.1.0\n")
        code, out, _ = self.check(api)
        self.assertEqual(code, 1, out)
        self.assertIn("fail (記録の無い見送り", self.row(out, "quality.lint-format 4"))

    def test_adopted_and_formatting(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), answers="_commit: v0.2.0\nformat_check: true\n")
        code, out, _ = self.check(api)
        self.assertEqual(code, 0, out)
        row = self.row(out, "quality.lint-format 4")
        self.assertEqual(row.count("pass (整形の検査が走り、check が success)"), 2, row)

    def test_adopted_but_ci_failing(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), conclusion="failure")
        code, out, _ = self.check(api)
        self.assertEqual(code, 1, out)
        self.assertIn("fail (整形の検査は走るが", self.row(out, "quality.lint-format 4"))

    def test_record_without_opt_out_is_mismatch(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), record=RECORD)
        _, out, _ = self.check(api)
        self.assertIn("食い違い: 記録の file に見送りがある", self.row(out, "quality.lint-format 4"))

    def test_answer_and_ci_mismatch_is_noted(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), answers="_commit: v0.2.0\nformat_check: false\n")
        _, out, _ = self.check(api)
        self.assertIn("食い違い: .copier-answers.yml の format_check (false)", out)

    def test_template_and_pin_versions_are_shown_apart(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), answers="_commit: v0.1.0\n")
        _, out, _ = self.check(api)
        self.assertIn("template の版 (.copier-answers.yml): v0.1.0", out)
        self.assertIn("template の版 (v0.1.0) と部品の pin の版 (v0.2.0) が違う", out)

    def test_unknown_pin_is_error(self) -> None:
        code, out, _ = self.check(product_api(ci_yml("d" * 40)))
        self.assertEqual(code, 1, out)
        self.assertIn("に当たる版の tag が無い", out)
        self.assertIn("error (版が分からない)", self.row(out, "quality.lint-format 4"))

    def test_removed_condition_is_not_in_version(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        root = Path(directory.name)
        shas = make_catalog(root, [("v0.2.0", LINT_V2, "true"), ("v0.3.0", LINT_V3, "true")])
        api = product_api(ci_yml(shas["v0.2.0"]), remote_tags=["v0.3.0"])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ci_evidence.run([REPO, SHA], api=api, catalog=ci_evidence.Catalog(root))
        row = self.row(out.getvalue(), "quality.lint-format 4")
        self.assertTrue(row.rstrip().endswith("unknown (この版に無い条件)"), row)

    def test_stale_local_tags_are_noted(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), remote_tags=["v0.1.0", "v0.2.0", "v0.3.0"])
        _, out, _ = self.check(api)
        self.assertIn("手元の tag が古い (remote は v0.3.0)", out)

    def test_unseen_conditions_are_listed_in_order(self) -> None:
        _, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"])))
        names = [line.split("  ")[0] for line in out.splitlines() if line.startswith("quality.lint-format")]
        self.assertEqual(names, ["quality.lint-format 1〜3", "quality.lint-format 4"])
        self.assertIn("unknown (見ていない)", self.row(out, "quality.lint-format 1〜3"))


class TypeCheckTest(CheckerTestCase):
    """quality.type-check 1。v0.2.0 の部品は型の検査を持たず、v0.3.0 から既定で走らせる。"""

    ROW = "quality.type-check 1"

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        versions = [("v0.2.0", LINT_V2, "true"), ("v0.3.0", LINT_V2, "true")]
        self.shas = make_catalog(Path(directory.name), versions, {"v0.3.0": "true"})
        self.catalog = ci_evidence.Catalog(Path(directory.name))

    def test_version_without_the_check_is_not_adopted_yet(self) -> None:
        # 部品に入力が無い版は「読めない」(error) でなく、「まだ取り込んでいない」と出す。
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), remote_tags=["v0.3.0"]))
        self.assertEqual(code, 0, out)
        row = self.row(out, self.ROW)
        self.assertIn("unknown (この版に無い条件)", row)
        self.assertIn("unknown (まだ取り込んでいない (pin の版の部品は型の検査を走らせない))", row)

    def test_input_that_the_component_does_not_have_is_ignored(self) -> None:
        # GitHub は、部品に無い入力を知らせるだけで無視する。書いてあっても、走った・見送ったとは読まない。
        for value in ('"true"', '"false"', "${{ github.event_name == 'push' }}", "2027-02-29"):
            with self.subTest(value=value):
                api = product_api(ci_yml(self.shas["v0.2.0"], type_check=value), remote_tags=["v0.3.0"])
                code, out, _ = self.check(api)
                self.assertEqual(code, 0, out)
                self.assertIn("まだ取り込んでいない", self.row(out, self.ROW))
                self.assertNotIn("部品の入力 type-check", out)

    def test_other_commit_run_does_not_pass(self) -> None:
        api = product_api(ci_yml(self.shas["v0.3.0"]), run_head=OTHER_SHA, remote_tags=["v0.3.0"])
        code, out, _ = self.check(api)
        self.assertEqual(code, 1, out)
        self.assertNotIn("pass", self.row(out, self.ROW), out)

    def test_running_by_default_passes(self) -> None:
        api = product_api(ci_yml(self.shas["v0.3.0"]), answers="_commit: v0.3.0\ntype_check: true\n", remote_tags=["v0.3.0"])
        code, out, _ = self.check(api)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.row(out, self.ROW).count("pass (型の検査が走り、check が success)"), 2, out)
        self.assertIn("unknown (見ていない)", self.row(out, "quality.type-check 2〜3"))
        self.assertNotIn("食い違い", out)

    def test_failing_check_fails(self) -> None:
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.3.0"]), conclusion="failure", remote_tags=["v0.3.0"]))
        self.assertEqual(code, 1, out)
        self.assertIn("fail (型の検査は走るが", self.row(out, self.ROW))

    def test_recorded_opt_out_is_defer(self) -> None:
        ci = ci_yml(self.shas["v0.3.0"], type_check='"false"')
        api = product_api(ci, answers="_commit: v0.3.0\ntype_check: false\n", record=TYPE_RECORD, remote_tags=["v0.3.0"])
        code, out, _ = self.check(api)
        self.assertEqual(code, 0, out)
        self.assertEqual(self.row(out, self.ROW).count("unknown (見送り (#43。合格に数えない))"), 2, out)
        # 整形の検査は見送っていないので、型の検査の見送りに影響されない。
        self.assertIn("pass (整形の検査が走り", self.row(out, "quality.lint-format 4"))
        self.assertNotIn("食い違い", out)
        self.assertNotIn("この点検では見ていない", out)

    def test_opt_out_without_record_fails(self) -> None:
        # 整形の検査の記録があっても、型の検査の見送りの記録にはならない。
        ci = ci_yml(self.shas["v0.3.0"], '"false"', '"false"')
        code, out, _ = self.check(product_api(ci, record=RECORD, remote_tags=["v0.3.0"]))
        self.assertEqual(code, 1, out)
        self.assertIn("fail (記録の無い見送り (ci.yml で type-check が false))", self.row(out, self.ROW))
        self.assertIn("見送り (#42", self.row(out, "quality.lint-format 4"))

    def test_record_without_opt_out_is_mismatch(self) -> None:
        _, out, _ = self.check(product_api(ci_yml(self.shas["v0.3.0"]), record=TYPE_RECORD, remote_tags=["v0.3.0"]))
        self.assertIn("見送りがあるが、型の検査は走っている", self.row(out, self.ROW))

    def test_answer_and_ci_mismatch_is_noted(self) -> None:
        # 見送りの with: が部品の step に届いていない (競合の直し方を誤った) ときに気づける。
        api = product_api(
            ci_yml(self.shas["v0.3.0"]), answers="_commit: v0.3.0\ntype_check: false\n", remote_tags=["v0.3.0"]
        )
        _, out, _ = self.check(api)
        self.assertIn("食い違い: .copier-answers.yml の type_check (false) と、ci.yml で型の検査を走らせるか (true)", out)

    def test_unreadable_input_is_an_error(self) -> None:
        # 無い日付の形の値でも、例外で止まらずに読めない値として扱う。
        for value in ("${{ github.event_name == 'push' }}", "2027-02-29"):
            with self.subTest(value=value):
                ci = ci_yml(self.shas["v0.3.0"], type_check=value)
                code, out, _ = self.check(product_api(ci, remote_tags=["v0.3.0"]))
                self.assertEqual(code, 1, out)
                self.assertIn("error (型の検査を走らせるかを読めない)", self.row(out, self.ROW))
                self.assertIn("部品の入力 type-check が true か false でない", out)


class RecordForMissingConditionTest(CheckerTestCase):
    def test_defer_for_a_condition_in_neither_version_is_noted(self) -> None:
        # 手元の tag が古いときなど、どちらの版にも無い条件の見送りは、判定の行が無い。注意として出す。
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), record=TYPE_RECORD))
        self.assertEqual(code, 0, out)
        self.assertNotIn("quality.type-check 1  ", out)
        self.assertIn("quality.type-check 1 の見送りは、採用した版にも最新の版にも無い条件を指している", out)

    def test_unknown_adopted_version_is_said_so(self) -> None:
        # 採用した版が分からないときは、その版に条件が無いとは言わない。
        _, out, _ = self.check(product_api(ci_yml("d" * 40), record=TYPE_RECORD))
        self.assertIn("quality.type-check 1 の見送りは、最新の版に無い条件を指している (採用した版は分からない)", out)
        self.assertNotIn("採用した版にも最新の版にも無い", out)

    def test_defer_for_an_unseen_condition_is_noted(self) -> None:
        record = RECORD.replace("condition: 4", "condition: 1")
        _, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), record=record))
        self.assertIn("quality.lint-format 1 の見送りは、この点検では見ていない", out)


class FindingsTest(CheckerTestCase):
    """PR #19 の review の round 1 で見つかった、合格にしてはならない道筋。"""

    def test_expression_input_is_an_error(self) -> None:
        ci = ci_yml(self.shas["v0.2.0"], "${{ github.event_name == 'push' }}")
        code, out, _ = self.check(product_api(ci))
        self.assertEqual(code, 1, out)
        self.assertIn("error (整形の検査を走らせるかを読めない)", self.row(out, "quality.lint-format 4"))

    def test_bad_format_input_is_noted(self) -> None:
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"], '"yes"')))
        self.assertEqual(code, 1, out)
        self.assertIn("部品の入力 format-check が true か false でない (式は読まない): 'yes'", out)

    def test_unreadable_component_is_an_error(self) -> None:
        # 版は分かるのに部品を読めないときは、ci.yml に値が書いてあっても、走らせるかを決めない。
        with mock.patch.object(ci_evidence.Catalog, "component_inputs", return_value=None):
            for value in (None, '"true"', '"false"'):
                with self.subTest(value=value):
                    api = product_api(ci_yml(self.shas["v0.2.0"], value), record=RECORD)
                    code, out, _ = self.check(api)
                    self.assertEqual(code, 1, out)
                    self.assertIn("error (整形の検査を走らせるかを読めない)", self.row(out, "quality.lint-format 4"))

    def test_step_if_is_not_passed(self) -> None:
        ci = ci_yml(self.shas["v0.2.0"]) + "        if: github.event_name == 'push'\n"
        _, out, _ = self.check(product_api(ci))
        self.assertIn("unknown (check test の成否を、部品の結果とみなせない", self.row(out, "testing.ci-test-evidence 1"))
        self.assertNotIn("pass", self.row(out, "quality.lint-format 4"))

    def test_continue_on_error_is_not_passed(self) -> None:
        ci = ci_yml(self.shas["v0.2.0"]) + "        continue-on-error: true\n"
        _, out, _ = self.check(product_api(ci))
        self.assertIn("continue-on-error がある", self.row(out, "testing.ci-test-evidence 1"))
        self.assertNotIn("pass", self.row(out, "quality.lint-format 4"))

    def test_component_outside_test_job_is_not_passed(self) -> None:
        ci = ci_yml(self.shas["v0.2.0"]).replace("  test:\n", "  other:\n")
        _, out, _ = self.check(product_api(ci))
        self.assertIn("部品が job test に無い", self.row(out, "testing.ci-test-evidence 1"))

    def test_broken_record_is_an_error(self) -> None:
        for record in ("exceptions: [", "schema_version: 2\nexceptions: []\n", RECORD.replace("decision: defer", "decision: skip")):
            with self.subTest(record=record):
                code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), record=record))
                self.assertEqual(code, 1, out)
                self.assertIn("error (記録の file を読めない", self.row(out, "quality.lint-format 4"))

    def test_repeated_key_in_the_record_is_an_error(self) -> None:
        # PyYAML の既定では後の値だけが残り、前に書いた見送りが消えて合格になる。
        record = RECORD + "exceptions: []\n"
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), record=record))
        self.assertEqual(code, 1, out)
        self.assertEqual(self.row(out, "quality.lint-format 4").count("error (記録の file を読めない"), 2, out)
        self.assertIn("同じ key が 2 回ある mapping", out)

    def test_special_yaml_in_the_record_is_an_error(self) -> None:
        # 後の値だけが残る書き方や、変換できない値で、合格にも例外にもしない。
        for record in (
            RECORD.replace("    condition: 4\n", "    <<: {condition: 4, condition: 2}\n"),
            "schema_version: 1\nexceptions: !!map bad\n",
            RECORD.replace("2027-03-31", "!!timestamp 2027-02-29"),
            RECORD.replace("issue: 42", "issue: !!int x"),
            RECORD.replace("issue: 42", "issue: !!bool x"),
            RECORD.replace("issue: 42", "issue: !!int"),
            RECORD.replace("issue: 42", "issue: 0x_"),
            RECORD + "!!value exceptions: []\n",
            RECORD.replace("    condition: 4\n", "    !!merge []: {condition: 4, condition: 2}\n"),
            RECORD.replace("    issue: 42\n", "    issue: 42\n    1: a\n    0x1: b\n"),
        ):
            with self.subTest(record=record):
                code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), record=record))
                self.assertEqual(code, 1, out)
                self.assertEqual(self.row(out, "quality.lint-format 4").count("error (記録の file を読めない"), 2, out)

    def test_anchors_in_the_workflow_are_read(self) -> None:
        # GitHub Actions は anchor と alias を受け付けるので、ci.yml にあっても読む。
        ci = ci_yml(self.shas["v0.2.0"]).replace("  test:\n", "  other: &other\n    steps: []\n  again: *other\n  test:\n")
        code, out, _ = self.check(product_api(ci))
        self.assertEqual(code, 0, out)
        self.assertIn("pass", self.row(out, "quality.lint-format 4"))

    def test_impossible_date_in_the_record_does_not_stop_the_checker(self) -> None:
        record = RECORD.replace("2027-03-31", "2027-02-29")
        ci = ci_yml(self.shas["v0.2.0"], '"false"')
        code, out, _ = self.check(product_api(ci, record=record))
        self.assertEqual(code, 0, out)
        self.assertIn("見送り (#42", self.row(out, "quality.lint-format 4"))

    def test_other_commit_run_does_not_pass_artifact_conditions(self) -> None:
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), run_head=OTHER_SHA))
        self.assertEqual(code, 1, out)
        for number in ("2", "3", "4"):
            self.assertNotIn("pass", self.row(out, f"testing.ci-test-evidence {number}"), out)
        self.assertIn("fail", self.row(out, "testing.ci-test-evidence 5"))
        # check の成否を根拠にする条件も、別の commit の run では合格にしない。
        for condition in ("testing.ci-test-evidence 1", "quality.lint-format 4"):
            self.assertNotIn("pass", self.row(out, condition), out)

    def test_unfinished_check_does_not_pass(self) -> None:
        _, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), status="in_progress", conclusion=None))
        self.assertIn("終わっていない", self.row(out, "testing.ci-test-evidence 1"))
        for number in ("2", "3", "4"):
            self.assertNotIn("pass", self.row(out, f"testing.ci-test-evidence {number}"), out)

    def test_large_artifact_is_not_downloaded(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), size=ci_evidence.MAX_ZIP + 1)
        del api.bytes["repos/example/product/actions/artifacts/99/zip"]
        code, out, _ = self.check(api)
        self.assertEqual(code, 1, out)
        self.assertIn("上限", out)
        self.assertIn("error", self.row(out, "testing.ci-test-evidence 3"))

    def test_artifact_on_second_page_is_found(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]))
        first = api.json[page(ARTIFACTS)]["artifacts"][0]
        others = [{"id": n, "name": f"other-{n}", "workflow_run": {"id": 12, "head_sha": SHA}} for n in range(100)]
        api.json[page(ARTIFACTS, 1)] = {"total_count": 101, "artifacts": others}
        api.json[page(ARTIFACTS, 2)] = {"total_count": 101, "artifacts": [first]}
        code, out, _ = self.check(api)
        self.assertEqual(code, 0, out)
        self.assertIn("pass (2329 件)", self.row(out, "testing.ci-test-evidence 3"))

    def test_run_from_other_workflow_does_not_pass(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), run_path=".github/workflows/other.yml")
        _, out, _ = self.check(api)
        self.assertIn("ci.yml から動いていない", self.row(out, "testing.ci-test-evidence 1"))
        for number in ("2", "3", "4"):
            self.assertNotIn("pass", self.row(out, f"testing.ci-test-evidence {number}"), out)
        self.assertNotIn("pass", self.row(out, "quality.lint-format 4"))

    def test_artifact_from_earlier_attempt_does_not_pass(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), artifact_created=CREATED - timedelta(hours=3))
        _, out, _ = self.check(api)
        for number in ("2", "3", "4"):
            self.assertNotIn("pass", self.row(out, f"testing.ci-test-evidence {number}"), out)
        self.assertIn("最新の回", self.row(out, "testing.ci-test-evidence 2"))

    def test_pin_that_is_not_a_sha_does_not_pass(self) -> None:
        text = ci_yml("d" * 40).replace("d" * 40, "main")
        code, out, _ = self.check(product_api(text))
        self.assertEqual(code, 1, out)
        for condition in ("testing.ci-test-evidence 1", "quality.lint-format 4"):
            self.assertNotIn("pass", self.row(out, condition), out)

    def test_artifact_just_before_attempt_start_does_not_pass(self) -> None:
        # 採った check は CREATED の 1 分前に始まる。その 30 秒前の artifact は、前の回のもの。
        api = product_api(ci_yml(self.shas["v0.2.0"]), artifact_created=CREATED - timedelta(seconds=90))
        _, out, _ = self.check(api)
        for number in ("2", "3", "4"):
            self.assertNotIn("pass", self.row(out, f"testing.ci-test-evidence {number}"), out)

    def test_artifact_right_after_completion_is_used(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), artifact_created=CREATED + timedelta(seconds=40))
        _, out, _ = self.check(api)
        self.assertIn("pass (2329 件)", self.row(out, "testing.ci-test-evidence 3"))

    def test_unknown_pin_does_not_pass_lint4(self) -> None:
        code, out, _ = self.check(product_api(ci_yml("d" * 40, '"true"')))
        self.assertEqual(code, 1, out)
        row = self.row(out, "quality.lint-format 4")
        self.assertNotIn("pass", row)
        self.assertIn("部品の pin の版が分からない", self.row(out, "testing.ci-test-evidence 1"))

    def test_unread_pages_do_not_pass(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]))
        api.json[page(ARTIFACTS)] = {"total_count": 3, "artifacts": api.json[page(ARTIFACTS)]["artifacts"]}
        code, out, _ = self.check(api)
        self.assertEqual(code, 1, out)
        self.assertIn("一覧の数が合わない", out)
        self.assertNotIn("pass", self.row(out, "testing.ci-test-evidence 3"))


class TestingEvidenceTest(CheckerTestCase):
    def test_zero_tests_fail(self) -> None:
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), zip_data=junit_zip(0, 0)))
        self.assertEqual(code, 1)
        self.assertIn("fail (test が 0 件)", self.row(out, "testing.ci-test-evidence 3"))
        self.assertIn("fail (test が 0 件)", self.row(out, "testing.ci-test-evidence 4"))

    def test_all_skipped_fails(self) -> None:
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), zip_data=junit_zip(5, 5)))
        self.assertEqual(code, 1)
        self.assertIn("pass (5 件)", self.row(out, "testing.ci-test-evidence 3"))
        self.assertIn("fail (全部 skip (5 件))", self.row(out, "testing.ci-test-evidence 4"))

    def test_other_commit_run_fails(self) -> None:
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), run_head=OTHER_SHA))
        self.assertEqual(code, 1)
        self.assertIn("fail (run の commit が、見る commit と違う)", self.row(out, "testing.ci-test-evidence 5"))

    def test_no_check_is_unknown(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]))
        api.json[page(CHECKS)] = {"total_count": 0, "check_runs": []}
        code, out, _ = self.check(api)
        self.assertEqual(code, 0, out)
        self.assertIn("unknown (check test が無い)", self.row(out, "testing.ci-test-evidence 1"))
        for number in ("2", "3", "4", "5"):
            self.assertIn("unknown (この commit の run が無い)", self.row(out, f"testing.ci-test-evidence {number}"))

    def test_unfinished_run_without_artifact_is_unknown(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]), status="in_progress", conclusion=None)
        api.json[page(ARTIFACTS)] = {"total_count": 0, "artifacts": []}
        code, out, _ = self.check(api)
        self.assertEqual(code, 0, out)
        for number in ("2", "3", "4"):
            self.assertIn("unknown (run が終わっていない)", self.row(out, f"testing.ci-test-evidence {number}"))

    def test_expired_artifact_is_unknown(self) -> None:
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), expired=True))
        self.assertEqual(code, 0, out)
        self.assertIn("unknown (artifact の保存期間 (14 日) が過ぎた)", self.row(out, "testing.ci-test-evidence 2"))
        self.assertIn("unknown (test の結果が無い", self.row(out, "testing.ci-test-evidence 3"))

    def test_short_retention_fails(self) -> None:
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), retention_days=7))
        self.assertEqual(code, 1)
        self.assertIn("fail (artifact が 7.0 日しか残らない)", self.row(out, "testing.ci-test-evidence 2"))

    def test_doctype_is_rejected(self) -> None:
        bad = junit_zip(1, 0, extra='<!DOCTYPE x [<!ENTITY a "b">]>')
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), zip_data=bad))
        self.assertEqual(code, 1)
        self.assertIn("DOCTYPE か ENTITY がある", out)
        self.assertIn("error (test の結果を読めない)", self.row(out, "testing.ci-test-evidence 3"))

    def test_zip_without_junit_is_error(self) -> None:
        bad = junit_zip(1, 0, member="other.xml")
        code, out, _ = self.check(product_api(ci_yml(self.shas["v0.2.0"]), zip_data=bad))
        self.assertEqual(code, 1)
        self.assertIn("artifact に junit.xml が無い", out)

    def test_ambiguous_checks_are_not_passed(self) -> None:
        api = product_api(ci_yml(self.shas["v0.2.0"]))
        run = {"head_sha": SHA, "status": "completed", "conclusion": "success", "check_suite": {"id": 7}}
        api.json[page(CHECKS)] = {"total_count": 2, "check_runs": [run, dict(run)]}
        code, out, _ = self.check(api)
        self.assertEqual(code, 1, out)
        self.assertIn("check test が 2 個あり", out)
        self.assertIn("error", self.row(out, "testing.ci-test-evidence 1"))


class ParseTest(unittest.TestCase):
    def test_parse_junit_counts_only(self) -> None:
        xml = b'<testsuite tests="3" skipped="1" failures="1" errors="0"><testcase name="secret"/></testsuite>'
        self.assertEqual(
            ci_evidence.parse_junit(xml), {"tests": 3, "skipped": 1, "failures": 1, "errors": 0}
        )

    def test_parse_junit_rejects_bad_numbers(self) -> None:
        with self.assertRaises(ValueError):
            ci_evidence.parse_junit(b'<testsuite tests="x"/>')

    def test_to_bool(self) -> None:
        self.assertIs(ci_evidence.to_bool("false"), False)
        self.assertIs(ci_evidence.to_bool(False), False)
        self.assertIs(ci_evidence.to_bool("true"), True)
        self.assertIsNone(ci_evidence.to_bool("yes"))

    def test_two_component_steps_are_noted(self) -> None:
        text = ci_yml("a" * 40) + f"      - uses: kosako/engineering-catalog/actions/python-uv-ci@{'a' * 40}\n"
        product = ci_evidence.read_product(text, None, None)
        self.assertIsNone(product.pin)
        self.assertIn("1 つではない (2 個)", product.problems[0])

    def test_record_without_issue_is_an_error(self) -> None:
        product = ci_evidence.read_product(ci_yml("a" * 40), None, RECORD.replace("    issue: 42\n", ""))
        self.assertIn("戻す Issue の番号が無い", product.problems[0])
        self.assertTrue(product.record_error)
        self.assertEqual(product.defers, {})

    def test_selection_in_record_is_not_read(self) -> None:
        # 選定の記録 (selection) は読まない。形が正しくても、選定の記録として誤りでも、結果は変わらない。
        selections = (
            SELECTION,
            "selection: 3\n",
            "selection: [a, b]\n",
            "selection:\n  technologies: 一覧でない\n",
            "selection:\n  technologies:\n    - 3\n",
        )
        for selection in selections:
            with self.subTest(selection=selection):
                only = "schema_version: 1\n" + selection + "exceptions: []\n"
                without_defer = ci_evidence.read_product(ci_yml("a" * 40), None, only)
                self.assertFalse(without_defer.record_error)
                self.assertEqual(without_defer.problems, [])
                self.assertEqual(without_defer.defers, {})
                with_defer = ci_evidence.read_product(ci_yml("a" * 40), None, RECORD + selection)
                self.assertFalse(with_defer.record_error)
                self.assertEqual(with_defer.problems, [])
                self.assertEqual(list(with_defer.defers), [("quality.lint-format", 4)])

    def test_selection_without_exceptions_is_an_error(self) -> None:
        # 選定の記録だけを書くときも、exceptions: [] が要る。
        product = ci_evidence.read_product(ci_yml("a" * 40), None, "schema_version: 1\n" + SELECTION)
        self.assertTrue(product.record_error)
        self.assertIn("exceptions の一覧を持つ形でない", product.problems[0])

    def test_parse_junit_rejects_utf16_doctype(self) -> None:
        xml = '<?xml version="1.0" encoding="utf-16"?><!DOCTYPE x [<!ENTITY a "b">]><testsuite tests="1"/>'
        with self.assertRaises(ValueError) as caught:
            ci_evidence.parse_junit(xml.encode("utf-16"))
        self.assertIn("DOCTYPE か ENTITY", str(caught.exception))

    def test_parse_junit_reads_utf16_without_doctype(self) -> None:
        xml = '<?xml version="1.0" encoding="utf-16"?><testsuite tests="2" skipped="1"/>'
        self.assertEqual(ci_evidence.parse_junit(xml.encode("utf-16"))["tests"], 2)

    def test_parse_junit_counts_only_top_level_suites(self) -> None:
        xml = b'<testsuites><testsuite tests="2"><testsuite tests="5"/></testsuite><testsuite tests="1"/></testsuites>'
        self.assertEqual(ci_evidence.parse_junit(xml)["tests"], 3)


class ReadLimitedTest(unittest.TestCase):
    def test_stops_when_output_exceeds_limit(self) -> None:
        command = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'x' * 300000)"]
        with self.assertRaises(ci_evidence.ApiError) as caught:
            ci_evidence.read_limited(command, 1000)
        self.assertIn("大きすぎる", str(caught.exception))

    def test_reads_small_output(self) -> None:
        command = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'ok')"]
        self.assertEqual(ci_evidence.read_limited(command, 1000), b"ok")

    def test_failure_is_an_error(self) -> None:
        command = [sys.executable, "-c", "import sys; sys.stderr.write('HTTP 404: Not Found'); sys.exit(1)"]
        with self.assertRaises(ci_evidence.NotFound):
            ci_evidence.read_limited(command, 1000)

    def test_timeout_is_an_error(self) -> None:
        command = [sys.executable, "-c", "import time; time.sleep(30)"]
        with self.assertRaises(ci_evidence.ApiError) as caught:
            ci_evidence.read_limited(command, 1000, timeout=0.5)
        self.assertIn("秒の内に終わらない", str(caught.exception))


class GetAllTest(unittest.TestCase):
    def test_reads_every_page(self) -> None:
        api = FakeApi()
        api.json[page(ARTIFACTS, 1)] = {"total_count": 101, "artifacts": [{"id": n} for n in range(100)]}
        api.json[page(ARTIFACTS, 2)] = {"total_count": 101, "artifacts": [{"id": 100}]}
        self.assertEqual(len(ci_evidence.get_all(api, ARTIFACTS, "artifacts")), 101)

    def test_count_mismatch_is_an_error(self) -> None:
        api = FakeApi()
        api.json[page(ARTIFACTS, 1)] = {"total_count": 5, "artifacts": [{"id": 1}]}
        with self.assertRaises(ci_evidence.ApiError):
            ci_evidence.get_all(api, ARTIFACTS, "artifacts")

    def test_too_many_pages_is_an_error(self) -> None:
        api = FakeApi()
        for number in range(1, ci_evidence.MAX_PAGES + 1):
            api.json[page(TAGS, number)] = [{"name": "x"}] * 100
        with self.assertRaises(ci_evidence.ApiError):
            ci_evidence.get_all(api, TAGS, None)


class UsageTest(unittest.TestCase):
    def test_rejects_bad_arguments(self) -> None:
        for argv in ([], ["-x"], ["not a repo"], [REPO, "abc"], [REPO, SHA, "extra"]):
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(ci_evidence.run(argv, api=FakeApi()), 2, argv)

    def test_missing_ci_file_exits_2(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(ci_evidence.run([REPO, SHA], api=FakeApi()), 2)
        self.assertIn("ci.yml が無い", err.getvalue())


if __name__ == "__main__":
    unittest.main()
