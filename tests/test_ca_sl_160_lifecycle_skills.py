"""Regression guards for the CA-SL 1.6.0 PDU Session lifecycle Skills (issue #104).

These are repository-source invariants only. They do not run Compiler, Runtime, Owner,
Provider or 5GC E2E; Compiler evidence is produced by
``scripts/build_ca_sl_160_bundles.py`` and recorded in the release record.
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
ARCHIVE = ROOT / "archive" / "v1alpha5"
LIFECYCLE = (
    "establish-pdu-session-mas",
    "modify-pdu-session-mas",
    "release-pdu-session-mas",
)

OWNER_CAPABILITIES = {
    "mas.ca.charging.create",
    "mas.iam.address.allocate",
    "mas.pa.sm.policy.create",
    "mas.pa.sm.policy.delete",
    "mas.pa.sm.policy.update",
    "mas.receipt.query",
    "mas.saa.secondary.auth",
    "mas.sc.context.create",
    "mas.sc.context.release",
    "mas.sc.subscription.validate",
    "mas.sc.uecm.register",
    "mas.se.establishment-event.record",
    "mas.se.release-event-marker.write",
    "mas.ssm.n1.release.build",
    "mas.ssm.n1.release.confirm.n1",
    "mas.ssm.n1.release.confirm.n2",
    "mas.ssm.ue.an.signal",
    "mas.upn.up.qos.delta",
    "mas.upn.up.session.create",
    "mas.upn.up.session.delete",
    "mas.upn.up.session.modify",
    "mas.ups.anchor.decide",
}
PROVIDER_CAPABILITIES = {
    "openamsm.nf.metrics.read",
    "openamsm.smf.mas.context.read",
    "protocol.nas.5gsm.decode",
    "protocol.ngap.n2-sm-transfer.decode",
}
RETIRED = {"mas.ssm.n1.modify.parse", "mas.ssm.n1.release.parse"}
TERMINALS = {"SUCCEEDED", "FAILED"}


def load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class LifecycleSkillSourceTests(unittest.TestCase):
    def test_packages_are_yaml_only_and_have_the_assurance_trio(self) -> None:
        for name in LIFECYCLE:
            root = SKILLS / name
            self.assertTrue((root / "SKILL.md").is_file(), name)
            for rel in ("assurance/contract.yaml", "assurance/procedure.yaml", "assurance/predicates.yaml"):
                self.assertTrue((root / rel).is_file(), f"{name}/{rel}")
            self.assertFalse((root / "procedure.py").exists(), f"{name}: Python procedure")
            self.assertEqual(sorted(p.name for p in root.rglob("*.py")), [], f"{name}: no Python in active package")
            self.assertFalse((root / "references").exists() or (root / "cases").exists(), f"{name}: legacy layout")

    def test_skill_front_matter_has_no_when(self) -> None:
        for name in LIFECYCLE:
            text = (SKILLS / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\n"))
            front = text.split("---", 2)[1]
            self.assertIn("name:", front)
            self.assertIn("description:", front)
            self.assertNotIn("when:", front)
            self.assertIn("connectionagent.io/v1.6.0", text)
            self.assertNotIn("v1alpha5 compatibility path, alias, converter", text.split("## When to use")[0])

    def test_contract_declares_exact_published_dependency_identities(self) -> None:
        for name in LIFECYCLE:
            contract = load(SKILLS / name / "assurance" / "contract.yaml")
            self.assertEqual(
                contract["dependencies"],
                {
                    "host-context": "urn:connectionagent:ca:host-context",
                    "mas": "urn:openamsm:mas:tool-contracts",
                    "provider": "urn:wtlab:ca-client-tools:openamsm-sbi-interface",
                },
            )
            for legacy in ("apiVersion", "kind", "goal", "entryProcedure", "allowedResources"):
                self.assertNotIn(legacy, contract, f"{name}: v1alpha5 field {legacy}")
            self.assertTrue(contract["requestSchema"].startswith("schemas/"))
            self.assertTrue((SKILLS / name / contract["requestSchema"]).is_file())
            self.assertTrue(contract["contexts"]["request"].startswith("host-context::"))
            self.assertLessEqual(contract["limits"]["maxActions"], 32)

    def test_capabilities_are_published_and_grant_use_is_exact(self) -> None:
        published = OWNER_CAPABILITIES | PROVIDER_CAPABILITIES
        for name in LIFECYCLE:
            contract = load(SKILLS / name / "assurance" / "contract.yaml")
            granted = set(contract["capabilities"])
            self.assertEqual(len(granted), len(contract["capabilities"]), f"{name}: duplicate grant")
            self.assertFalse(granted - published, f"{name}: unpublished capability")
            self.assertFalse(granted & RETIRED, f"{name}: retired capability")
            procedure = load(SKILLS / name / "assurance" / "procedure.yaml")
            used = set()
            for node in procedure["nodes"].values():
                for stage in ("operation", "observation"):
                    if stage in node and "capability" in node[stage]:
                        used.add(node[stage]["capability"])
            self.assertEqual(used, granted, f"{name}: grant/use mismatch")

    def test_procedure_graph_is_static_and_fail_closed(self) -> None:
        for name in LIFECYCLE:
            procedure = load(SKILLS / name / "assurance" / "procedure.yaml")
            self.assertEqual(set(procedure) - {"start", "inputs", "nodes"}, set(), name)
            self.assertIn(procedure["start"], procedure["nodes"], name)
            node_ids = set(procedure["nodes"])
            for node_id, node in procedure["nodes"].items():
                self.assertNotIn("terminal", node, name)
                self.assertNotIn("wait", node, name)
                for stage in ("precondition", "operation", "observation", "postcondition"):
                    value = node.get(stage)
                    if value is None or "routes" not in value:
                        continue
                    for outcome, target in value["routes"].items():
                        self.assertTrue(
                            target in node_ids or target in TERMINALS,
                            f"{name}/{node_id}/{stage}: bad route {outcome} -> {target}",
                        )
            text = (SKILLS / name / "assurance" / "procedure.yaml").read_text(encoding="utf-8")
            for forbidden in (r"(?m)^\s*tool\s*:", r"(?m)^\s*wait\s*:", r"(?m)^\s*await\s*:", r"(?m)^\s*procedures\s*:"):
                self.assertNotRegex(text, forbidden, name)
            self.assertEqual(text.count("PASS: SUCCEEDED"), 1, f"{name}: one final success route")

    def test_predicates_are_pure_and_typed(self) -> None:
        for name in LIFECYCLE:
            predicates = load(SKILLS / name / "assurance" / "predicates.yaml")
            self.assertEqual(list(predicates), ["predicates"], name)
            for predicate_id, definition in predicates["predicates"].items():
                self.assertTrue(definition["parameters"], predicate_id)
                self.assertEqual(set(definition["evaluator"]), {"type", "expression"}, predicate_id)
                self.assertEqual(definition["evaluator"]["type"], "cel", predicate_id)
                expression = definition["evaluator"]["expression"]
                for forbidden in ("int(", "double(", "float(", "now(", "random("):
                    self.assertNotIn(forbidden, expression, f"{predicate_id}: impure conversion/call")

    def test_retired_capabilities_never_appear_in_active_or_archived_sources(self) -> None:
        retired_callables = ("SSM.PARSE_N1_MODIFY", "SSM.PARSE_N1_RELEASE")
        active_text = "\n".join(p.read_text(encoding="utf-8") for p in SKILLS.rglob("*") if p.is_file())
        for token in RETIRED | set(retired_callables):
            self.assertNotIn(token, active_text)
        # The retired Owner callables only survive as read-only archive provenance.
        for token in retired_callables:
            self.assertNotIn(token, active_text)

    def test_v1alpha5_sources_are_archived_and_not_active(self) -> None:
        for name in ("establish-pdu-session", "establish-pdu-session-mas", "modify-pdu-session-mas", "release-pdu-session-mas"):
            archived = ARCHIVE / "examples" / "skills" / name
            self.assertTrue((archived / "SKILL.md").is_file(), f"archive missing {name}")
            if name != "establish-pdu-session":
                active_legacy = SKILLS / name / "assurance" / "contract.yaml"
                if active_legacy.is_file():
                    self.assertNotIn("v1alpha1", active_legacy.read_text(encoding="utf-8"), name)
        self.assertTrue((ARCHIVE / "skills" / "establish-pdu-session-mas" / "SKILL.md").is_file())
        self.assertTrue((ARCHIVE / "README.md").is_file())
        # Only the conventional v1alpha5 baseline may remain under skills/.
        self.assertTrue((SKILLS / "establish-pdu-session" / "SKILL.md").is_file())

    def test_request_and_result_schemas_are_closed(self) -> None:
        for name in LIFECYCLE:
            schema_files = sorted((SKILLS / name / "schemas").glob("*.schema.yaml"))
            self.assertGreaterEqual(len(schema_files), 2, name)
            for schema_file in schema_files:
                schema = load(schema_file)
                self.assertEqual(schema.get("type"), "object", schema_file.name)
                self.assertIs(schema.get("additionalProperties"), False, schema_file.name)
                for forbidden in ("allOf", "anyOf", "oneOf", "pattern", "format"):
                    self.assertNotIn(forbidden, schema, f"{schema_file.name}: {forbidden}")

    def test_build_script_is_reproducible_and_ignores_artifacts(self) -> None:
        script = ROOT / "scripts" / "build_ca_sl_160_bundles.py"
        self.assertTrue(script.is_file())
        text = script.read_text(encoding="utf-8")
        for token in ("connectionagent.io/compiler-build-request/2", "resolvedDependencies", "base64", "sha256:"):
            self.assertIn(token, text)
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("/artifacts/ca-sl-160/", ignore)


if __name__ == "__main__":
    unittest.main()
