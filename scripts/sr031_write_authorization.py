#!/usr/bin/env python3
"""Write the SR-031 release authorisation record inside the protected environment.

This script produces the record mechanically from the artefacts that would be published, so it
cannot assert a bundle identity or digest that the archive does not have.

What the record is, precisely: **a binding assertion plus a run linkage**. It is not an approval.
The approval is the protected environment's reviewer gate, which decides whether the job may run
at all - and that decision happens *before* the archive exists, so no human ever approves the
digest recorded here. `approvedBy` therefore names the environment, not a person, and the person
recorded is the run's triggering actor, not an approver.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import sr031_bundle as bundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lock", required=True, help="the Source Lock the bundle was built from")
    parser.add_argument("--archive", required=True, help="the archive whose digest gets bound")
    parser.add_argument("--out", required=True, help="where to write the authorisation record")
    parser.add_argument(
        "--approved-by",
        required=True,
        help="the protected environment that gated this run, e.g. environment:sr-031-release",
    )
    parser.add_argument("--triggered-by", default="unknown", help="the actor that triggered the run")
    parser.add_argument("--authorization-ref", required=True, help="run URL or ticket that records the approval")
    parser.add_argument("--recorded-at", default=None)
    args = parser.parse_args(argv)

    lock = bundle.load_lock(Path(args.lock)) if hasattr(bundle, "load_lock") else None
    if lock is None:
        import yaml

        lock = yaml.safe_load(Path(args.lock).read_text(encoding="utf-8"))

    package = lock.get("package") or {}
    record = {
        "sourceCommit": (lock.get("source") or {}).get("commit"),
        "bundleIdentity": (lock.get("bundle") or {}).get("identity"),
        # Read the identity from the archive itself: the record must bind what is published.
        "archiveLockIdentity": bundle.archive_lock_identity(args.archive),
        "archiveSha256": bundle.archive_digest(args.archive),
        # The environment is what approved the run; the actor merely triggered it.
        "approvedBy": args.approved_by,
        "triggeredBy": args.triggered_by,
        "recordedAt": args.recorded_at
        or __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "authorizationRef": args.authorization_ref,
    }
    if package.get("id") and package.get("version"):
        record["packageId"] = package["id"]
        record["version"] = package["version"]

    if record["archiveLockIdentity"] != record["bundleIdentity"]:
        raise SystemExit(
            "refusing to write an authorisation record: the archive carries lock identity "
            f"{record['archiveLockIdentity']!r}, not {record['bundleIdentity']!r}"
        )
    missing = [key for key in ("sourceCommit", "bundleIdentity", "archiveSha256") if not record[key]]
    if missing:
        raise SystemExit(f"refusing to write an incomplete authorisation record: missing {missing}")

    Path(args.out).write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("wrote", args.out)
    print("  sourceCommit   ", record["sourceCommit"])
    print("  bundleIdentity ", record["bundleIdentity"])
    print("  archiveSha256  ", record["archiveSha256"])
    print("  approvedBy     ", record["approvedBy"])
    print("  triggeredBy    ", record["triggeredBy"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
