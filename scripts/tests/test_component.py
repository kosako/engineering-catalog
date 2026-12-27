"""component.py が、呼び出し側の環境変数のうち、見本の道具に要らないものを step に渡さないことを見る。"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import yaml
from component import run_component

WITHHELD = {"VIRTUAL_ENV", "GH_TOKEN", "GITHUB_TOKEN"}


class RunComponentTest(unittest.TestCase):
    def test_withheld_variables_do_not_reach_the_steps(self) -> None:
        # compgen -e は、環境変数の名前だけを出す。値は出さない。
        spec = {"inputs": {}, "runs": {"steps": [{"name": "Show", "run": "compgen -e; exit 1"}]}}
        with tempfile.TemporaryDirectory() as directory:
            action = Path(directory)
            (action / "action.yml").write_text(yaml.safe_dump(spec), encoding="utf-8")
            with mock.patch.dict(os.environ, dict.fromkeys(WITHHELD | {"KEPT"}, "sample")):
                stopped, output = run_component(action, action, {})
        names = set(output.split())
        self.assertEqual(stopped, "Show")
        self.assertIn("KEPT", names)
        self.assertEqual(names & WITHHELD, set())


if __name__ == "__main__":
    unittest.main()
