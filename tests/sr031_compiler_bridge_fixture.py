"""Build the Compiler-side SR-031 bridge fixture package on demand.

The Compiler external OAS3 resolver accepts package-relative `$ref` file parts
inside the pinned snapshot. The production 3GPP documents use same-directory
refs, so this synthetic fixture (``tests/fixtures/sr-031/compiler-bridge``) also
uses same-directory refs and can drive the Compiler gate on Linux CI without
redistributing 3GPP YAML.

The produced package is an interim Schema-only `connectionagent.io/interface-
package/2` bridge artifact (see ``scripts/sr031_schema_only_package.py``). It is
not SR-031 product acceptance and not a frozen wire format.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import sr031_bundle as bundle  # noqa: E402
import sr031_schema_only_package as bridge  # noqa: E402

FIXTURE = ROOT / "tests/fixtures/sr-031/compiler-bridge"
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
    "standard/root.yaml": {"name": "3GPP TS 99.999", "version": "0.0.1"},
    "standard/TS29571_CommonData.yaml": {"name": "3GPP TS 99.998", "version": "0.0.1"},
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
    audited = {}
    for relative, standard in FILE_STANDARDS.items():
        audited[relative] = {**fixture_identity(reference / relative), "standard": dict(standard)}
    return {
        "source": {
            "repository": "https://example.invalid/synthetic-openamsm",
            "commit": "0" * 40,
            "sourceRoot": "synthetic/",
            "openapitoolsRelease": "synthetic-fixture",
        },
        "selection": dict(SELECTION),
        "auditedFiles": audited,
    }


def build_package(out_dir: str | Path, reference: Path = FIXTURE) -> dict:
    """Build a valid synthetic SR-031 Schema-only /2 package at ``out_dir``."""
    out = Path(out_dir)
    if out.exists():
        import shutil

        shutil.rmtree(out)
    with tempfile.TemporaryDirectory(prefix="sr031-compiler-bridge-") as tmp:
        tmp_path = Path(tmp)
        snapshot = tmp_path / "snapshot"
        import shutil

        shutil.copytree(reference, snapshot)
        lock = bundle.build_source_lock(snapshot, make_seed(snapshot))
        built = tmp_path / "bundle"
        bundle.build_bundle(snapshot, lock, built)
        return bridge.build_schema_only_package(built, out)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 1:
        print("usage: sr031_compiler_bridge_fixture.py <out-dir>")
        return 2
    report = build_package(argv[0])
    print(f"PASS synthetic SR-031 bridge package: {report['packageId']} -> {report['exportId']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
