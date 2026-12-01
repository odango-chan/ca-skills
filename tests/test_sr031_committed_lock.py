"""SR-031 committed Source Lock / consumer handoff audit.

Structural checks always run. The audited byte-compare and lock-rebuild gate
requires a pinned OpenAMSM checkout and is only executed when
``CA_OPENAMSM_SOURCE_ROOT`` points at the locked Source Root; otherwise it is
reported as skipped / NOT_RUN rather than claimed as PASS.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sr031_bundle as bundle  # noqa: E402
import verify_sr031_source_bundle as gate  # noqa: E402

LOCK = ROOT / "contracts/sr-031/openapi-source-bundle-lock.json"
HANDOFF = ROOT / "contracts/sr-031/openapi-source-bundle-handoff.json"
SCHEMA = ROOT / "contracts/sr-031/openapi-source-bundle-lock.schema.json"

#: The audited OpenAMSM snapshot recorded in SR-031 section 1 / EC01.3GPP section 2.
AUDITED_FILES = {
    "standard/TS29502_Nsmf_PDUSession.yaml": (
        "3572be0315a782691ce8b5546b7bc1d5b22fcd64",
        203425,
        "3GPP TS 29.502",
        "19.5.0",
        16,
    ),
    "standard/TS29571_CommonData.yaml": (
        "e09e9bb4aef0cf24aee008da06b1ef0023475efb",
        248010,
        "3GPP TS 29.571",
        "19.6.0",
        80,
    ),
    "standard/TS29510_Nnrf_NFManagement.yaml": (
        "59d115ee6c7f4854aa123ad0c4ff7112fa879d73",
        204917,
        "3GPP TS 29.510",
        "19.6.0",
        4,
    ),
    "standard/TS29518_Namf_Communication.yaml": (
        "b695453dad07d1dd7b0d9a5ee28a80a71fee805d",
        171163,
        "3GPP TS 29.518",
        "19.6.0",
        2,
    ),
}
AUDITED_COMMIT = "dc83ccbf5be54dcc7112dd43ba95ea6fa5975550"
AUDITED_SOURCE_ROOT = "upstream/openamsm/lib/sbi/support/r19-20260402-openapitools-7.20.0/"
EXPECTED_CROSS_FILE_REFS = {
    "TS29510_Nnrf_NFManagement.yaml#/components/schemas/ServiceName",
    "TS29510_Nnrf_NFManagement.yaml#/components/schemas/WAgfInfo",
    "TS29510_Nnrf_NFManagement.yaml#/components/schemas/TngfInfo",
    "TS29510_Nnrf_NFManagement.yaml#/components/schemas/TwifInfo",
    "TS29518_Namf_Communication.yaml#/components/schemas/NgRanTargetId",
    "TS29518_Namf_Communication.yaml#/components/schemas/SbiBindingLevel",
    "TS29571_CommonData.yaml#/components/schemas/RefToBinaryData",
}
EXPECTED_SLOTS = {
    "n1SmMsg": ("binaryDataN1SmMessage", "application/vnd.3gpp.5gnas"),
    "n2SmInfo": ("binaryDataN2SmInformation", "application/vnd.3gpp.ngap"),
    "n2SmInfoExt1": ("binaryDataN2SmInformationExt1", "application/vnd.3gpp.ngap"),
}


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class CommittedSourceLockTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lock = load_json(LOCK)
        cls.handoff = load_json(HANDOFF)
        cls.structural = gate.structural_gate(cls.lock)

    # -- AC-031-01 ------------------------------------------------------------

    def test_source_snapshot_identity(self):
        lock = self.lock
        self.assertEqual(lock["apiVersion"], bundle.API_VERSION)
        self.assertEqual(lock["kind"], bundle.KIND)
        self.assertEqual(lock["status"], "PROPOSED_PENDING_SOURCE_SIGN_OFF")
        self.assertEqual(lock["source"]["commit"], AUDITED_COMMIT)
        self.assertEqual(lock["source"]["sourceRoot"], AUDITED_SOURCE_ROOT)
        self.assertEqual(lock["signOff"]["status"], "PENDING_EXTERNAL")
        self.assertIsNone(lock["signOff"]["signedBy"])
        bundle.assert_no_dynamic_source(lock)

    def test_four_audited_files_and_git_blobs(self):
        files = {row["path"]: row for row in self.lock["files"]}
        self.assertEqual(set(files), set(AUDITED_FILES))
        for path, (git_blob, byte_length, standard, version, _count) in AUDITED_FILES.items():
            row = files[path]
            self.assertEqual(row["gitBlob"], git_blob, path)
            self.assertEqual(row["byteLength"], byte_length, path)
            self.assertEqual(row["openapi"], "3.0.0", path)
            self.assertEqual(row["standard"], {"name": standard, "version": version}, path)

    def test_selected_request_body_surface(self):
        selection = self.lock["selection"]
        self.assertEqual(selection["httpMethod"], "POST")
        self.assertEqual(selection["path"], "/sm-contexts")
        self.assertEqual(selection["operationId"], "PostSmContexts")
        self.assertEqual(selection["surface"], "requestBody")
        self.assertEqual(selection["mediaType"], "multipart/related")
        self.assertEqual(selection["part"], "jsonData")
        self.assertEqual(selection["jsonPointer"], "/components/schemas/SmContextCreateData")
        self.assertEqual(selection["standard"], {"name": "3GPP TS 29.502", "version": "19.5.0"})

    def test_closure_counts_match_audited_snapshot(self):
        closure = self.lock["closure"]
        self.assertEqual(closure["componentCount"], 102)
        self.assertEqual(len(closure["components"]), 102)
        self.assertEqual(closure["componentCount"], self.structural["closureComponentCount"])
        per_file: dict[str, int] = {}
        for row in closure["components"]:
            self.assertTrue(row["pointer"].startswith("/components/schemas/"), row["pointer"])
            per_file[row["file"]] = per_file.get(row["file"], 0) + 1
        expected_per_file = {path: values[4] for path, values in AUDITED_FILES.items()}
        self.assertEqual(per_file, expected_per_file)

    def test_cross_file_references_cover_documented_dependencies(self):
        raws = {edge["raw"] for edge in self.lock["closure"]["crossFileReferences"]}
        self.assertTrue(EXPECTED_CROSS_FILE_REFS <= raws, sorted(EXPECTED_CROSS_FILE_REFS - raws))
        self.assertEqual(len(self.lock["closure"]["crossFileReferences"]), self.structural["crossFileReferences"])
        for edge in self.lock["closure"]["crossFileReferences"]:
            self.assertTrue(edge["external"])
            self.assertNotEqual(edge["from"]["file"], edge["to"]["file"])

    def test_content_id_slot_mapping(self):
        slots = {row["jsonProperty"]: row for row in self.lock["contentIdSlots"]}
        self.assertEqual(set(slots), set(EXPECTED_SLOTS))
        for json_property, (part, media_type) in EXPECTED_SLOTS.items():
            row = slots[json_property]
            self.assertEqual(row["part"], part)
            self.assertEqual(row["mediaType"], media_type)
            self.assertTrue(row["contentIdRequired"])
            self.assertEqual(row["ref"], bundle.REF_TO_BINARY_DATA)
            self.assertEqual(
                row["jsonPointer"],
                f"/components/schemas/SmContextCreateData/properties/{json_property}/contentId",
            )

    def test_no_additional_digest_or_latest_mechanism(self):
        bundle.assert_no_forbidden_fields(self.lock)
        text = LOCK.read_text(encoding="utf-8").lower()
        for forbidden in ('"sha256"', '"sha1"', '"digest"', '"checksum"', '"signature"', '"latest"'):
            self.assertNotIn(forbidden, text)

    def test_manifest_is_outside_the_yaml_tree(self):
        bundle.assert_manifest_outside_yaml_tree(self.lock)
        self.assertEqual(self.lock["bundle"]["sourceTree"], "openapi-source/")
        self.assertEqual(self.lock["bundle"]["lockPath"], "source-bundle.lock.json")
        self.assertEqual(self.lock["bundle"]["handoffPath"], "handoff.json")

    def test_no_nas_ngap_schema_is_generated_from_sbi_binary_parts(self):
        # AC-031-06: binary parts stay transport references; NAS/NGAP sources are
        # Codec evidence owned by SR-026 and are never turned into OAS3 Schema here.
        paths = {row["path"].lower() for row in self.lock["files"]}
        for forbidden in ("24501", "38413", ".docx", ".asn", "nas", "ngap"):
            self.assertFalse(
                [path for path in paths if forbidden in path],
                f"unexpected NAS/NGAP artifact in the SBI Source Bundle: {forbidden}",
            )
        self.assertIn("SR-026", " ".join(self.lock["nonGoals"]))

    def test_bundle_identity_is_commit_bound_and_immutable(self):
        # AC-031-07: one release identity == one OpenAMSM snapshot. A newer
        # snapshot is a new lock/bundle; the identity must not be reused.
        identity = self.lock["bundle"]["identity"]
        self.assertIn(AUDITED_COMMIT, identity)
        self.assertIn("postsmcontexts-requestbody-jsondata", identity)
        self.assertEqual(
            self.lock["bundle"]["archiveName"],
            "ca-openapi-3gpp-sr031-dc83ccbf5be5.zip",
        )

    # -- AC-031-05 ------------------------------------------------------------

    def test_consumer_handoff_matches_lock(self):
        self.assertEqual(gate.handoff_gate(self.lock)["status"], "PASS")
        self.assertEqual(self.handoff, bundle.handoff_from_lock(self.lock))
        self.assertIn("CONSUMER_PARSING_NOT_RUN", self.handoff["status"])
        self.assertEqual(len(self.handoff["documents"]), 4)
        self.assertEqual(self.handoff["closure"]["componentCount"], 102)
        self.assertEqual(len(self.handoff["operation"]), 4)
        self.assertEqual(len(self.handoff["contentIdSlots"]), 3)
        self.assertIn("POST", self.handoff["operation"]["httpMethod"])

    # -- failure boundaries ---------------------------------------------------

    def test_release_gate_is_fail_closed(self):
        with self.assertRaises(bundle.BundleError) as caught:
            bundle.release_gate(self.lock)
        self.assertEqual(caught.exception.code, "RELEASE_GATE_BLOCKED")
        blockers = " ".join(caught.exception.detail["blockers"])
        self.assertIn("SOURCE_SNAPSHOT_SIGN_OFF_PENDING", blockers)
        self.assertIn("BUNDLE_ARTIFACT_NOT_PROVIDED", blockers)

    def test_structural_cli_reports_audited_gate_not_run(self):
        completed = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS / "verify_sr031_source_bundle.py")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("SR-031_SOURCE_BUNDLE_STRUCTURE_PASS", completed.stdout)
        self.assertIn("NOT_RUN", completed.stdout)
        self.assertNotIn("audited byte-compare     : PASS", completed.stdout)

    def test_lock_schema_file_is_closed_draft_2020_12(self):
        schema = load_json(SCHEMA)
        self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
        self.assertFalse(schema["additionalProperties"])

    # -- audited gate (requires pinned OpenAMSM checkout) ---------------------

    def test_audited_byte_compare_and_lock_rebuild(self):
        source_root = os.environ.get("CA_OPENAMSM_SOURCE_ROOT")
        if not source_root:
            self.skipTest(
                "NOT_RUN: CA_OPENAMSM_SOURCE_ROOT is not set; the audited byte-compare / closure-rebuild "
                "gate needs the pinned OpenAMSM Source Root checkout"
            )
        root = Path(source_root)
        if not (root / "standard/TS29502_Nsmf_PDUSession.yaml").is_file():
            self.fail(f"CA_OPENAMSM_SOURCE_ROOT does not contain the locked Source Root layout: {root}")
        rebuilt = bundle.build_source_lock(root)
        self.assertEqual(rebuilt, self.lock, "committed Source Lock drifted from the pinned source")
        with tempfile.TemporaryDirectory(prefix="sr031-audit-") as first, tempfile.TemporaryDirectory(
            prefix="sr031-audit-rebuild-"
        ) as second:
            built = bundle.build_bundle(root, self.lock, Path(first) / "bundle")
            bundle.build_bundle(root, self.lock, Path(second) / "bundle")
            verified = bundle.verify_bundle(Path(first) / "bundle", root)
            self.assertEqual(verified["status"], "PASS")
            self.assertEqual(verified["filesVerified"], 4)
            self.assertEqual(verified["bytesComparedToSource"], 4)
            self.assertEqual(verified["closureComponentCount"], 102)
            self.assertEqual(built["filesCopied"], 4)
            fingerprints = lambda base: [
                (str(path.relative_to(base)).replace("\\", "/"), path.read_bytes())
                for path in sorted(base.rglob("*"))
                if path.is_file()
            ]
            self.assertEqual(fingerprints(Path(first) / "bundle"), fingerprints(Path(second) / "bundle"))
            archive_one = bundle.archive_bundle(Path(first) / "bundle", Path(first) / "a.zip")
            archive_two = bundle.archive_bundle(Path(second) / "bundle", Path(second) / "b.zip")
            self.assertEqual(archive_one.read_bytes(), archive_two.read_bytes())
        # The committed golden handoff must stay generative from the real lock.
        self.assertEqual(self.handoff, bundle.handoff_from_lock(rebuilt))


if __name__ == "__main__":
    unittest.main()
