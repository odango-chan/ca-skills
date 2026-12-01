#!/usr/bin/env python3
"""Interim SR-031 -> Compiler /2 bridge: Schema-only Interface Package.

The formal SR-031 deliverable is the byte-identical OpenAPI Source Bundle plus
its Source Lock and consumer handoff. An external Source Bundle *dependency
kind* is not frozen yet, so the interim consumption path defined by the frozen
Compiler `/2` contract is a **Schema-only Interface Package**:

- `connectionagent.io/interface-package/2`
- `languageTarget = connectionagent.io/v1.6.0`
- `publisher.kind = 3gpp-common`
- exactly one `schema` export selecting the audited `requestBody` root via
  `dialect: openapi-3.0`, `path: openapi-source/<rootDocument>` and the exact
  `jsonPointer` of the selected Schema Component
- every audited YAML document declared in `files[]`, copied byte-for-byte
- no digest / checksum / signature / trust field anywhere

This bridge does not modify, normalize or re-serialize the YAML. It does not
freeze a wire format: it is an INTERIM consumer shape derived from the frozen
Compiler `/2` contract, and it must be re-reviewed when SR-031 freezes its
Source Bundle dependency kind. A package produced here is *consumable but not
qualified*: it is not SR-031 product acceptance, not Compiler product
acceptance, and it does not change any AC state.

Usage:
    python -B scripts/sr031_schema_only_package.py \
        --bundle dist/ca-openapi-3gpp-sr031 \
        --out dist/ca-openapi-3gpp-sr031-interface-package \
        [--require-release-ready] [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sr031_bundle as bundle  # noqa: E402

try:  # jsonschema is a pinned CI dependency of the SR-031 publisher workflow
    from jsonschema import Draft202012Validator  # type: ignore
except Exception:  # pragma: no cover - explicit error instead of silent skip
    Draft202012Validator = None  # type: ignore

INTERFACE_PACKAGE_API_VERSION = "connectionagent.io/interface-package/2"
LANGUAGE_TARGET = "connectionagent.io/v1.6.0"
PUBLISHER_ID = "urn:connectionagent:ca-skills:sr-031"
PUBLISHER_KIND = "3gpp-common"
BRIDGE_VERSION = "0.1.0-proposed"
SCHEMA_PATH = ROOT / "contracts/sr-031/interface-package-2.schema.json"
FORBIDDEN_FIELDS = ("sha256", "digest", "checksum", "signature", "trust")
STANDARD_PATTERN = re.compile(r"(?:3GPP\s+)?TS\s*(\d+\.\d+)")


class BridgeError(Exception):
    """Fail-closed bridge error with a stable code."""

    def __init__(self, code: str, message: str, detail: Any | None = None):
        super().__init__(message)
        self.code = code
        self.detail = detail

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": str(self), "detail": self.detail}


def owner_authority(selection: dict[str, Any]) -> str:
    """Derive the 3GPP authority identity for the selected standard."""
    name = str((selection.get("standard") or {}).get("name") or "")
    match = STANDARD_PATTERN.search(name)
    if match is None:
        raise BridgeError("STANDARD_UNIDENTIFIED", f"cannot derive authority from standard name {name!r}")
    return "urn:3gpp:ts:" + match.group(1)


def assert_no_forbidden_fields(node: Any, path: str = "$") -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            if any(token in str(key).lower() for token in FORBIDDEN_FIELDS):
                raise BridgeError("FORBIDDEN_FIELD", f"{path}.{key}: forbidden digest/trust field")
            assert_no_forbidden_fields(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            assert_no_forbidden_fields(value, f"{path}[{index}]")


def load_contract_schema() -> dict[str, Any]:
    if not SCHEMA_PATH.is_file():
        raise BridgeError("CONTRACT_SCHEMA_MISSING", f"pinned /2 schema is missing: {SCHEMA_PATH}")
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def validate_interface_package(package: dict[str, Any]) -> None:
    if Draft202012Validator is None:
        raise BridgeError("JSONSCHEMA_UNAVAILABLE", "jsonschema is required to validate the /2 package")
    validator = Draft202012Validator(load_contract_schema())
    errors = sorted(validator.iter_errors(package), key=lambda error: list(error.path))
    if errors:
        first = errors[0]
        location = "/".join(str(part) for part in first.path) or "$"
        raise BridgeError(
            "INTERFACE_PACKAGE_INVALID",
            f"{location}: {first.message}",
            {"errorCount": len(errors)},
        )


def build_package_manifest(lock: dict[str, Any]) -> dict[str, Any]:
    """Derive the Schema-only /2 manifest from the SR-031 Source Lock."""
    source_tree = str(lock["bundle"]["sourceTree"]).rstrip("/")
    selection = lock["selection"]
    if not source_tree:
        raise BridgeError("BUNDLE_LAYOUT_INVALID", "Source Lock bundle.sourceTree is empty")
    root_document = str(selection["rootDocument"])
    root_pointer = str(selection["jsonPointer"])
    if not root_pointer.startswith("/"):
        raise BridgeError("SELECTION_POINTER_INVALID", "selection.jsonPointer must be a JSON Pointer")
    manifest_pointer = "#" + root_pointer
    documents = lock["files"]
    if not documents:
        raise BridgeError("CLOSURE_EMPTY", "Source Lock declares no files")
    root_path = source_tree + "/" + root_document
    if root_path not in {source_tree + "/" + row["path"] for row in documents}:
        raise BridgeError("ROOT_DOCUMENT_NOT_LOCKED", f"selected root document is not locked: {root_document}")

    identity = lock["bundle"]["identity"]
    export_id = identity + ":request-schema-root"
    manifest = {
        "apiVersion": INTERFACE_PACKAGE_API_VERSION,
        "packageId": identity,
        "version": BRIDGE_VERSION,
        "languageTarget": LANGUAGE_TARGET,
        "publisher": {"id": PUBLISHER_ID, "kind": PUBLISHER_KIND},
        "dependencies": [],
        "exports": [
            {
                "kind": "schema",
                "id": export_id,
                "owner": owner_authority(selection),
                "dialect": "openapi-3.0",
                "path": root_path,
                "pointer": manifest_pointer,
            }
        ],
        "files": [{"path": source_tree + "/" + row["path"]} for row in documents],
    }
    assert_no_forbidden_fields(manifest)
    return manifest


def build_schema_only_package(
    bundle_dir: str | Path,
    out_dir: str | Path,
    *,
    require_release_ready: bool = False,
) -> dict[str, Any]:
    """Build and validate the interim Schema-only /2 Interface Package."""
    bundle_path = Path(bundle_dir)
    report = bundle.verify_bundle(bundle_path)
    lock = json.loads((bundle_path / "source-bundle.lock.json").read_text(encoding="utf-8"))
    status = str(lock.get("status") or "")
    if require_release_ready and status != "RELEASE_READY":
        raise BridgeError(
            "SOURCE_LOCK_NOT_RELEASE_READY",
            f"Source Lock status is {status or '<missing>'}; only RELEASE_READY may be packaged for release",
        )

    manifest = build_package_manifest(lock)
    validate_interface_package(manifest)

    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    source_tree = str(lock["bundle"]["sourceTree"]).rstrip("/")
    for row in lock["files"]:
        source = bundle_path / source_tree / Path(*row["path"].split("/"))
        target = out / source_tree / Path(*row["path"].split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        # Byte copy only: never load/dump/normalize the YAML.
        target.write_bytes(source.read_bytes())
    manifest_path = out / "package.json"
    manifest_path.write_bytes(
        (json.dumps(manifest, indent=2, ensure_ascii=True, sort_keys=False) + "\n").encode("utf-8")
    )
    verify_schema_only_package(out, bundle_path)
    return {
        "status": "PASS",
        "bundleIdentity": lock["bundle"]["identity"],
        "packageId": manifest["packageId"],
        "exportId": manifest["exports"][0]["id"],
        "rootDocument": lock["selection"]["rootDocument"],
        "rootJsonPointer": lock["selection"]["jsonPointer"],
        "sourceLockStatus": status,
        "files": len(manifest["files"]),
        "schemaOnly": True,
        "bundleGate": report.get("status"),
    }


def verify_schema_only_package(package_dir: str | Path, bundle_dir: str | Path | None = None) -> dict[str, Any]:
    """Verify a built Schema-only package: /2 shape, files and byte copies.

    With ``bundle_dir`` the copied YAML bytes are additionally compared with the
    SR-031 bundle documents, so a tampered package fails closed.
    """
    path = Path(package_dir)
    manifest_path = path / "package.json"
    if not manifest_path.is_file():
        raise BridgeError("PACKAGE_MANIFEST_MISSING", "package.json is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert_no_forbidden_fields(manifest)
    validate_interface_package(manifest)
    exports = manifest.get("exports") or []
    kinds = {str(export.get("kind")) for export in exports}
    if kinds != {"schema"}:
        raise BridgeError("NOT_SCHEMA_ONLY", f"expected only schema exports, got {sorted(kinds)}")
    roots = [export for export in exports if str(export.get("pointer", "")).startswith("#/")]
    if len(roots) != 1:
        raise BridgeError("ROOT_EXPORT_COUNT_INVALID", "Schema-only bridge package must select exactly one root pointer")
    root = roots[0]
    if root.get("dialect") != "openapi-3.0":
        raise BridgeError("ROOT_DIALECT_INVALID", f"root export dialect is {root.get('dialect')!r}")
    declared = [str(row["path"]) for row in manifest.get("files") or []]
    if root["path"] not in declared:
        raise BridgeError("ROOT_PATH_UNDECLARED", "root export path is not declared in files[]")
    source_tree = ""
    bundle_path = Path(bundle_dir) if bundle_dir is not None else None
    if bundle_path is not None:
        reference_lock = json.loads((bundle_path / "source-bundle.lock.json").read_text(encoding="utf-8"))
        source_tree = str(reference_lock["bundle"]["sourceTree"]).rstrip("/")
    for relative in declared:
        if relative.startswith("/") or ".." in relative.split("/"):
            raise BridgeError("PATH_INVALID", f"declared path escapes the package: {relative}")
        target = path / Path(*relative.split("/"))
        if not target.is_file():
            raise BridgeError("PACKAGE_FILE_MISSING", f"declared file is missing: {relative}")
        if bundle_path is not None:
            prefix = source_tree + "/" if source_tree else ""
            if not relative.startswith(prefix):
                raise BridgeError("PATH_INVALID", f"declared path is outside the bundle source tree: {relative}")
            bundled = bundle_path / Path(*relative.split("/"))
            if not bundled.is_file() or bundled.read_bytes() != target.read_bytes():
                raise BridgeError("PACKAGE_BYTES_DRIFT", f"copied bytes differ from the SR-031 bundle: {relative}")
    return {
        "status": "PASS",
        "packageId": manifest["packageId"],
        "exportId": root["id"],
        "rootPath": root["path"],
        "rootPointer": root["pointer"],
        "files": len(declared),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="SR-031 Source Bundle -> Schema-only Compiler /2 Interface Package (interim)")
    parser.add_argument("--bundle", required=True, help="built SR-031 bundle directory")
    parser.add_argument("--out", required=True, help="output directory for the Schema-only /2 package")
    parser.add_argument(
        "--require-release-ready",
        action="store_true",
        help="refuse unless the Source Lock status is RELEASE_READY",
    )
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = parser.parse_args(argv)
    try:
        report = build_schema_only_package(args.bundle, args.out, require_release_ready=args.require_release_ready)
    except bundle.BundleError as error:
        report = {"status": "FAIL", "code": error.code, "message": str(error), "detail": error.detail}
        print(json.dumps(report, indent=2, ensure_ascii=True))
        return 1
    except BridgeError as error:
        report = {"status": "FAIL", **error.as_dict()}
        print(json.dumps(report, indent=2, ensure_ascii=True))
        return 1
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=True))
    else:
        print(
            "PASS Schema-only /2 package: "
            f"{report['packageId']} -> {report['exportId']} "
            f"({'/'.join(report['rootDocument'].split('/')[1:])}{report['rootJsonPointer']}, "
            f"{report['files']} files, source lock {report['sourceLockStatus']})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
