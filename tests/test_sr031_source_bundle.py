"""SR-031 Source Bundle publisher negative/positive tests on synthetic fixtures.

The synthetic fixture is not a 3GPP document. It reproduces only the surface,
multipart and ``$ref`` shape the publisher must handle so that the byte-compare,
selection-scoped lazy closure, fail-closed and no-normalization rules can be
executed deterministically on Linux CI without redistributing 3GPP YAML.

Audited production-snapshot evidence lives in
``tests/test_sr031_committed_lock.py`` and requires a pinned OpenAMSM checkout.
"""
from __future__ import annotations

import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sr031_bundle as bundle  # noqa: E402

FIXTURE = ROOT / "tests/fixtures/sr-031/synthetic"
SELECTION = {
    "rootDocument": "standard/root.yaml",
    "httpMethod": "POST",
    "path": "/sm-contexts",
    "operationId": "PostSmContexts",
    "surface": "requestBody",
    "mediaType": "multipart/related",
    "part": "jsonData",
    "jsonPointer": "/components/schemas/Top",
    "standard": {"name": "3GPP TS 99.999", "version": "0.0.1"},
}
FILE_STANDARDS = {
    "standard/root.yaml": "3GPP TS 99.999 V0.0.1",
    "standard/TS29571_CommonData.yaml": "3GPP TS 99.998 V0.0.1",
    "standard/sub/child.yaml": "synthetic publisher fixture",
    "shared/nf.yaml": "3GPP TS 99.997 V0.0.1",
    "shared/leaf.yaml": "synthetic publisher fixture",
}


def fixture_identity(path: Path) -> dict:
    data = path.read_bytes()
    document = yaml.safe_load(data.decode("utf-8"))
    return {
        "gitBlob": bundle.git_blob_id(data),
        "byteLength": len(data),
        "openapi": document["openapi"],
        "info": {
            "title": document["info"]["title"],
            "version": document["info"]["version"],
        },
        "externalDocsStandard": document["externalDocs"]["description"],
    }


def make_seed(reference: Path = FIXTURE) -> dict:
    files = {}
    for relative, marker in FILE_STANDARDS.items():
        identity = fixture_identity(reference / relative)
        standard = dict(SELECTION["standard"])
        if relative != "standard/root.yaml":
            standard = {"name": "3GPP TS common", "version": "0.0.1"}
        files[relative] = {**identity, "standard": standard}
    return {
        "source": {
            "repository": "https://example.invalid/synthetic-openamsm",
            "commit": "0" * 40,
            "sourceRoot": "synthetic/",
            "openapitoolsRelease": "synthetic-fixture",
        },
        "selection": dict(SELECTION),
        "auditedFiles": files,
    }


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


class SyntheticSnapshot:
    """Temporary mutable copy of the synthetic fixture tree."""

    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="sr031-fixture-")
        self.root = Path(self._tmp.name) / "snapshot"
        shutil.copytree(FIXTURE, self.root)

    def path(self, relative: str) -> Path:
        return self.root / relative

    def read(self, relative: str) -> str:
        return self.path(relative).read_text(encoding="utf-8")

    def write(self, relative: str, text: str) -> None:
        write_text(self.path(relative), text)

    def cleanup(self) -> None:
        self._tmp.cleanup()


