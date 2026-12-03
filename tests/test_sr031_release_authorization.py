"""Release authorisation by record, not by flag (ca-skills#100).

A release must be authorised by a record written after approval in a protected environment, and
that record must bind the exact inputs being published. These tests pin the three paths that
matter: an approval that matches, no approval at all, and an approval for a different archive.
"""

from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import sr031_bundle as bundle  # noqa: E402

IDENTITY = "sha256:0123456789abcdef"


def make_lock(status="RELEASE_READY", signed=True):
    """A lock shaped like the real SR-031 Source Lock: no `package` block."""
    return {
        "apiVersion": "connectionagent.io/sr-031-source-lock/v1",
        "kind": "OpenAPISourceBundleLock",
        "status": status,
        "source": {"kind": "upstream-pinned", "commit": "989e064cc02d4851d1e334a226bbcfd37524d5a3"},
        "signOff": {
            "status": "SIGNED_OFF" if signed else "PENDING_EXTERNAL",
            "signedBy": "openamsm-owner" if signed else None,
            "signedAt": "2026-12-03T00:00:00Z" if signed else None,
            "evidenceRef": "urn:example:signoff" if signed else None,
        },
        "selection": {},
        "files": [],
        "closure": {"componentCount": 0, "components": [], "edges": []},
        "contentIdSlots": [],
        "bundle": {"identity": IDENTITY},
    }


def make_archive(directory: Path, identity: str = IDENTITY) -> Path:
    archive = directory / "bundle.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("source.lock.yaml", yaml.safe_dump({"bundle": {"identity": identity}}))
        zf.writestr("standard/TS29502_Nsmf_PDUSession.yaml", "openapi: 3.0.0\n")
    return archive


def authorization_for(lock, archive):
    return {
        "sourceCommit": lock["source"]["commit"],
        "bundleIdentity": lock["bundle"]["identity"],
        "archiveSha256": bundle.archive_digest(archive),
        "approvedBy": "owner",
        "approvedAt": "2026-12-03T00:00:00Z",
        "authorizationRef": "urn:example:release-authorization:1",
    }


class ReleaseAuthorizationTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="sr031-authz-")
        self.tmp = Path(self._tmp.name)
        self.lock = make_lock()
        self.archive = make_archive(self.tmp)

    def tearDown(self):
        self._tmp.cleanup()

    # ---- the three paths the design asks for ---------------------------------

    def test_matching_authorization_is_allowed(self):
        blockers = bundle.authorization_blockers(
            self.lock, authorization_for(self.lock, self.archive), self.archive
        )
        self.assertEqual(blockers, [])

    def test_missing_authorization_is_refused(self):
        blockers = bundle.authorization_blockers(self.lock, None, self.archive)
        self.assertTrue(any(b.startswith("RELEASE_AUTHORIZATION_MISSING") for b in blockers))

    def test_archive_digest_mismatch_is_refused(self):
        authorization = authorization_for(self.lock, self.archive)
        authorization["archiveSha256"] = "0" * 64
        blockers = bundle.authorization_blockers(self.lock, authorization, self.archive)
        self.assertTrue(
            any(b.startswith("RELEASE_AUTHORIZATION_ARCHIVE_MISMATCH") for b in blockers),
            blockers,
        )

    # ---- the record must bind this release, not any release ------------------

    def test_source_snapshot_mismatch_is_refused(self):
        authorization = authorization_for(self.lock, self.archive)
        authorization["sourceCommit"] = "dc83ccbf5be54dcc7112dd43ba95ea6fa5975550"
        blockers = bundle.authorization_blockers(self.lock, authorization, self.archive)
        self.assertTrue(any(b.startswith("RELEASE_AUTHORIZATION_SOURCE_MISMATCH") for b in blockers))

    def test_bundle_identity_mismatch_is_refused(self):
        authorization = authorization_for(self.lock, self.archive)
        authorization["bundleIdentity"] = "sha256:different"
        blockers = bundle.authorization_blockers(self.lock, authorization, self.archive)
        self.assertTrue(any(b.startswith("RELEASE_AUTHORIZATION_BUNDLE_MISMATCH") for b in blockers))

    def test_approval_without_the_archive_is_refused(self):
        # An approved digest that cannot be checked is not an approval.
        blockers = bundle.authorization_blockers(
            self.lock, authorization_for(self.lock, self.archive), None
        )
        self.assertTrue(any(b.startswith("RELEASE_AUTHORIZATION_ARCHIVE_UNVERIFIED") for b in blockers))

    def test_archive_whose_internal_lock_differs_is_refused(self):
        # The archive matches its approved digest, but the lock inside it names other inputs.
        other = make_archive(self.tmp, identity="sha256:not-the-approved-one")
        authorization = authorization_for(self.lock, other)
        blockers = bundle.authorization_blockers(self.lock, authorization, other)
        self.assertTrue(any(b.startswith("RELEASE_ARCHIVE_LOCK_MISMATCH") for b in blockers))

    # ---- the record itself must be complete ---------------------------------

    def test_incomplete_record_is_rejected_at_load(self):
        path = self.tmp / "authorization.yaml"
        path.write_text(yaml.safe_dump({"approvedBy": "owner"}), encoding="utf-8")
        with self.assertRaises(bundle.BundleError) as caught:
            bundle.load_release_authorization(path)
        self.assertEqual(caught.exception.code, "AUTHORIZATION_INCOMPLETE")

    def test_complete_record_loads(self):
        path = self.tmp / "authorization.yaml"
        path.write_text(
            yaml.safe_dump(authorization_for(self.lock, self.archive)), encoding="utf-8"
        )
        loaded = bundle.load_release_authorization(path)
        self.assertEqual(loaded["bundleIdentity"], IDENTITY)

    # ---- no flag can substitute for the record ------------------------------

    def test_no_environment_variable_authorises_a_release(self):
        import os

        # The previous attempt used SR031_RELEASE_AUTHORIZED=1. Setting it must change nothing.
        os.environ["SR031_RELEASE_AUTHORIZED"] = "1"
        try:
            blockers = bundle.authorization_blockers(self.lock, None, self.archive)
        finally:
            os.environ.pop("SR031_RELEASE_AUTHORIZED", None)
        self.assertTrue(any(b.startswith("RELEASE_AUTHORIZATION_MISSING") for b in blockers))
        self.assertFalse(hasattr(bundle, "RELEASE_AUTHORIZATION_ENV"))

    def test_archive_digest_is_the_documented_sha256(self):
        expected = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        self.assertEqual(bundle.archive_digest(self.archive), expected)


if __name__ == "__main__":
    unittest.main()
