"""Tests for the Compiler-side SR-031 bridge fixture builder.

This fixture exists only so the Compiler CI can consume a valid, non-G3PP
Schema-only `/2` bridge package on Linux. It is NOT SR-031 product acceptance.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = ROOT / "tests"
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

import sr031_compiler_bridge_fixture as fixture  # noqa: E402
import sr031_schema_only_package as bridge  # noqa: E402


class CompilerBridgeFixtureTest(unittest.TestCase):
    def test_builds_consumable_shape(self):
        with tempfile.TemporaryDirectory(prefix="sr031-compiler-bridge-test-") as tmp:
            out = Path(tmp) / "package"
            report = fixture.build_package(out)
            self.assertEqual(report["status"], "PASS")
            manifest = json.loads((out / "package.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["apiVersion"], "connectionagent.io/interface-package/2")
            self.assertEqual(manifest["publisher"]["kind"], "3gpp-common")
            self.assertEqual(len(manifest["exports"]), 1)
            export = manifest["exports"][0]
            self.assertEqual(export["dialect"], "openapi-3.0")
            self.assertEqual(export["path"], "openapi-source/standard/root.yaml")
            self.assertEqual(export["pointer"], "#/components/schemas/Top")
            self.assertEqual(len(manifest["files"]), 2)
            bridge.assert_no_forbidden_fields(manifest)
            bridge.validate_interface_package(manifest)

    def test_refs_are_same_directory(self):
        root_text = (fixture.FIXTURE / "standard/root.yaml").read_text(encoding="utf-8")
        ref_lines = [line for line in root_text.splitlines() if "$ref:" in line and "#/components" in line]
        self.assertTrue(ref_lines)
        for line in ref_lines:
            self.assertNotIn("../", line)
            self.assertNotIn("./", line)
        self.assertIn("TS29571_CommonData.yaml#/components/schemas/RefToBinaryData", root_text)


if __name__ == "__main__":
    unittest.main()
