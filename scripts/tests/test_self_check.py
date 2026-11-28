"""scripts/self_check.py の test。標準 library の unittest で走らせる。

python3 -I -B -m unittest discover -s scripts/tests -v
"""

from __future__ import annotations

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import self_check  # noqa: E402

SHA = "3d3c42e5aac5ba805825da76410c181273ba90b1"


class UsesErrorTest(unittest.TestCase):
    def test_full_sha_with_version_comment_passes(self) -> None:
        self.assertIsNone(self_check.uses_error(f"actions/checkout@{SHA}", "v7.0.1"))

    def test_action_in_subdirectory_passes(self) -> None:
        self.assertIsNone(self_check.uses_error(f"owner/repo/actions/x@{SHA}", "v0.1.0"))

    def test_quoted_value_passes(self) -> None:
        self.assertIsNone(self_check.uses_error(f'"actions/checkout@{SHA}"', "v7.0.1"))

    def test_local_action_passes(self) -> None:
        self.assertIsNone(self_check.uses_error("./actions/x", None))

    def test_tag_ref_fails(self) -> None:
        self.assertIn("full SHA", self_check.uses_error("actions/checkout@v4", None))

    def test_short_sha_fails(self) -> None:
        self.assertIn("full SHA", self_check.uses_error("actions/checkout@3d3c42e", "v7"))

    def test_uppercase_sha_fails(self) -> None:
        self.assertIn("full SHA", self_check.uses_error(f"actions/checkout@{SHA.upper()}", "v7"))

    def test_missing_comment_fails(self) -> None:
        self.assertIn("版の comment", self_check.uses_error(f"actions/checkout@{SHA}", None))

    def test_non_version_comment_fails(self) -> None:
        self.assertIn("版の comment", self_check.uses_error(f"actions/checkout@{SHA}", "main"))

    def test_missing_ref_fails(self) -> None:
        self.assertIn("読めない", self_check.uses_error("actions/checkout", None))

    def test_docker_without_digest_fails(self) -> None:
        self.assertIn("digest", self_check.uses_error("docker://alpine:3", None))

    def test_docker_with_digest_passes(self) -> None:
        self.assertIsNone(self_check.uses_error("docker://alpine@sha256:" + "a" * 64, None))


class ScanUsesTest(unittest.TestCase):
    def test_counts_step_and_job_uses(self) -> None:
        text = (
            "jobs:\n"
            "  call:\n"
            f"    uses: owner/repo/.github/workflows/x.yml@{SHA} # v1.0.0\n"
            "  build:\n"
            "    steps:\n"
            f"      - uses: actions/checkout@{SHA} # v7.0.1\n"
        )
        self.assertEqual(self_check.scan_uses(text), ([], 2))

    def test_reports_line_number(self) -> None:
        text = "steps:\n  - run: echo\n  - uses: actions/checkout@v4\n"
        findings, count = self_check.scan_uses(text)
        self.assertEqual(count, 1)
        self.assertEqual([number for number, _ in findings], [3])

    def test_hash_without_space_is_part_of_ref(self) -> None:
        findings, _ = self_check.scan_uses(f"- uses: actions/checkout@{SHA}#v7.0.1\n")
        self.assertEqual(len(findings), 1)
        self.assertIn("full SHA", findings[0][1])

    def test_flow_style_is_rejected(self) -> None:
        findings, count = self_check.scan_uses("steps:\n  - {uses: actions/checkout@v4}\n")
        self.assertEqual(count, 0)
        self.assertIn("読めない", findings[0][1])

    def test_empty_value_is_rejected(self) -> None:
        findings, count = self_check.scan_uses("  - uses:\n")
        self.assertEqual(count, 0)
        self.assertEqual(len(findings), 1)

    def test_comment_lines_and_similar_keys_are_ignored(self) -> None:
        text = "# uses: actions/checkout@v4\nexcuses: 1\nuses_count: 2\n"
        self.assertEqual(self_check.scan_uses(text), ([], 0))


class JsonErrorTest(unittest.TestCase):
    def test_valid_json_passes(self) -> None:
        self.assertIsNone(self_check.json_error('{"required_checks": ["self-check"]}'))

    def test_invalid_json_fails(self) -> None:
        self.assertIn("読めない", self_check.json_error('{"a": }'))

    def test_duplicate_key_fails(self) -> None:
        self.assertIn("重複", self_check.json_error('{"a": 1, "a": 2}'))


class RunTest(unittest.TestCase):
    def _run(self, files: dict[str, str]) -> tuple[int, str]:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path, text in files.items():
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text, encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = self_check.run(root, list(files))
        return code, output.getvalue()

    def _workflow(self, ref: str) -> str:
        return f"jobs:\n  a:\n    steps:\n      - uses: actions/checkout@{ref} # v7.0.1\n"

    def test_clean_repo_passes(self) -> None:
        code, output = self._run(
            {
                ".github/workflows/ci.yml": self._workflow(SHA),
                ".github/repo-baseline.json": '{"required_checks": ["self-check"]}',
                "README.md": "uses: not-scanned@v1\n",
            }
        )
        self.assertEqual(code, 0, output)
        self.assertIn("所見 0 件", output)

    def test_tag_pin_fails_with_annotation(self) -> None:
        code, output = self._run(
            {
                ".github/workflows/ci.yml": self._workflow("v7"),
                "a.json": "{}",
            }
        )
        self.assertEqual(code, 1)
        self.assertIn("::error file=.github/workflows/ci.yml,line=4::", output)

    def test_composite_action_is_scanned(self) -> None:
        code, output = self._run(
            {
                ".github/workflows/ci.yml": self._workflow(SHA),
                "actions/x/action.yml": "runs:\n  steps:\n    - uses: actions/setup-python@v5\n",
                "a.json": "{}",
            }
        )
        self.assertEqual(code, 1)
        self.assertIn("file=actions/x/action.yml,line=3", output)

    def test_nested_workflow_directory_is_not_scanned(self) -> None:
        code, output = self._run(
            {
                ".github/workflows/ci.yml": self._workflow(SHA),
                ".github/workflows/sub/x.yml": self._workflow("v7"),
                "a.json": "{}",
            }
        )
        self.assertEqual(code, 0, output)

    def test_no_workflow_fails(self) -> None:
        code, output = self._run({"a.json": "{}"})
        self.assertEqual(code, 1)
        self.assertIn("検査する対象が無い", output)

    def test_workflow_without_uses_fails(self) -> None:
        code, output = self._run(
            {".github/workflows/ci.yml": "jobs:\n  a:\n    steps:\n      - run: echo\n", "a.json": "{}"}
        )
        self.assertEqual(code, 1)
        self.assertIn("検査する対象が無い", output)

    def test_no_json_fails(self) -> None:
        code, output = self._run({".github/workflows/ci.yml": self._workflow(SHA)})
        self.assertEqual(code, 1)
        self.assertIn("JSON 0 件", output)

    def test_invalid_json_fails(self) -> None:
        code, output = self._run(
            {".github/workflows/ci.yml": self._workflow(SHA), "a.json": '{"a": 1, "a": 2}'}
        )
        self.assertEqual(code, 1)
        self.assertIn("::error file=a.json,line=1::", output)


class MainTest(unittest.TestCase):
    def test_rejects_arguments(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(self_check.main(["x"]), 2)


if __name__ == "__main__":
    unittest.main()
