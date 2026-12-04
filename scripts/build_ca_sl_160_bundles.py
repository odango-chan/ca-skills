#!/usr/bin/env python3
"""CA-SL 1.6.0 lifecycle-Skill Compiler /2 evidence builder.

Snapshots the three active CA-SL 1.6.0 PDU Session lifecycle Skills and their resolved
Interface Package dependencies into deterministic Compiler BuildRequest /2 JSON files,
then runs the official ``skillc2`` 3.0.0 binary for ``check``, ``build`` and ``verify``
per Skill and writes the raw results under ``artifacts/ca-sl-160/``.

This script is evidence tooling, not a publisher: it never publishes, tags or promotes a
Bundle, and it never treats a CANDIDATE dependency fixture as an official release.

The only non-official inputs are:
  * the CANDIDATE Owner MAS Interface Package projected from the fixed Owner 1.6.0
    publication (the Owner release is ``openamsm.mas-publication/v2``, not a Compiler /2
    Interface Package), and
  * the CANDIDATE Host Context Schema-only Interface Package committed under
    ``contracts/ca-sl-1.6.0/fixtures/host-context-1.6.0-CANDIDATE/`` because the Host
    Context Publisher package for 1.6.0 is not released.

Usage (from the repository root):
  python -B scripts/build_ca_sl_160_bundles.py ^
    --compiler C:\\path\\to\\skillc2_v3.0.0_windows_amd64.exe ^
    --owner-release C:\\path\\to\\_rel-owner160\\expanded ^
    --provider-interface C:\\path\\to\\client-tools_3.0.0_windows_amd64\\interface

Requires Python 3.9+ and PyYAML (already used by the SR-031 repository gates).
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - environment guidance only
    raise SystemExit("PyYAML is required: python -m pip install --user pyyaml")

ROOT = Path(__file__).resolve().parents[1]

SKILLS = (
    "establish-pdu-session-mas",
    "modify-pdu-session-mas",
    "release-pdu-session-mas",
)

BUILD_REQUEST_API = "connectionagent.io/compiler-build-request/2"
LANGUAGE_TARGET = "connectionagent.io/v1.6.0"

OWNER_PACKAGE_ID = "urn:openamsm:mas:tool-contracts"
OWNER_PUBLISHER_ID = "openamsm.smf.mas"
OWNER_PUBLISHER_KIND = "owner"
OWNER_VERSION = "1.6.0"


# ---------------------------------------------------------------------------
# deterministic snapshot encoding
# ---------------------------------------------------------------------------


def b64_bytes(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def snapshot_files(root: Path, prefix: str = "") -> list[dict]:
    """Sorted POSIX paths with base64 bytes; deterministic for identical bytes."""
    files = []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        files.append(
            {
                "path": prefix + path.relative_to(root).as_posix(),
                "bytes": b64_bytes(path.read_bytes()),
            }
        )
    return files


def sha256_file(path: Path) -> str:
    return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()


# ---------------------------------------------------------------------------
# CANDIDATE Owner MAS Interface Package (/2) from the fixed Owner publication
# ---------------------------------------------------------------------------


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def build_owner_candidate(owner_expanded: Path, destination: Path) -> dict:
    tool_catalog = load_yaml(owner_expanded / "tool-catalog.yaml")
    capability_contracts = load_yaml(owner_expanded / "capability-contracts.yaml")
    guarantees = load_yaml(owner_expanded / "evidence-guarantees.yaml")
    owner_manifest = json.loads((owner_expanded / "manifest.json").read_text(encoding="utf-8"))
    internal_only = {entry["callable"] for entry in owner_manifest["internalOnly"]}

    if destination.exists():
        shutil.rmtree(destination)
    (destination / "schemas").mkdir(parents=True)

    exports: list[dict] = []
    exported_files: list[dict] = []

    for capability in capability_contracts["spec"]["capabilities"]:
        exports.append(
            {
                "kind": "capability",
                "id": capability["id"],
                "owner": capability["owner"],
                "callables": [callable_entry["id"] for callable_entry in capability["callables"]],
            }
        )

    public_contracts = [
        contract for contract in tool_catalog["spec"]["contracts"] if contract["id"] not in internal_only
    ]
    for contract in public_contracts:
        exports.append(
            {
                "kind": "callable",
                "id": contract["id"],
                "owner": OWNER_PUBLISHER_ID,
                "callableKind": contract["kind"],
                "effect": contract["effect"],
                "inputSchemaRef": contract["inputSchema"]["$ref"],
                "outputSchemaRef": contract["outputSchema"]["$ref"],
            }
        )

    exported_schema_ids: set[str] = set()
    for contract in public_contracts:
        for ref_key, suffix, kind in (
            ("inputSchema", "-input", "input"),
            ("outputSchema", "-output", "output"),
        ):
            ref = contract[ref_key]["$ref"]
            if not ref.endswith(suffix):
                raise SystemExit(f"unexpected Owner schema ref: {ref}")
            stem = ref[len("urn:openamsm:mas:v2:") : -len(suffix)]
            schema_id = f"urn:openamsm:mas:v2:{stem}{suffix}"
            if schema_id in exported_schema_ids:
                continue
            source = owner_expanded / "schemas" / f"{stem}.{kind}.schema.json"
            if not source.is_file():
                raise SystemExit(f"missing Owner schema source for {schema_id}: {source}")
            target = destination / "schemas" / source.name
            shutil.copyfile(source, target)
            exported_files.append({"path": f"schemas/{source.name}"})
            exported_schema_ids.add(schema_id)
            exports.append(
                {
                    "kind": "schema",
                    "id": schema_id,
                    "owner": OWNER_PUBLISHER_ID,
                    "dialect": "g4",
                    "path": f"schemas/{source.name}",
                }
            )

    shutil.copyfile(owner_expanded / "evidence-guarantees.yaml", destination / "evidence-guarantees.yaml")
    exported_files.append({"path": "evidence-guarantees.yaml"})
    # Only export guarantees that at least one PUBLIC producer can satisfy. The
    # fixed Owner publication marks MAS.RECONCILE as internal-only; exporting
    # `mas.exact-original-reconcile` while its only producer is not a public
    # callable would make the candidate internally inconsistent.
    public_guarantee_ids: list[str] = []
    internal_only_guarantee_ids: list[str] = []
    for guarantee_id in sorted(guarantees):
        guarantee = guarantees.get(guarantee_id) or {}
        producers = guarantee.get("producers") or []
        producer_ids = {
            producer.get("id")
            for producer in producers
            if isinstance(producer, dict) and producer.get("id")
        }
        if producer_ids and not (producer_ids - internal_only):
            internal_only_guarantee_ids.append(guarantee_id)
            continue
        public_guarantee_ids.append(guarantee_id)
        exports.append(
            {
                "kind": "evidenceGuarantee",
                "id": guarantee_id,
                "owner": OWNER_PUBLISHER_ID,
                "path": "evidence-guarantees.yaml",
            }
        )

    exported_files.append({"path": "CANDIDATE-NOTICE.md"})
    (destination / "CANDIDATE-NOTICE.md").write_text(
        "# CANDIDATE — not an official Publisher release\n\n"
        "CANDIDATE / TEST_FIXTURE_ONLY projection of the fixed Owner MAS 1.6.0 publication\n"
        "(`openamsm.mas-publication/v2`, `urn:openamsm:mas:tool-contracts` version 1.6.0,\n"
        f"release {owner_manifest.get('release')}, owner `{owner_manifest.get('owner', {}).get('id')}`)\n"
        "onto `connectionagent.io/interface-package/2` for local Compiler evidence only.\n"
        "Not a publication, not redistributable as an official dependency.\n\n"
        "Internal-only Owner callables are excluded from the public closure; the following\n"
        "evidence guarantees are therefore NOT exported because all their producers are\n"
        f"internal-only: {', '.join(internal_only_guarantee_ids) or 'none'}.\n",
        encoding="utf-8",
    )
    manifest = {
        "apiVersion": "connectionagent.io/interface-package/2",
        "packageId": OWNER_PACKAGE_ID,
        "version": OWNER_VERSION,
        "languageTarget": LANGUAGE_TARGET,
        "publisher": {"id": OWNER_PUBLISHER_ID, "kind": OWNER_PUBLISHER_KIND},
        "dependencies": [],
        "exports": exports,
        "files": sorted(exported_files, key=lambda entry: entry["path"]),
    }
    (destination / "package.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


# ---------------------------------------------------------------------------
# resolved dependency snapshots
# ---------------------------------------------------------------------------


def resolved_dependencies(owner_candidate: Path, provider_interface: Path, host_context: Path) -> list[dict]:
    dependencies = []

    def add(dependency_id: str, root: Path, manifest: dict) -> None:
        dependencies.append(
            {
                "dependencyId": dependency_id,
                "kind": "interface-package",
                "stablePackageId": manifest["packageId"],
                "version": manifest["version"],
                "publisher": manifest["publisher"],
                "languageTarget": manifest["languageTarget"],
                "interfacePackagePath": "package.json",
                "files": snapshot_files(root),
            }
        )

    host_manifest = json.loads((host_context / "package.json").read_text(encoding="utf-8"))
    owner_manifest = json.loads((owner_candidate / "package.json").read_text(encoding="utf-8"))
    provider_manifest = json.loads((provider_interface / "package.json").read_text(encoding="utf-8"))
    add("host-context", host_context, host_manifest)
    add("mas", owner_candidate, owner_manifest)
    add("provider", provider_interface, provider_manifest)
    return dependencies


def build_request(skill: str, dependencies: list[dict]) -> dict:
    skill_root = ROOT / "skills" / skill
    if not skill_root.is_dir():
        raise SystemExit(f"active Skill package is missing: skills/{skill}")
    return {
        "apiVersion": BUILD_REQUEST_API,
        "languageTarget": LANGUAGE_TARGET,
        "files": snapshot_files(skill_root, prefix=f"skills/{skill}/"),
        "resolvedDependencies": dependencies,
    }


# ---------------------------------------------------------------------------
# compiler invocation
# ---------------------------------------------------------------------------


def run(command: list[str]) -> tuple[int, str, str]:
    completed = subprocess.run(
        command, capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    return completed.returncode, completed.stdout, completed.stderr


def parse_result(stdout: str) -> dict:
    text = stdout.strip()
    if not text:
        return {"parseError": "empty compiler stdout"}
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        return {"parseError": str(error), "raw": text}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--compiler", required=True, type=Path, help="official skillc2_v3.0.0 compiler executable")
    parser.add_argument(
        "--owner-release",
        required=True,
        type=Path,
        help="fixed Owner MAS 1.6.0 expanded publication directory",
    )
    parser.add_argument(
        "--provider-interface",
        required=True,
        type=Path,
        help="Provider v3.0.0 connectionagent.io/interface-package/2 directory",
    )
    parser.add_argument(
        "--host-context",
        type=Path,
        default=ROOT / "contracts/ca-sl-1.6.0/fixtures/host-context-1.6.0-CANDIDATE",
        help="CANDIDATE Host Context Schema-only Interface Package",
    )
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts/ca-sl-160", help="evidence output directory")
    parser.add_argument(
        "--work-dir",
        type=Path,
        default=ROOT / "artifacts/ca-sl-160/_work",
        help="generated CANDIDATE interface package directory (not committed)",
    )
    args = parser.parse_args(argv)

    if not args.compiler.is_file():
        raise SystemExit(f"compiler executable not found: {args.compiler}")
    owner_candidate = args.work_dir / "interface-packages" / "owner-mas-1.6.0-CANDIDATE"
    owner_candidate.parent.mkdir(parents=True, exist_ok=True)
    owner_manifest = build_owner_candidate(args.owner_release, owner_candidate)

    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    dependencies = resolved_dependencies(owner_candidate, args.provider_interface, args.host_context)

    git_head = ""
    git_status = ""
    try:
        git_head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True
        ).stdout.strip()
        git_status = subprocess.run(
            ["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True
        ).stdout.strip()
    except OSError:
        pass

    summary = {
        "schema": "ca-skills.ca-sl-160.build-evidence/1",
        "languageTarget": LANGUAGE_TARGET,
        "compiler": {
            "path": str(args.compiler),
            "sha256": sha256_file(args.compiler),
        },
        "authorSource": {
            "gitHead": git_head,
            "dirty": bool(git_status),
            "gitStatus": git_status.splitlines(),
        },
        "dependencies": [
            {
                "dependencyId": dependency["dependencyId"],
                "stablePackageId": dependency["stablePackageId"],
                "version": dependency["version"],
                "publisher": dependency["publisher"],
                "kind": dependency["kind"],
                "official": dependency["dependencyId"] == "provider",
                "note": (
                    "OFFICIAL Provider v3.0.0 Interface Package"
                    if dependency["dependencyId"] == "provider"
                    else "CANDIDATE Interface Package (not an official publication)"
                ),
            }
            for dependency in dependencies
        ],
        "candidateOwnerPackage": {
            "packageId": owner_manifest["packageId"],
            "version": owner_manifest["version"],
            "publisher": owner_manifest["publisher"],
        },
        "skills": [],
    }

    exit_code = 0
    for skill in SKILLS:
        skill_dir = out / skill
        artifact_dir = skill_dir / "artifact"
        skill_dir.mkdir(parents=True, exist_ok=True)
        request = build_request(skill, dependencies)
        request_path = skill_dir / "build-request.json"
        request_path.write_text(json.dumps(request, indent=2), encoding="utf-8")

        record: dict = {
            "skill": skill,
            "buildRequest": {
                "path": str(request_path.relative_to(out)),
                "sha256": sha256_file(request_path),
                "fileCount": len(request["files"]),
                "dependencyCount": len(request["resolvedDependencies"]),
            },
            "commands": [],
        }

        check_code, check_out, check_err = run([str(args.compiler), "check", "--request", str(request_path)])
        (skill_dir / "check-result.json").write_text(check_out, encoding="utf-8")
        record["commands"].append(
            {
                "command": f'skillc2 check --request {request_path.name}',
                "exitCode": check_code,
                "success": parse_result(check_out).get("success", False),
                "diagnostics": parse_result(check_out).get("diagnostics", []),
                "stderr": check_err.strip(),
            }
        )
        if check_code != 0 or not parse_result(check_out).get("success", False):
            exit_code = 1

        shutil.rmtree(artifact_dir, ignore_errors=True)
        build_code, build_out, build_err = run(
            [str(args.compiler), "build", "--request", str(request_path), "--out", str(artifact_dir)]
        )
        (skill_dir / "build-result.json").write_text(build_out, encoding="utf-8")
        build_result = parse_result(build_out)
        record["commands"].append(
            {
                "command": f'skillc2 build --request {request_path.name} --out artifact',
                "exitCode": build_code,
                "success": build_result.get("success", False),
                "diagnostics": build_result.get("diagnostics", []),
                "outputFiles": [
                    output.get("path") for output in build_result.get("outputFiles", [])
                ],
                "stderr": build_err.strip(),
            }
        )
        if build_code != 0 or not build_result.get("success", False):
            exit_code = 1

        if artifact_dir.is_dir():
            verify_code, verify_out, verify_err = run(
                [str(args.compiler), "verify", "--request", str(request_path), "--artifact", str(artifact_dir)]
            )
        else:
            verify_code, verify_out, verify_err = 1, "", "artifact directory was not produced by build"
        (skill_dir / "verify-result.json").write_text(verify_out, encoding="utf-8")
        verify_result = parse_result(verify_out)
        record["commands"].append(
            {
                "command": f'skillc2 verify --request {request_path.name} --artifact artifact',
                "exitCode": verify_code,
                "success": verify_result.get("success", False),
                "diagnostics": verify_result.get("diagnostics", []),
                "stderr": verify_err.strip(),
            }
        )
        if verify_code != 0 or not verify_result.get("success", False):
            exit_code = 1

        summary["skills"].append(record)
        (out / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
