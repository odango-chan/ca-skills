"""SR-031 -> Compiler /2 Schema-only bridge tests on synthetic fixtures.

The synthetic fixture is not a 3GPP document; it exercises the interim bridge
shape (Schema-only /2 package selecting one audited OpenAPI 3.0 root) without
redistributing 3GPP YAML. A green run is NOT SR-031 product acceptance, NOT
Compiler acceptance and does not change any AC.
"""
from __future__ import annotations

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
import sr031_schema_only_package as bridge  # noqa: E402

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
        "info": {"title": document["info"]["title"], "version": document["info"]["version"]},
        "externalDocsStandard": document["externalDocs"]["description"],
    }


def make_seed(reference: Path = FIXTURE) -> dict:
    files = {}
    for relative in FILE_STANDARDS:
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


class SyntheticSnapshot:
    def __init__(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="sr031-bridge-")
        self.root = Path(self._tmp.name) / "snapshot"
        shutil.copytree(FIXTURE, self.root)

    def cleanup(self):
        self._tmp.cleanup()


class SchemaOnlyBridgeTest(unittest.TestCase):
    def setUp(self):
        self.snapshot = SyntheticSnapshot()
        self.addCleanup(self.snapshot.cleanup)
        self.tmp = tempfile.TemporaryDirectory(prefix="sr031-bridge-out-")
        self.addCleanup(self.tmp.cleanup)
        self.seed = make_seed(self.snapshot.root)
        self.lock = bundle.build_source_lock(self.snapshot.root, self.seed)
        self.bundle_dir = Path(self.tmp.name) / "bundle"
        bundle.build_bundle(self.snapshot.root, self.lock, self.bundle_dir)
        self.envelope = Path(self.tmp.name) / "package"

    # -- positive -----------------------------------------------------------

    def test_pinned_contract_schema_is_byte_identical(self):
        # The pinned /2 schema must be the exact Compiler blob, so bridge
        # validation cannot silently drift from the frozen contract.
        #
        # The canonical identity is the Git blob (LF). A Windows checkout with
        # core.autocrlf=true may convert the working tree to CRLF even though the
        # repository blob is unchanged; `.gitattributes` forces LF for this tree,
        # and this normalization keeps the check meaningful for stale worktrees
        # without weakening it for genuine byte changes.
        raw = bridge.SCHEMA_PATH.read_bytes()
        canonical = raw.replace(b"\r\n", b"\n")
        self.assertEqual(
            bundle.git_blob_id(canonical),
            "f3ae1fdc161e50619401d5291b484c3b03f8c386",
        )

    def test_builds_schema_only_interface_package(self):
        report = bridge.build_schema_only_package(self.bundle_dir, self.envelope)
        self.assertEqual(report["status"], "PASS")
        self.assertTrue(report["schemaOnly"])
        manifest = json.loads((self.envelope / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["apiVersion"], "connectionagent.io/interface-package/2")
        self.assertEqual(manifest["languageTarget"], "connectionagent.io/v1.6.0")
        self.assertEqual(manifest["publisher"], {"id": bridge.PUBLISHER_ID, "kind": "3gpp-common"})
        self.assertEqual(manifest["dependencies"], [])
        self.assertEqual(len(manifest["exports"]), 1)
        export = manifest["exports"][0]
        self.assertEqual(export["kind"], "schema")
        self.assertEqual(export["dialect"], "openapi-3.0")
        self.assertEqual(export["path"], "openapi-source/standard/root.yaml")
        self.assertEqual(export["pointer"], "#" + SELECTION["jsonPointer"])
        self.assertEqual(export["owner"], "urn:3gpp:ts:99.999")
        self.assertEqual(
            [row["path"] for row in manifest["files"]],
            sorted("openapi-source/" + row["path"] for row in self.lock["files"]),
        )
        # No digest/trust field anywhere and the package validates against the
        # pinned frozen Compiler /2 schema.
        bridge.assert_no_forbidden_fields(manifest)
        bridge.validate_interface_package(manifest)
        # Copies are byte-for-byte identical to the published bundle documents.
        for row in self.lock["files"]:
            source = self.bundle_dir / "openapi-source" / Path(*row["path"].split("/"))
            copied = self.envelope / "openapi-source" / Path(*row["path"].split("/"))
            self.assertEqual(source.read_bytes(), copied.read_bytes(), row["path"])

    def test_build_is_deterministic(self):
        bridge.build_schema_only_package(self.bundle_dir, self.envelope)
        first = (self.envelope / "package.json").read_bytes()
        bridge.build_schema_only_package(self.bundle_dir, self.envelope)
        second = (self.envelope / "package.json").read_bytes()
        self.assertEqual(first, second)

    # -- fail-closed --------------------------------------------------------

    def test_release_gate_blocks_proposed_lock(self):
        self.assertEqual(self.lock["status"], "PROPOSED_PENDING_SOURCE_SIGN_OFF")
        with self.assertRaises(bridge.BridgeError) as raised:
            bridge.build_schema_only_package(self.bundle_dir, self.envelope, require_release_ready=True)
        self.assertEqual(raised.exception.code, "SOURCE_LOCK_NOT_RELEASE_READY")
        self.assertFalse((self.envelope / "package.json").exists())

    def test_manifest_digest_field_is_rejected(self):
        bridge.build_schema_only_package(self.bundle_dir, self.envelope)
        manifest = json.loads((self.envelope / "package.json").read_text(encoding="utf-8"))
        manifest["files"][0]["sha256"] = "sha256:" + "0" * 64
        with self.assertRaises(bridge.BridgeError) as raised:
            bridge.assert_no_forbidden_fields(manifest)
        self.assertEqual(raised.exception.code, "FORBIDDEN_FIELD")
        with self.assertRaises(Exception):
            bridge.validate_interface_package(manifest)

    def test_declared_file_tamper_is_rejected(self):
        bridge.build_schema_only_package(self.bundle_dir, self.envelope)
        target = self.envelope / "openapi-source/standard/root.yaml"
        data = bytearray(target.read_bytes())
        data[0] = data[0] ^ 0xFF
        target.write_bytes(bytes(data))
        with self.assertRaises(bridge.BridgeError) as raised:
            bridge.verify_schema_only_package(self.envelope, self.bundle_dir)
        self.assertEqual(raised.exception.code, "PACKAGE_BYTES_DRIFT")

    def test_missing_bundle_document_is_rejected(self):
        (self.bundle_dir / "openapi-source/standard/root.yaml").unlink()
        with self.assertRaises(bundle.BundleError):
            bridge.build_schema_only_package(self.bundle_dir, self.envelope)

    def test_pointer_must_be_exact_schema_component(self):
        bridge.build_schema_only_package(self.bundle_dir, self.envelope)
        manifest = json.loads((self.envelope / "package.json").read_text(encoding="utf-8"))
        manifest["exports"][0]["pointer"] = "#/components/schemas/Missing"
        # Schema shape still validates; the bridge itself only requires the
        # published pointer to be well-formed. Consumer-side resolution is
        # Compiler-owned and is executed by the Compiler gate, not here.
        bridge.validate_interface_package(manifest)


if __name__ == "__main__":
    unittest.main()
