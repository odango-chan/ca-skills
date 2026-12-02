"""Regression tests for the SR-031 sign-off / LOCK_DRIFT contradiction (issue #100).

The lock status used to be a constant, so a signed lock could never be reproduced by
``build_source_lock`` and the audited gate always reported ``LOCK_DRIFT``.
"""

from __future__ import annotations

import os
import sys
import unittest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _ROOT)
sys.path.insert(0, os.path.join(_ROOT, "scripts"))

import sr031_bundle as bundle


class ResolveSignOffTests(unittest.TestCase):
    def test_default_is_pending_and_proposed(self):
        status, block = bundle.resolve_sign_off()
        self.assertEqual(status, "PROPOSED_PENDING_SOURCE_SIGN_OFF")
        self.assertEqual(block["status"], "PENDING_EXTERNAL")
        self.assertIsNone(block["signedBy"])

    def test_signed_off_requires_evidence_fields(self):
        status, block = bundle.resolve_sign_off(
            {
                "status": "SIGNED_OFF",
                "signedBy": "someone",
                "signedAt": "2026-12-02T00:00:00Z",
                "evidenceRef": "urn:example:evidence",
            }
        )
        self.assertEqual(status, "RELEASE_READY")
        self.assertEqual(block["status"], "SIGNED_OFF")

    def test_incomplete_signed_off_is_rejected(self):
        for missing in ("signedBy", "signedAt", "evidenceRef"):
            payload = {
                "status": "SIGNED_OFF",
                "signedBy": "someone",
                "signedAt": "2026-12-02T00:00:00Z",
                "evidenceRef": "urn:example:evidence",
            }
            payload[missing] = None
            with self.subTest(missing=missing):
                with self.assertRaises(bundle.BundleError) as caught:
                    bundle.resolve_sign_off(payload)
                self.assertEqual(caught.exception.code, "SIGN_OFF_INCOMPLETE")

    def test_unknown_status_is_rejected(self):
        with self.assertRaises(bundle.BundleError) as caught:
            bundle.resolve_sign_off({"status": "MAYBE"})
        self.assertEqual(caught.exception.code, "SIGN_OFF_INVALID")

    def test_sign_off_block_is_not_open_ended(self):
        # Only declared keys are accepted; unknown keys cannot leak into the lock.
        _status, block = bundle.resolve_sign_off(
            {"status": "PENDING_EXTERNAL", "injected": "value"}
        )
        self.assertNotIn("injected", block)


class SignedLockRoundTripTests(unittest.TestCase):
    """Needs the pinned OpenAMSM snapshot; skipped without it."""

    ROOT = os.environ.get("CA_OPENAMSM_SOURCE_ROOT")

    SIGNED = {
        "status": "SIGNED_OFF",
        "signedBy": "reviewer",
        "signedAt": "2026-12-02T00:00:00Z",
        "evidenceRef": "urn:example:evidence",
    }

    @unittest.skipUnless(ROOT, "requires CA_OPENAMSM_SOURCE_ROOT for the audited snapshot")
    def test_signed_lock_no_longer_drifts_and_sign_off_is_asserted(self):
        lock = bundle.build_source_lock(self.ROOT, sign_off=self.SIGNED)
        self.assertEqual(lock["status"], "RELEASE_READY")
        result = bundle.verify_source_lock(self.ROOT, lock)
        self.assertEqual(result["status"], "PASS")
        # Sign-off cannot be derived from the source tree, so it is never reported as verified.
        self.assertEqual(result["signOff"], "EXTERNALLY_ASSERTED_UNVERIFIED")
        self.assertEqual(result["declaredSignOffStatus"], "SIGNED_OFF")

    @unittest.skipUnless(ROOT, "requires CA_OPENAMSM_SOURCE_ROOT for the audited snapshot")
    def test_snapshot_fields_still_drift_for_a_signed_lock(self):
        lock = bundle.build_source_lock(self.ROOT, sign_off=self.SIGNED)
        tampered = dict(lock)
        tampered["closure"] = dict(lock["closure"], componentCount=1)
        with self.assertRaises(bundle.BundleError) as caught:
            bundle.verify_source_lock(self.ROOT, tampered)
        self.assertEqual(caught.exception.code, "LOCK_DRIFT")

    def test_release_stays_blocked_without_out_of_band_authorization(self):
        # A hand-forged SIGNED_OFF block must never be sufficient on its own.
        forged = {
            "apiVersion": "1",
            "kind": "OpenAPISourceBundleLock",
            "status": "RELEASE_READY",
            "source": {},
            "signOff": {
                "status": "SIGNED_OFF",
                "signedBy": "anyone",
                "signedAt": "2026-12-02T00:00:00Z",
                "evidenceRef": "urn:anything",
            },
            "selection": {},
            "files": [],
            "closure": {},
            "contentIdSlots": [],
            "bundle": {},
        }
        os.environ.pop(bundle.RELEASE_AUTHORIZATION_ENV, None)
        with self.assertRaises(bundle.BundleError) as caught:
            bundle.release_gate(forged)
        blockers = caught.exception.detail["blockers"] if hasattr(caught.exception, "detail") else []
        joined = " ".join(blockers) if isinstance(blockers, list) else str(blockers)
        self.assertIn("RELEASE_AUTHORIZATION_MISSING", joined)

if __name__ == "__main__":
    unittest.main()
