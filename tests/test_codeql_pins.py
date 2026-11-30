"""Verify that coupled CodeQL actions stay on one immutable release."""

from __future__ import annotations

import re
import unittest
from pathlib import Path
from typing import Any

import yaml


def codeql_references(workflow: dict[str, Any]) -> list[tuple[str, str]]:
    """Return CodeQL action names and refs from parsed workflow steps."""
    references = []
    for job in workflow.get("jobs", {}).values():
        for step in job.get("steps", []):
            if not isinstance(step, dict):
                continue
            uses = step.get("uses")
            if not isinstance(uses, str) or not uses.casefold().startswith(
                "github/codeql-action/"
            ):
                continue
            name, separator, ref = uses.rpartition("@")
            if separator:
                references.append((name.split("/", 2)[2], ref))
    return references


class CodeQLPinTests(unittest.TestCase):
    """Reject independent component updates and mutable CodeQL references."""

    def test_one_immutable_release(self) -> None:
        """Require init, analyze, and any other CodeQL actions to share a commit."""
        directory = Path(__file__).resolve().parents[1] / ".github/workflows"
        files = [*directory.glob("*.yaml"), *directory.glob("*.yml")]
        references = [
            reference
            for path in files
            for reference in codeql_references(yaml.safe_load(path.read_text()))
        ]
        self.assertTrue({"init", "analyze"} <= {name for name, _ in references})
        self.assertTrue(all(re.fullmatch(r"[0-9a-f]{40}", ref) for _, ref in references))
        self.assertEqual(len({ref for _, ref in references}), 1)

    def test_flow_mappings_anchors_and_escapes_are_detected(self) -> None:
        """Parse CodeQL refs in flow mappings, aliases, and escaped YAML scalars."""
        workflow = yaml.safe_load(
            r"""jobs:
  scan:
    steps:
      - {uses: &upload "github/codeql-action/upload-sarif@v4"}
      - {uses: *upload}
      - {"\u0075ses": "github/codeql\u002daction/upload-sarif@v4"}
      - {uses: "GitHub/codeql-action/upload-sarif@v4"}
"""
        )
        self.assertEqual(
            codeql_references(workflow),
            [("upload-sarif", "v4")] * 4,
        )

    def test_repository_matching_preserves_action_path_and_ref(self) -> None:
        """Normalize the repository identity without modifying path or ref casing."""
        workflow = {
            "jobs": {"scan": {"steps": [{"uses": "GitHub/CodeQL-Action/Upload-SARIF@AbC"}]}}
        }
        self.assertEqual(codeql_references(workflow), [("Upload-SARIF", "AbC")])
