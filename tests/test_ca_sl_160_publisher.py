"""Static publisher-contract integrity checks for CA-SL 1.6.0.

These checks do NOT execute CEL, validate OAS3, or qualify Compiler/Runtime.
They validate the staged contract and declarative golden-case inventory only.
"""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "contracts/ca-sl-1.6.0/author-profile.json"
GOLDEN = ROOT / "tests/golden/ca-sl-1.6.0/golden-cases.json"
SPEC = ROOT / "docs/skill-language-spec.v1.6.0.zh-CN.md"

class PublisherCandidateIntegrityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.profile = json.loads(PROFILE.read_text(encoding="utf-8"))
        cls.golden = json.loads(GOLDEN.read_text(encoding="utf-8"))

    def test_identity_and_unreleased_status(self):
        p = self.profile
        self.assertEqual(p["languageTarget"], "connectionagent.io/v1.6.0")
        self.assertEqual(p["profileVersion"], "1.6.0")
        self.assertEqual(p["status"], "CANDIDATE_NOT_RELEASED")
        self.assertFalse(p["versionPolicy"]["legacyCompatibility"])
        self.assertFalse(p["versionPolicy"]["migration"])
        self.assertFalse(p["versionPolicy"]["fallback"])
        self.assertEqual(self.golden["status"], "CANDIDATE_NOT_RELEASED")
        self.assertEqual(self.golden["designSha"], p["authority"]["designCommit"])

    def test_author_boundary(self):
        a = self.profile["author"]
        self.assertTrue(a["assuranceOptional"])
        self.assertEqual(a["whenLocation"], "assurance/contract.yaml")
        self.assertFalse(a["skillFrontMatterWhenAllowed"])
        self.assertTrue(a["capabilityOnly"])
        self.assertEqual(a["publicCapabilityToCallableCardinality"], "one-to-one")

    def test_event_metadata_bounded(self):
        e = self.profile["when"]["bindings"]["event"]
        self.assertEqual(e["requiredFields"], ["type"])
        self.assertEqual(set(e["exposedFields"]), {"type"})
        t = e["exposedFields"]["type"]
        self.assertEqual(t["type"], "string")
        self.assertTrue(t["required"])
        self.assertFalse(t["nullable"])
        self.assertEqual(t["minLength"], 1)
        self.assertEqual(self.profile["when"]["unknownEventMemberDiagnostic"], "CEL_INVALID")

    def test_local_g4_and_oas3_dialects_not_conflated(self):
        local = self.profile["schema"]["local"]
        external = self.profile["schema"]["externalOas3"]
        self.assertTrue(local["rootObjectClosed"])
        self.assertTrue(local["objectSourcePathClosed"])
        for keyword in ("allOf", "anyOf", "oneOf", "format", "pattern"):
            self.assertIn(keyword, local["forbidden"])
            self.assertIn(keyword, external["preserveSemantics"])
        self.assertTrue(external["requiresPinnedSourceBundle"])
        self.assertTrue(external["preserveOriginalBytes"])
        self.assertTrue(external["onlyViaSingleRefAlias"])
        self.assertTrue(external["neverApplyLocalG4ClosureToExternalOas"])

    def test_declarative_golden_inventory(self):
        cases = self.golden["cases"]
        ids = [c["id"] for c in cases]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(cases), 20)
        pairs = {(c["domain"], c["scenario"]) for c in cases}
        mandatory = {
            ("WHEN", "EVENT_TYPE_ONLY"),
            ("WHEN", "UNKNOWN_EVENT_MEMBER"),
            ("WHEN", "OPTIONAL_INPUT_UNGUARDED"),
            ("WHEN", "OPTIONAL_INPUT_GUARDED"),
            ("EVENT", "TYPE_MISSING"),
            ("EVENT", "TYPE_NULL"),
            ("EVENT", "TYPE_EMPTY"),
            ("EVENT", "TYPE_NON_STRING"),
            ("G4", "LOCAL_UNSUPPORTED_ALLOF"),
            ("OAS3", "PINNED_SINGLE_REF_ALIAS"),
            ("OAS3", "REF_ALIAS_SIBLING"),
        }
        self.assertFalse(mandatory - pairs)
        self.assertIn("NOT_RUN", self.golden["purpose"])

    def test_author_schema_files_parse_and_are_closed(self):
        paths = (
            "contract.schema.json",
            "procedure.schema.json",
            "predicates.schema.json",
            "scripts-manifest.schema.json",
        )
        for name in paths:
            with self.subTest(schema=name):
                p = ROOT / "contracts/ca-sl-1.6.0/schemas" / name
                schema = json.loads(p.read_text(encoding="utf-8"))
                self.assertEqual(
                    schema["$schema"],
                    "https://json-schema.org/draft/2020-12/schema",
                )
                self.assertEqual(schema["type"], "object")
                self.assertFalse(schema["additionalProperties"])
                self.assertIn("CANDIDATE_NOT_RELEASED", schema["description"])

    def test_author_schema_follows_current_ebnf_top_level(self):
        parent = ROOT / "contracts/ca-sl-1.6.0/schemas"
        contract = json.loads((parent / "contract.schema.json").read_text())
        procedure = json.loads((parent / "procedure.schema.json").read_text())
        predicates = json.loads((parent / "predicates.schema.json").read_text())
        scripts = json.loads((parent / "scripts-manifest.schema.json").read_text())
        self.assertEqual(
            set(contract["properties"]),
            {"when", "precondition", "requestSchema", "contexts",
             "dependencies", "capabilities", "limits"},
        )
        self.assertNotIn("goal", contract["properties"])
        self.assertEqual(set(procedure["properties"]), {"start", "inputs", "nodes"})
        self.assertEqual(set(procedure["required"]), {"start", "nodes"})
        self.assertNotIn("wait", procedure["$defs"]["node"]["properties"])
        self.assertEqual(set(predicates["properties"]), {"predicates"})
        self.assertEqual(set(scripts["properties"]), {"scripts"})
        self.assertNotIn("llmInvocable", scripts["$defs"]["script"]["properties"])

    def test_machine_schema_has_structural_stage_and_script_rules(self):
        parent = ROOT / "contracts/ca-sl-1.6.0/schemas"
        proc = json.loads((parent / "procedure.schema.json").read_text())
        node = proc["$defs"]["node"]
        self.assertEqual(
            set(node["properties"]),
            {"precondition", "operation", "observation", "postcondition"},
        )
        self.assertEqual(len(proc["$defs"]["operation"]["oneOf"]), 2)
        pred = json.loads((parent / "predicates.schema.json").read_text())
        self.assertEqual(len(pred["$defs"]["predicate"]["properties"]["evaluator"]["oneOf"]), 2)
        scripts = json.loads((parent / "scripts-manifest.schema.json").read_text())
        self.assertTrue(scripts["$defs"]["script"]["allOf"])

    def test_design_source_copied_without_relabeling_release(self):
        s = SPEC.read_text(encoding="utf-8")
        self.assertIn("CA-SL 1.6.0", s)
        self.assertIn("DRAFT / REVIEW_REQUESTED", s)
        self.assertIn("assurance/contract.yaml", s)
        self.assertIn("### 9.1 Event metadata", s)

if __name__ == "__main__":
    unittest.main()