class SyntheticPublisherTest(unittest.TestCase):
    def setUp(self):
        self.snapshot = SyntheticSnapshot()
        self.addCleanup(self.snapshot.cleanup)
        self.seed = make_seed(self.snapshot.root)
        self.lock = bundle.build_source_lock(self.snapshot.root, self.seed)

    # -- AC-031-01 / AC-031-03 positive closure --------------------------------

    def test_positive_lock_covers_selection_scoped_closure(self):
        lock = self.lock
        self.assertEqual(lock["selection"]["operationId"], "PostSmContexts")
        self.assertEqual(lock["selection"]["jsonPointer"], "/components/schemas/Top")
        self.assertEqual({row["path"] for row in lock["files"]}, set(FILE_STANDARDS))
        components = {(row["file"], row["pointer"]) for row in lock["closure"]["components"]}
        self.assertEqual(
            components,
            {
                ("standard/root.yaml", "/components/schemas/Top"),
                ("standard/TS29571_CommonData.yaml", "/components/schemas/RefToBinaryData"),
                ("standard/sub/child.yaml", "/components/schemas/Child"),
                ("shared/nf.yaml", "/components/schemas/ServiceName"),
                ("shared/leaf.yaml", "/components/schemas/Leaf"),
            },
        )
        edges = lock["closure"]["edges"]
        allowed_dotdot = [
            edge
            for edge in edges
            if edge["raw"].startswith("../") and edge["to"]["file"] in FILE_STANDARDS
        ]
        self.assertTrue(allowed_dotdot, "a '../' reference that stays inside the Source Root must be allowed")
        self.assertFalse(any(row["path"].startswith("unselected") for row in lock["files"]))

    def test_unselected_operation_dangling_reference_is_not_eagerly_resolved(self):
        # The fixture GET operation references a missing file. Only the selected
        # PostSmContexts.requestBody surface is traversed, so the build succeeds.
        missing = self.snapshot.path("shared/unselected-missing.yaml")
        self.assertFalse(missing.exists())
        self.assertIn("unselected-missing.yaml", self.snapshot.read("standard/root.yaml"))
        self.assertEqual(self.lock["closure"]["componentCount"], 5)

    # -- AC-031-02 byte-for-byte ----------------------------------------------

    def _assert_blob_rejected(self, relative: str, mutate) -> None:
        original = self.snapshot.path(relative).read_bytes()
        mutated = mutate(original)
        self.assertNotEqual(original, mutated)
        self.snapshot.path(relative).write_bytes(mutated)
        with self.assertRaises(bundle.BundleError) as caught:
            bundle.build_source_lock(self.snapshot.root, self.seed)
        self.assertIn(caught.exception.code, {"BLOB_MISMATCH", "BYTE_LENGTH_MISMATCH"})

    def test_single_byte_change_fails(self):
        self._assert_blob_rejected(
            "standard/root.yaml",
            lambda data: data.replace(b"PostSmContexts", b"PostSmContexTs", 1),
        )

    def test_single_space_change_fails(self):
        self._assert_blob_rejected(
            "standard/TS29571_CommonData.yaml",
            lambda data: data.replace(b"type: object", b"type:  object", 1),
        )

    def test_comment_change_fails(self):
        self._assert_blob_rejected(
            "standard/root.yaml",
            lambda data: data + b"# an added comment line\n",
        )

    def test_crlf_change_fails(self):
        self._assert_blob_rejected(
            "shared/nf.yaml",
            lambda data: data.replace(b"\n", b"\r\n"),
        )

    def test_trailing_newline_change_fails(self):
        self._assert_blob_rejected(
            "shared/leaf.yaml",
            lambda data: data.rstrip(b"\n"),
        )

    def test_published_bytes_equal_original_bytes(self):
        with tempfile.TemporaryDirectory(prefix="sr031-bundle-") as tmp:
            out = Path(tmp) / "bundle"
            bundle.build_bundle(self.snapshot.root, self.lock, out)
            for row in self.lock["files"]:
                published = out / "openapi-source" / Path(*row["path"].split("/"))
                self.assertEqual(published.read_bytes(), self.snapshot.path(row["path"]).read_bytes())
                self.assertEqual(bundle.git_blob_id(published.read_bytes()), row["gitBlob"])
            # The bundle lock must reproduce the audited source identities and
            # introduce no additional digest/checksum/signature field.
            self.assertNotIn("digest", json.dumps(self.lock).lower())
            self.assertNotIn("checksum", json.dumps(self.lock).lower())

    def test_verify_bundle_detects_published_byte_drift(self):
        with tempfile.TemporaryDirectory(prefix="sr031-bundle-") as tmp:
            out = Path(tmp) / "bundle"
            bundle.build_bundle(self.snapshot.root, self.lock, out)
            published = out / "openapi-source/standard/sub/child.yaml"
            published.write_bytes(published.read_bytes() + b"# tampered\n")
            with self.assertRaises(bundle.BundleError) as caught:
                bundle.verify_bundle(out)
            self.assertIn(caught.exception.code, {"BLOB_MISMATCH", "BYTE_LENGTH_MISMATCH"})

    # -- AC-031-03 fail-closed closure ---------------------------------------

    def _assert_closure_error(self, code: str, mutate) -> None:
        mutate()
        with tempfile.TemporaryDirectory(prefix="sr031-bundle-") as tmp:
            with self.assertRaises(bundle.BundleError) as caught:
                bundle.build_bundle(self.snapshot.root, self.lock, Path(tmp) / "bundle")
        self.assertEqual(caught.exception.code, code, caught.exception.message)

    def test_missing_closure_file_fails(self):
        def mutate():
            self.snapshot.path("shared/leaf.yaml").unlink()

        self._assert_closure_error("CLOSURE_FILE_MISSING", mutate)

    def test_bad_json_pointer_fails(self):
        def mutate():
            text = self.snapshot.read("standard/sub/child.yaml")
            self.snapshot.write(
                "standard/sub/child.yaml",
                text.replace(
                    "shared/leaf.yaml#/components/schemas/Leaf",
                    "shared/leaf.yaml#/components/schemas/NoSuchSchema",
                ),
            )

        self._assert_closure_error("REF_POINTER_NOT_FOUND", mutate)

    def test_reference_cycle_fails(self):
        def mutate():
            self.snapshot.write(
                "shared/leaf.yaml",
                """openapi: 3.0.0
info:
  version: '0.0.1-synthetic'
  title: 'Synthetic Leaf'
externalDocs:
  description: synthetic publisher fixture, not a standard
  url: https://example.invalid/leaf/
components:
  schemas:
    Leaf:
      type: object
      properties:
        again:
          $ref: 'nf.yaml#/components/schemas/LeafWrapper'
""",
            )

        self._assert_closure_error("REF_CYCLE", mutate)

    def test_normalized_escape_outside_source_root_fails(self):
        def mutate():
            text = self.snapshot.read("standard/root.yaml")
            self.snapshot.write(
                "standard/root.yaml",
                text.replace(
                    "serviceName:\n          $ref: '../shared/nf.yaml#/components/schemas/ServiceName'",
                    "serviceName:\n          $ref: '../../outside.yaml#/components/schemas/ServiceName'",
                ),
            )
            outside = self.snapshot.root.parent / "outside.yaml"
            write_text(
                outside,
                "openapi: 3.0.0\ncomponents:\n  schemas:\n    ServiceName:\n      type: string\n",
            )

        self._assert_closure_error("REF_ESCAPES_SOURCE_ROOT", mutate)

    def test_remote_uri_reference_fails(self):
        def mutate():
            text = self.snapshot.read("standard/root.yaml")
            self.snapshot.write(
                "standard/root.yaml",
                text.replace(
                    "'../shared/nf.yaml#/components/schemas/ServiceName'",
                    "'https://example.invalid/nf.yaml#/components/schemas/ServiceName'",
                ),
            )

        self._assert_closure_error("REF_TARGET_FORBIDDEN", mutate)

    def test_absolute_path_reference_fails(self):
        def mutate():
            text = self.snapshot.read("standard/root.yaml")
            self.snapshot.write(
                "standard/root.yaml",
                text.replace(
                    "'../shared/nf.yaml#/components/schemas/ServiceName'",
                    "'/etc/nf.yaml#/components/schemas/ServiceName'",
                ),
            )

        self._assert_closure_error("REF_TARGET_FORBIDDEN", mutate)

    def test_bad_selection_surface_fails(self):
        def mutate():
            lock = json.loads(json.dumps(self.lock))
            lock["selection"]["part"] = "jsonDataMissing"
            with tempfile.TemporaryDirectory(prefix="sr031-bundle-") as tmp:
                with self.assertRaises(bundle.BundleError) as caught:
                    bundle.build_bundle(self.snapshot.root, lock, Path(tmp) / "unused-bundle")
            self.assertEqual(caught.exception.code, "SURFACE_MISMATCH")

        mutate()

    # -- AC-031-04 no normalization, manifest outside tree --------------------

    def test_build_never_calls_yaml_dump(self):
        def forbidden(*_args, **_kwargs):
            raise AssertionError("publisher must never dump or re-serialize YAML")

        originals = (yaml.dump, yaml.safe_dump, yaml.dump_all, yaml.safe_dump_all)
        yaml.dump = forbidden
        yaml.safe_dump = forbidden
        yaml.dump_all = forbidden
        yaml.safe_dump_all = forbidden
        try:
            with tempfile.TemporaryDirectory(prefix="sr031-bundle-") as tmp:
                bundle.build_bundle(self.snapshot.root, self.lock, Path(tmp) / "bundle")
        finally:
            yaml.dump, yaml.safe_dump, yaml.dump_all, yaml.safe_dump_all = originals
        self.assertTrue(self.snapshot.read("standard/root.yaml").startswith("# Synthetic SR-031"))

    def test_manifest_lives_outside_yaml_tree(self):
        with tempfile.TemporaryDirectory(prefix="sr031-bundle-") as tmp:
            out = Path(tmp) / "bundle"
            bundle.build_bundle(self.snapshot.root, self.lock, out)
            self.assertTrue((out / "source-bundle.lock.json").is_file())
            self.assertTrue((out / "handoff.json").is_file())
            self.assertFalse(list((out / "openapi-source").rglob("*.json")))
            self.assertFalse(list((out / "openapi-source").rglob("*.lock")))
            # A manifest placed inside the YAML tree must fail verification.
            (out / "openapi-source/bundle-lock.json").write_text("{}", encoding="utf-8")
            with self.assertRaises(bundle.BundleError) as caught:
                bundle.verify_bundle(out)
            self.assertEqual(caught.exception.code, "MANIFEST_INSIDE_YAML_TREE")

    def test_build_is_deterministic(self):
        with tempfile.TemporaryDirectory(prefix="sr031-bundle-") as tmp:
            first = Path(tmp) / "first"
            second = Path(tmp) / "second"
            bundle.build_bundle(self.snapshot.root, self.lock, first)
            bundle.build_bundle(self.snapshot.root, self.lock, second)
            relative_rows = lambda base: [
                (str(path.relative_to(base)).replace("\\", "/"), path.read_bytes())
                for path in sorted(base.rglob("*"))
                if path.is_file()
            ]
            self.assertEqual(relative_rows(first), relative_rows(second))
            archive_one = bundle.archive_bundle(first, Path(tmp) / "one.zip")
            archive_two = bundle.archive_bundle(second, Path(tmp) / "two.zip")
            self.assertEqual(archive_one.read_bytes(), archive_two.read_bytes())

    def test_dynamic_latest_and_digest_fields_are_rejected(self):
        lock = json.loads(json.dumps(self.lock))
        lock["source"]["latest"] = "main"
        with self.assertRaises(bundle.BundleError) as caught:
            bundle.build_bundle(self.snapshot.root, lock, self.snapshot.root / "unused")
        self.assertEqual(caught.exception.code, "DYNAMIC_SOURCE_REF")

        lock = json.loads(json.dumps(self.lock))
        lock["files"][0]["sha256"] = "0" * 64
        with self.assertRaises(bundle.BundleError) as caught:
            bundle.build_bundle(self.snapshot.root, lock, self.snapshot.root / "unused")
        self.assertEqual(caught.exception.code, "FORBIDDEN_DIGEST_FIELD")

    # -- AC-031-05 handoff ----------------------------------------------------

    def test_handoff_fixture_shape(self):
        handoff = bundle.handoff_from_lock(self.lock)
        self.assertEqual(handoff["apiVersion"], bundle.HANDOFF_API_VERSION)
        self.assertIn("CONSUMER_PARSING_NOT_RUN", handoff["status"])
        self.assertEqual(len(handoff["documents"]), len(FILE_STANDARDS))
        self.assertEqual(handoff["operation"]["operationId"], "PostSmContexts")
        self.assertEqual(handoff["selectedSurface"]["rootJsonPointer"], "/components/schemas/Top")
        self.assertEqual(handoff["closure"]["componentCount"], 5)
        self.assertEqual(
            {slot["part"] for slot in handoff["contentIdSlots"]},
            {
                "binaryDataN1SmMessage",
                "binaryDataN2SmInformation",
                "binaryDataN2SmInformationExt1",
            },
        )
        self.assertEqual(
            handoff["contentIdSlots"][0]["jsonPointer"],
            "/components/schemas/Top/properties/n1SmMsg/contentId",
        )

    # -- release gate ---------------------------------------------------------

    def test_release_gate_is_blocked_without_owner_sign_off(self):
        with tempfile.TemporaryDirectory(prefix="sr031-bundle-") as tmp:
            out = Path(tmp) / "bundle"
            bundle.build_bundle(self.snapshot.root, self.lock, out)
            with self.assertRaises(bundle.BundleError) as caught:
                bundle.release_gate(self.lock, out)
            self.assertEqual(caught.exception.code, "RELEASE_GATE_BLOCKED")
            blockers = " ".join(caught.exception.detail["blockers"])
            self.assertIn("SOURCE_SNAPSHOT_SIGN_OFF_PENDING", blockers)

    def test_release_gate_passes_when_sign_off_and_ready_lock_and_bundle_are_present(self):
        """The gate must stay fail-closed *and* reachable.

        A release gate that can never pass is not a gate: once the OpenAMSM owner
        has signed the snapshot, the lock is ``RELEASE_READY`` and the audited
        bundle is supplied, ``release_gate`` must return ``RELEASE_GATE_PASS``.
        This test does not release anything and does not touch the committed lock.
        """
        signed = copy.deepcopy(self.lock)
        signed["status"] = "RELEASE_READY"
        signed["signOff"].update(
            {
                "status": "SIGNED_OFF",
                "signedBy": "synthetic-owner",
                "signedAt": "2026-12-02T00:00:00Z",
                "evidenceRef": "synthetic-sign-off",
            }
        )
        with tempfile.TemporaryDirectory(prefix="sr031-bundle-") as tmp:
            out = Path(tmp) / "bundle"
            bundle.build_bundle(self.snapshot.root, signed, out)
            # A release is authorised by a record that binds *this* archive, not by a flag.
            archive = bundle.archive_bundle(out, Path(tmp) / "bundle.zip")
            authorization = {

                "sourceCommit": signed["source"]["commit"],
                "bundleIdentity": signed["bundle"]["identity"],
                "archiveSha256": bundle.archive_digest(archive),
                "approvedBy": "synthetic-owner",
                "approvedAt": "2026-12-02T00:00:00Z",
                "authorizationRef": "synthetic-authorization",
            }
            result = bundle.release_gate(
                signed, out, authorization=authorization, archive=archive,
                audited={"status": "PASS"},
            )
        self.assertEqual(result["status"], "RELEASE_GATE_PASS")
        self.assertEqual(result["bundleIdentity"], signed["bundle"]["identity"])
        self.assertEqual(result["archiveSha256"], authorization["archiveSha256"])


if __name__ == "__main__":
    unittest.main()
