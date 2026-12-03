#!/usr/bin/env python3
"""SR-031 OpenAMSM OpenAPI 3.0 Source Bundle Publisher gate.

Usage::

    # Structural gate (always runnable; no external checkout required)
    python -B scripts/verify_sr031_source_bundle.py

    # Full audited gate: rebuild the lock from a pinned OpenAMSM checkout,
    # build the bundle, byte-compare every published file and prove determinism
    python -B scripts/verify_sr031_source_bundle.py \
        --source-root /path/to/env-openamsm/upstream/openamsm/lib/sbi/support/r19-20260402-openapitools-7.20.0 \
        --build --out dist/ca-openapi-3gpp-sr031

    # Verify an already built bundle (optionally against the original checkout)
    python -B scripts/verify_sr031_source_bundle.py --verify-bundle dist/ca-openapi-3gpp-sr031

    # Fail-closed release authorization gate (separate authorization required)
    python -B scripts/verify_sr031_source_bundle.py --release
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import sr031_bundle as bundle  # noqa: E402

ROOT = HERE.parent
LOCK_PATH = ROOT / "contracts/sr-031/openapi-source-bundle-lock.json"
LOCK_SCHEMA = ROOT / "contracts/sr-031/openapi-source-bundle-lock.schema.json"
HANDOFF_PATH = ROOT / "contracts/sr-031/openapi-source-bundle-handoff.json"
SR031_AC = {
    "AC-031-01": "Source Lock pins commit / standard versions / four Git blobs / selected requestBody surface / full closure",
    "AC-031-02": "published files byte-for-byte equal the pinned originals; single byte / space / comment / CRLF change fails",
    "AC-031-03": "selected-surface lazy closure only; missing file / bad pointer / cycle / normalized escape fails; ../ inside root allowed",
    "AC-031-04": "no YAML load/dump/format/normalization for published bytes; manifest lives outside the YAML tree",
    "AC-031-05": "consumer handoff fixture: documents, operation + surface identity, four-file closure, Content-ID slot mapping",
}


def load_lock(path: Path) -> dict:
    if not path.is_file():
        raise bundle.BundleError("LOCK_MISSING", f"Source Lock is missing: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def validate_lock_schema(lock: dict) -> None:
    try:
        from jsonschema import Draft202012Validator
    except ImportError:
        raise bundle.BundleError(
            "LOCK_SCHEMA_UNAVAILABLE",
            "jsonschema is required for the structural Source Lock gate",
        )
    schema = json.loads(LOCK_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    errors = sorted(Draft202012Validator(schema).iter_errors(lock), key=lambda error: list(error.path))
    if errors:
        detail = [f"{'/'.join(str(part) for part in error.path)}: {error.message}" for error in errors]
        raise bundle.BundleError("LOCK_SCHEMA_INVALID", "Source Lock schema validation failed", {"errors": detail})


def structural_gate(lock: dict) -> dict:
    validate_lock_schema(lock)
    bundle.assert_no_forbidden_fields(lock)
    bundle.assert_no_dynamic_source(lock)
    bundle.assert_manifest_outside_yaml_tree(lock)
    closure = lock["closure"]
    if closure["componentCount"] != len(closure["components"]):
        raise bundle.BundleError("LOCK_STRUCTURE_INVALID", "closure.componentCount disagrees with components[]")
    if closure["componentCount"] < 100:
        raise bundle.BundleError(
            "LOCK_STRUCTURE_INVALID",
            "selected PostSmContexts requestBody closure is expected to hold the audited 102 Schema Components",
        )
    component_keys = [(row["file"], row["pointer"]) for row in closure["components"]]
    if len(component_keys) != len(set(component_keys)):
        raise bundle.BundleError("LOCK_STRUCTURE_INVALID", "duplicate closure component")
    edge_keys = {
        (edge["from"]["file"], edge["from"]["pointer"], edge["raw"], edge["to"]["file"], edge["to"]["pointer"])
        for edge in closure["edges"]
    }
    for edge in closure["edges"]:
        if (edge["to"]["file"], edge["to"]["pointer"]) not in set(component_keys):
            raise bundle.BundleError(
                "LOCK_STRUCTURE_INVALID",
                f"closure edge target is not a recorded component: {edge['to']}",
            )
    cross = [edge for edge in closure["edges"] if edge["external"]]
    if cross != closure["crossFileReferences"]:
        raise bundle.BundleError(
            "LOCK_STRUCTURE_INVALID",
            "closure.crossFileReferences must equal the external subset of closure.edges",
        )
    files = {row["path"] for row in lock["files"]}
    if {row["file"] for row in closure["components"]} != files:
        raise bundle.BundleError(
            "LOCK_STRUCTURE_INVALID",
            "closure file set must equal the locked files[] set",
        )
    slots = lock["contentIdSlots"]
    parts = {row["part"] for row in slots}
    expected_parts = {"binaryDataN1SmMessage", "binaryDataN2SmInformation", "binaryDataN2SmInformationExt1"}
    if parts != expected_parts:
        raise bundle.BundleError(
            "LOCK_STRUCTURE_INVALID",
            "Content-ID slot mapping must cover the three audited N1 / N2 / N2 Ext1 binary parts",
        )
    if len(slots) != 3:
        raise bundle.BundleError("LOCK_STRUCTURE_INVALID", "expected exactly three Content-ID slot mappings")
    tree = lock["bundle"]["sourceTree"].rstrip("/")
    for row in lock["files"]:
        path = row["path"]
        if path.startswith("/") or "\\" in path or ".." in path.split("/"):
            raise bundle.BundleError(
                "LOCK_STRUCTURE_INVALID",
                f"locked file {path!r} must be a normalized source-root-relative POSIX path",
            )
        if path in {lock["bundle"]["lockPath"], lock["bundle"]["handoffPath"]} or path.startswith(tree + "/"):
            raise bundle.BundleError(
                "LOCK_STRUCTURE_INVALID",
                f"locked file {path!r} must be an original source file, not the manifest or bundle tree",
            )
    return {
        "status": "PASS",
        "sourceCommit": lock["source"]["commit"],
        "sourceSignOff": lock["signOff"]["status"],
        "lockedFiles": len(lock["files"]),
        "closureComponentCount": closure["componentCount"],
        "closureEdges": len(closure["edges"]),
        "crossFileReferences": len(closure["crossFileReferences"]),
        "contentIdSlots": len(slots),
    }


def handoff_gate(lock: dict) -> dict:
    expected = bundle.handoff_from_lock(lock)
    if not HANDOFF_PATH.is_file():
        raise bundle.BundleError("HANDOFF_MISSING", f"consumer handoff fixture is missing: {HANDOFF_PATH}")
    actual = json.loads(HANDOFF_PATH.read_text(encoding="utf-8"))
    if actual != expected:
        raise bundle.BundleError(
            "HANDOFF_DRIFT",
            "consumer handoff fixture differs from the Source Lock; regenerate it with --write-handoff",
        )
    return {
        "status": "PASS",
        "path": str(HANDOFF_PATH.relative_to(ROOT)),
        "documents": len(actual["documents"]),
        "closureComponents": actual["closure"]["componentCount"],
        "contentIdSlots": len(actual["contentIdSlots"]),
        "consumerParsing": "NOT_RUN",
    }


def audited_gate(source_root: Path, lock: dict) -> dict:
    """Rebuild from the pinned OpenAMSM checkout and prove byte identity."""
    rebuilt = bundle.build_source_lock(source_root)
    if bundle.snapshot_projection(rebuilt) != bundle.snapshot_projection(lock):
        raise bundle.BundleError(
            "LOCK_DRIFT",
            "committed Source Lock differs from the lock rebuilt from the audited OpenAMSM checkout",
        )
    result: dict = {"status": "PASS", "lockRebuild": "PASS", "sourceCommit": rebuilt["source"]["commit"]}
    with tempfile.TemporaryDirectory(prefix="sr031-bundle-") as first, tempfile.TemporaryDirectory(
        prefix="sr031-bundle-rebuild-"
    ) as second:
        built = bundle.build_bundle(source_root, lock, Path(first) / "bundle")
        bundle.build_bundle(source_root, lock, Path(second) / "bundle")
        if build_fingerprint(Path(first) / "bundle") != build_fingerprint(Path(second) / "bundle"):
            raise bundle.BundleError("BUILD_NOT_DETERMINISTIC", "two builds of the same snapshot differ")
        verified = bundle.verify_bundle(Path(first) / "bundle", source_root)
        result.update(
            {
                "bundleBuild": "PASS",
                "byteCompare": "PASS",
                "bytesComparedToSource": verified["bytesComparedToSource"],
                "deterministicRebuild": "PASS",
                "filesCopied": built["filesCopied"],
            }
        )
    return result


def build_fingerprint(directory: Path) -> list[tuple[str, bytes]]:
    """Compare bundles structurally without introducing any digest."""
    rows = []
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            rows.append((str(path.relative_to(directory)).replace("\\", "/"), path.read_bytes()))
    return rows


def write_artifacts(source_root: Path) -> dict:
    lock = bundle.build_source_lock(source_root)
    LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    LOCK_PATH.write_bytes((json.dumps(lock, indent=2) + "\n").encode("utf-8"))
    HANDOFF_PATH.write_bytes((json.dumps(bundle.handoff_from_lock(lock), indent=2) + "\n").encode("utf-8"))
    return {"status": "WRITTEN", "lock": str(LOCK_PATH), "handoff": str(HANDOFF_PATH)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SR-031 OpenAMSM OpenAPI 3.0 Source Bundle Publisher gate")
    parser.add_argument("--source-root", type=Path, help="pinned OpenAMSM Source Root checkout to audit")
    parser.add_argument("--build", action="store_true", help="with --source-root: build the release-ready bundle")
    parser.add_argument("--out", type=Path, help="bundle output directory for --build")
    parser.add_argument("--archive", action="store_true", help="with --build: also write the deterministic zip")
    parser.add_argument("--verify-bundle", type=Path, help="verify an already built bundle directory")
    parser.add_argument("--write-lock", action="store_true", help="regenerate the committed Source Lock and handoff")
    parser.add_argument("--release", action="store_true", help="fail-closed release authorization gate")
    parser.add_argument("--authorization", help="approval record written by the protected environment")
    parser.add_argument("--release-archive", help="the archive whose digest the approval binds")
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)

    report: dict = {"ac": SR031_AC}
    try:
        if args.write_lock:
            if args.source_root is None:
                raise bundle.BundleError("SOURCE_ROOT_REQUIRED", "--write-lock requires --source-root")
            report["write"] = write_artifacts(args.source_root)
        lock = load_lock(LOCK_PATH)
        report["structural"] = structural_gate(lock)
        report["handoff"] = handoff_gate(lock)
        if args.source_root is not None:
            report["audited"] = audited_gate(args.source_root, lock)
            if args.build:
                out = args.out or (ROOT / "dist" / "ca-openapi-3gpp-sr031")
                built = bundle.build_bundle(args.source_root, lock, out)
                archive = None
                if args.archive:
                    archive = str(bundle.archive_bundle(out, out.parent / lock["bundle"]["archiveName"]))
                report["bundle"] = {"build": built, "archive": archive}
        else:
            report["audited"] = {
                "status": "NOT_RUN",
                "reason": "no --source-root pinned OpenAMSM checkout supplied; byte-compare against the originals was not executed",
            }
        if args.verify_bundle is not None:
            report["verifyBundle"] = bundle.verify_bundle(args.verify_bundle, args.source_root)
        if args.release:
            authorization = (
                bundle.load_release_authorization(args.authorization)
                if args.authorization
                else None
            )
            report["release"] = bundle.release_gate(
                lock,
                args.verify_bundle or args.out,
                authorization=authorization,
                archive=args.release_archive,
                audited=report.get("audited"),
            )
        report["status"] = "PASS"
    except bundle.BundleError as exc:
        report["status"] = "BLOCKED"
        report["error"] = exc.as_dict()
        if args.json:
            print(json.dumps(report, indent=2, sort_keys=True))
        else:
            print(f"SR-031_SOURCE_BUNDLE_BLOCKED {exc.code}: {exc.message}", file=sys.stderr)
            for blocker in exc.detail.get("blockers", []):
                print(f"  - {blocker}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        print("SR-031 Source Bundle gate")
        print(f"  source commit            : {report['structural']['sourceCommit']}")
        print(f"  source snapshot sign-off : {report['structural']['sourceSignOff']} (external; release requires SIGNED_OFF)")
        print(f"  locked original files    : {report['structural']['lockedFiles']}")
        print(f"  closure components       : {report['structural']['closureComponentCount']}")
        print(f"  closure edges            : {report['structural']['closureEdges']}")
        print(f"  cross-file references    : {report['structural']['crossFileReferences']}")
        print(f"  Content-ID slots         : {report['structural']['contentIdSlots']}")
        print(f"  consumer handoff         : {report['handoff']['status']} ({report['handoff']['path']}); consumer parsing NOT_RUN")
        audited = report["audited"]
        if audited["status"] == "NOT_RUN":
            print(f"  audited byte-compare     : NOT_RUN ({audited['reason']})")
        else:
            print(
                "  audited byte-compare     : PASS "
                f"({audited['bytesComparedToSource']} files, deterministic rebuild PASS)"
            )
        if "verifyBundle" in report:
            print(f"  bundle verify            : {report['verifyBundle']['status']}")
        if "bundle" in report:
            print(f"  bundle directory         : {report['bundle']['build']['bundleDirectory']}")
            if report["bundle"].get("archive"):
                print(f"  deterministic archive    : {report['bundle']['archive']}")
        if "release" in report:
            print("  release gate             : PASS")
        print("SR-031_SOURCE_BUNDLE_STRUCTURE_PASS")
        if audited["status"] == "NOT_RUN":
            print("Note: audited byte-compare / closure-rebuild gate NOT_RUN; pass --source-root to execute it.")
        print("Note: this gate is not Compiler / Plugin / Codec / system E2E acceptance.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
