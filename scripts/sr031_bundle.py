#!/usr/bin/env python3
"""SR-031 OpenAMSM OpenAPI 3.0 Source Bundle publisher and verifier.

This module implements the deterministic, byte-preserving publisher defined by
SR-031 (3GPP OpenAPI original Source Bundle) and EC01.3GPP:

* a Source Lock pins one OpenAMSM commit, the locked Source Root, the four
  audited standard files by Git blob id and byte length (no per-file digest),
  the selected ``PostSmContexts.requestBody`` surface, the exact
  ``components/schemas`` root pointer and the full reachable ``$ref`` closure;
* the bundle copies the original files as raw bytes at their original relative
  paths; the manifest/lock/handoff live outside the YAML tree;
* closure resolution is selection-scoped and lazy: only references reachable
  from the selected surface are followed. A missing closure file, a dangling
  JSON Pointer, a reference cycle or a target that normalizes outside the
  Source Root fails closed. A ``../`` reference that stays inside the Source
  Root after normalization is allowed. References from unselected operations
  are never eagerly resolved;
* no YAML load/dump, formatting, re-serialization, key reordering, encoding or
  newline conversion is used to produce bundle bytes. YAML parsing is used
  read-only to discover ``$ref`` edges (a closure cannot be discovered
  otherwise) and to assert the audited OAS 3.0 identities.

Source-locator verification uses Git's own content-addressed blob id
(``sha1("blob <len>\\0" + bytes)``). That is the SR-031 approved source
locator, not an additional digest/trust mechanism; no ``sha256``/``digest``/
``checksum``/``signature`` field is introduced anywhere.
"""
from __future__ import annotations

import hashlib
import json
import os
import posixpath
import shutil
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import unquote

import yaml

API_VERSION = "connectionagent.io/openapi-source-bundle-lock/0alpha1"
KIND = "OpenAPISourceBundleLock"
HANDOFF_API_VERSION = "connectionagent.io/openapi-source-bundle-handoff/0alpha1"
HANDOFF_KIND = "OpenAPISourceBundleHandoff"

#: The audited OpenAMSM snapshot from SR-031 section 1 and EC01.3GPP section 2.
#: These constants are the immutable source identity of this release candidate.
#: A newer OpenAMSM snapshot is a *new* bundle identity and must update them.
SR031_SEED: dict[str, Any] = {
    "source": {
        "repository": "https://github.com/odango-chan/env-openamsm",
        "commit": "dc83ccbf5be54dcc7112dd43ba95ea6fa5975550",
        "sourceRoot": "upstream/openamsm/lib/sbi/support/r19-20260402-openapitools-7.20.0/",
        "openapitoolsRelease": "r19-20260402-openapitools-7.20.0",
    },
    "selection": {
        "rootDocument": "standard/TS29502_Nsmf_PDUSession.yaml",
        "httpMethod": "POST",
        "path": "/sm-contexts",
        "operationId": "PostSmContexts",
        "surface": "requestBody",
        "mediaType": "multipart/related",
        "part": "jsonData",
        "jsonPointer": "/components/schemas/SmContextCreateData",
        "standard": {"name": "3GPP TS 29.502", "version": "19.5.0"},
    },
    "auditedFiles": {
        "standard/TS29502_Nsmf_PDUSession.yaml": {
            "gitBlob": "3572be0315a782691ce8b5546b7bc1d5b22fcd64",
            "byteLength": 203425,
            "standard": {"name": "3GPP TS 29.502", "version": "19.5.0"},
            "openapi": "3.0.0",
            "info": {"title": "Nsmf_PDUSession", "version": "1.4.0"},
            "externalDocsStandard": "3GPP TS 29.502 V19.5.0",
        },
        "standard/TS29571_CommonData.yaml": {
            "gitBlob": "e09e9bb4aef0cf24aee008da06b1ef0023475efb",
            "byteLength": 248010,
            "standard": {"name": "3GPP TS 29.571", "version": "19.6.0"},
            "openapi": "3.0.0",
            "info": {"title": "Common Data Types", "version": "1.6.1"},
            "externalDocsStandard": "3GPP TS 29.571",
        },
        "standard/TS29510_Nnrf_NFManagement.yaml": {
            "gitBlob": "59d115ee6c7f4854aa123ad0c4ff7112fa879d73",
            "byteLength": 204917,
            "standard": {"name": "3GPP TS 29.510", "version": "19.6.0"},
            "openapi": "3.0.0",
            "info": {"title": "NRF NFManagement Service", "version": "1.4.1"},
            "externalDocsStandard": "3GPP TS 29.510 V19.6.0",
        },
        "standard/TS29518_Namf_Communication.yaml": {
            "gitBlob": "b695453dad07d1dd7b0d9a5ee28a80a71fee805d",
            "byteLength": 171163,
            "standard": {"name": "3GPP TS 29.518", "version": "19.6.0"},
            "openapi": "3.0.0",
            "info": {"title": "Namf_Communication", "version": "1.4.1"},
            "externalDocsStandard": "3GPP TS 29.518 V19.6.0",
        },
    },
}

#: Frozen SR-031 section 3 Content-ID slot mapping. The property names on
#: ``SmContextCreateData`` reference TS 29.571 ``RefToBinaryData``; each maps to
#: exactly one declared multipart binary part and media type.
CONTENT_ID_SLOT_RULES: tuple[tuple[str, str, str], ...] = (
    ("n1SmMsg", "binaryDataN1SmMessage", "application/vnd.3gpp.5gnas"),
    ("n2SmInfo", "binaryDataN2SmInformation", "application/vnd.3gpp.ngap"),
    ("n2SmInfoExt1", "binaryDataN2SmInformationExt1", "application/vnd.3gpp.ngap"),
)

REF_TO_BINARY_DATA = "TS29571_CommonData.yaml#/components/schemas/RefToBinaryData"


class BundleError(Exception):
    """Fail-closed Source Bundle error with a stable machine code."""

    def __init__(self, code: str, message: str, detail: dict[str, Any] | None = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.detail = detail or {}

    def as_dict(self) -> dict[str, Any]:
        return {"code": self.code, "message": self.message, "detail": self.detail}


def _forbidden_key_re():
    global FORBIDDEN_KEY_RE
    if FORBIDDEN_KEY_RE is None:
        import re

        FORBIDDEN_KEY_RE = re.compile(r"(?i)(sha-?1|sha-?256|sha-?512|digest|checksum|checksums|signature|packagehash)")
    return FORBIDDEN_KEY_RE


# ---------------------------------------------------------------------------
# Git blob identity (source locator; not a new digest mechanism)
# ---------------------------------------------------------------------------

def git_blob_id(data: bytes) -> str:
    """Return the Git blob object id for raw file bytes (SHA-1, Git format)."""
    header = b"blob " + str(len(data)).encode("ascii") + b"\x00"
    return hashlib.sha1(header + data).hexdigest()


# ---------------------------------------------------------------------------
# JSON Pointer (RFC 6901) helpers
# ---------------------------------------------------------------------------

def pointer_tokens(pointer: str) -> list[str]:
    if pointer == "":
        return []
    if not pointer.startswith("/"):
        raise BundleError("REF_POINTER_INVALID", f"JSON Pointer must start with '/': {pointer!r}")
    tokens = []
    for raw in pointer.split("/")[1:]:
        token = unquote(raw)
        tokens.append(token.replace("~1", "/").replace("~0", "~"))
    return tokens


def join_pointer(base: str, token: str) -> str:
    escaped = token.replace("~", "~0").replace("/", "~1")
    return f"{base}/{escaped}" if base else f"/{escaped}"


def resolve_pointer(document: Any, pointer: str, *, origin: str = "") -> Any:
    current = document
    for index, token in enumerate(pointer_tokens(pointer)):
        if isinstance(current, list):
            try:
                current = current[int(token)]
            except (ValueError, IndexError) as exc:
                raise BundleError(
                    "REF_POINTER_NOT_FOUND",
                    f"JSON Pointer {pointer!r} does not resolve (token {index}: {token!r})",
                    {"pointer": pointer, "origin": origin},
                ) from exc
        elif isinstance(current, dict):
            if token not in current:
                raise BundleError(
                    "REF_POINTER_NOT_FOUND",
                    f"JSON Pointer {pointer!r} does not resolve (token {index}: {token!r})",
                    {"pointer": pointer, "origin": origin},
                )
            current = current[token]
        else:
            raise BundleError(
                "REF_POINTER_NOT_FOUND",
                f"JSON Pointer {pointer!r} descends into a scalar at token {index}",
                {"pointer": pointer, "origin": origin},
            )
    return current


# ---------------------------------------------------------------------------
# Selection-scoped lazy reference closure
# ---------------------------------------------------------------------------

@dataclass
class Edge:
    from_file: str
    from_pointer: str
    raw_ref: str
    to_file: str
    to_pointer: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "from": {"file": self.from_file, "pointer": self.from_pointer},
            "raw": self.raw_ref,
            "to": {"file": self.to_file, "pointer": self.to_pointer},
            "external": self.to_file != self.from_file,
        }


@dataclass
class Closure:
    components: dict[tuple[str, str], list[Edge]] = field(default_factory=dict)

    @property
    def count(self) -> int:
        return len(self.components)

    def files(self) -> list[str]:
        return sorted({file for file, _ in self.components})

    def components_json(self) -> list[dict[str, Any]]:
        rows = []
        for (file, pointer) in sorted(self.components):
            edges = sorted(self.components[(file, pointer)], key=lambda e: (e.raw_ref, e.to_file, e.to_pointer))
            rows.append(
                {
                    "file": file,
                    "pointer": pointer,
                    "refs": [edge.as_dict() for edge in edges],
                }
            )
        return rows

    def edges_json(self) -> list[dict[str, Any]]:
        edges = [edge for bucket in self.components.values() for edge in bucket]
        unique = {(e.from_file, e.from_pointer, e.raw_ref, e.to_file, e.to_pointer): e for e in edges}
        return [unique[key].as_dict() for key in sorted(unique)]


def _split_reference(raw: str, *, origin_file: str) -> tuple[str, str]:
    """Split a ``$ref`` into (document-part, fragment) before any decoding."""
    if not isinstance(raw, str) or raw == "":
        raise BundleError("REF_INVALID", f"empty or non-string $ref in {origin_file}", {"ref": raw})
    file_part, separator, fragment = raw.partition("#")
    return file_part, (fragment if separator else "")


def normalize_reference_target(source_root: Path, origin_file: str, raw_ref: str) -> tuple[str, str]:
    """Resolve one ``$ref`` against ``origin_file`` inside the locked Source Root.

    Returns ``(relative_posix_path, json_pointer)``. Fails closed for remote,
    absolute or escaping targets. A ``../`` segment that stays inside the
    Source Root after normalization is allowed.
    """
    file_part, fragment = _split_reference(raw_ref, origin_file=origin_file)
    if "://" in file_part or file_part.startswith("file:") or file_part.startswith("//"):
        raise BundleError(
            "REF_TARGET_FORBIDDEN",
            f"remote/absolute URI $ref is not allowed: {raw_ref!r}",
            {"ref": raw_ref, "originFile": origin_file},
        )
    if file_part.startswith("/") or file_part.startswith("\\") or ":" in file_part.split("/")[0]:
        raise BundleError(
            "REF_TARGET_FORBIDDEN",
            f"absolute filesystem $ref is not allowed: {raw_ref!r}",
            {"ref": raw_ref, "originFile": origin_file},
        )
    decoded_file = unquote(file_part)
    if not decoded_file:
        target_file = origin_file
    else:
        origin_dir = posixpath.dirname(origin_file)
        joined = posixpath.normpath(posixpath.join(origin_dir, decoded_file))
        if joined.startswith("../") or joined == ".." or os.path.isabs(joined):
            raise BundleError(
                "REF_ESCAPES_SOURCE_ROOT",
                f"$ref normalizes outside the locked Source Root: {raw_ref!r}",
                {"ref": raw_ref, "originFile": origin_file, "normalized": joined},
            )
        target_file = joined
    pointer = "/" + fragment.lstrip("/") if fragment else ""
    if fragment and not fragment.startswith("/"):
        raise BundleError(
            "REF_POINTER_INVALID",
            f"fragment is not an RFC 6901 JSON Pointer: {raw_ref!r}",
            {"ref": raw_ref, "originFile": origin_file},
        )
    # Validate the pointer decodes (does not require the target document yet).
    pointer_tokens(pointer)
    return target_file, pointer


class DocumentStore:
    """Read-only document access. Bytes are never rewritten."""

    def __init__(self, source_root: Path):
        self.source_root = source_root.resolve()
        self._cache: dict[str, Any] = {}
        self._bytes: dict[str, bytes] = {}

    def absolute(self, relative: str) -> Path:
        return (self.source_root / relative).resolve()

    def bytes_of(self, relative: str) -> bytes:
        if relative not in self._bytes:
            path = self.absolute(relative)
            if not path.is_file():
                raise BundleError(
                    "CLOSURE_FILE_MISSING",
                    f"referenced closure file is missing: {relative}",
                    {"file": relative},
                )
            self._bytes[relative] = path.read_bytes()
        return self._bytes[relative]

    def document(self, relative: str) -> Any:
        if relative not in self._cache:
            raw = self.bytes_of(relative)
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                raise BundleError(
                    "SOURCE_NOT_UTF8",
                    f"source document is not UTF-8: {relative}",
                    {"file": relative},
                ) from exc
            try:
                self._cache[relative] = yaml.safe_load(text)
            except yaml.YAMLError as exc:
                raise BundleError(
                    "SOURCE_YAML_PARSE_FAILED",
                    f"source document cannot be parsed for $ref discovery: {relative}: {exc}",
                    {"file": relative},
                ) from exc
            if not isinstance(self._cache[relative], dict):
                raise BundleError(
                    "SOURCE_YAML_PARSE_FAILED",
                    f"source document root is not an object: {relative}",
                    {"file": relative},
                )
        return self._cache[relative]


def _iter_refs(node: Any, base_pointer: str) -> Iterator[tuple[str, str]]:
    """Yield ``(pointer_of_ref_node, raw_ref)`` for every ``$ref`` under node."""
    if isinstance(node, dict):
        for key in node:
            value = node[key]
            if key == "$ref":
                if not isinstance(value, str):
                    raise BundleError("REF_INVALID", f"$ref is not a string at {base_pointer}")
                yield base_pointer + "/$ref", value
            else:
                yield from _iter_refs(value, join_pointer(base_pointer, key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _iter_refs(value, join_pointer(base_pointer, str(index)))


def compute_closure(store: DocumentStore, root_file: str, root_pointer: str) -> Closure:
    """Compute the selection-scoped reachable ``$ref`` closure, fail-closed.

    Only references reachable from ``(root_file, root_pointer)`` are followed;
    references from unselected operations never trigger resolution.
    """
    closure = Closure()
    visiting: set[tuple[str, str]] = set()

    def extend(file: str, pointer: str) -> None:
        key = (file, pointer)
        if key in closure.components:
            return
        if key in visiting:
            raise BundleError(
                "REF_CYCLE",
                f"reference cycle detected at {file}#{pointer}",
                {"file": file, "pointer": pointer},
            )
        visiting.add(key)
        document = store.document(file)
        target = resolve_pointer(document, pointer, origin=f"{file}#{pointer}")
        edges: list[Edge] = []
        for _ref_pointer, raw in sorted(_iter_refs(target, pointer), key=lambda item: (item[0], item[1])):
            to_file, to_pointer = normalize_reference_target(store.source_root, file, raw)
            if not store.absolute(to_file).is_file():
                raise BundleError(
                    "CLOSURE_FILE_MISSING",
                    f"selected closure reference target is missing: {raw!r} in {file}#{pointer}",
                    {"ref": raw, "originFile": file, "targetFile": to_file},
                )
            edges.append(Edge(file, pointer, raw, to_file, to_pointer))
            extend(to_file, to_pointer)
        closure.components[key] = edges
        visiting.discard(key)

    extend(root_file, root_pointer)
    return closure


# ---------------------------------------------------------------------------
# Selection / OAS identity checks
# ---------------------------------------------------------------------------

def locate_operation(document: dict[str, Any], selection: dict[str, Any]) -> dict[str, Any]:
    matches: list[tuple[str, str, dict[str, Any]]] = []
    for path, item in document.get("paths", {}).items():
        if not isinstance(item, dict):
            continue
        for method, operation in item.items():
            if isinstance(operation, dict) and operation.get("operationId") == selection["operationId"]:
                matches.append((str(method).upper(), path, operation))
    if len(matches) != 1:
        raise BundleError(
            "SELECTION_AMBIGUOUS" if matches else "SELECTION_NOT_FOUND",
            f"expected exactly one operation {selection['operationId']!r}, found {len(matches)}",
            {"operationId": selection["operationId"]},
        )
    method, path, operation = matches[0]
    if method != selection["httpMethod"].upper() or path != selection["path"]:
        raise BundleError(
            "SELECTION_MISMATCH",
            f"operation identity mismatch: {method} {path} != {selection['httpMethod']} {selection['path']}",
            {"actual": {"method": method, "path": path}},
        )
    return operation


def derive_surface(operation: dict[str, Any], selection: dict[str, Any]) -> dict[str, Any]:
    try:
        request_body = operation["requestBody"]
        content = request_body["content"]
        media = content[selection["mediaType"]]
        parts = media["schema"]["properties"]
        part_schema = parts[selection["part"]]
        raw_ref = part_schema["$ref"]
    except (KeyError, TypeError) as exc:
        raise BundleError(
            "SURFACE_MISMATCH",
            f"selected surface {selection['surface']} / {selection['mediaType']} / {selection['part']} "
            "is absent from the pinned operation",
            {"selection": selection},
        ) from exc
    expected_root_ref = "#" + selection["jsonPointer"]
    if raw_ref != expected_root_ref:
        raise BundleError(
            "SURFACE_MISMATCH",
            f"selected part {selection['part']!r} points to {raw_ref!r}, expected {expected_root_ref!r}",
            {"ref": raw_ref, "expected": expected_root_ref},
        )
    encoding = media.get("encoding") or {}
    binary_parts: list[dict[str, Any]] = []
    for name, part in parts.items():
        if name == selection["part"] or not isinstance(part, dict):
            continue
        part_encoding = encoding.get(name) or {}
        headers = part_encoding.get("headers") or {}
        content_id_header = headers.get("Content-Id")
        binary_parts.append(
            {
                "part": name,
                "format": part.get("format"),
                "mediaType": part_encoding.get("contentType"),
                "declaresContentIdHeader": bool(content_id_header),
            }
        )
    return {
        "requestBodyRequired": bool(request_body.get("required")),
        "partCount": len(parts),
        "binaryParts": sorted(binary_parts, key=lambda row: row["part"]),
    }


def derive_content_id_slots(store: DocumentStore, selection: dict[str, Any]) -> list[dict[str, Any]]:
    """Derive the three RefToBinaryData -> multipart slot mappings from originals."""
    root_document = store.document(selection["rootDocument"])
    root_schema = resolve_pointer(
        root_document, selection["jsonPointer"], origin=f"{selection['rootDocument']}#{selection['jsonPointer']}"
    )
    if not isinstance(root_schema, dict) or not isinstance(root_schema.get("properties"), dict):
        raise BundleError("SURFACE_MISMATCH", "selected Schema Component root has no object properties")
    properties = root_schema["properties"]
    required = set(root_schema.get("required") or [])
    operation = locate_operation(root_document, selection)
    surface = derive_surface(operation, selection)
    declared_binary = {row["part"]: row for row in surface["binaryParts"]}
    slots: list[dict[str, Any]] = []
    for json_property, part, media_type in CONTENT_ID_SLOT_RULES:
        part_schema = properties.get(json_property)
        if not isinstance(part_schema, dict) or "$ref" not in part_schema:
            raise BundleError(
                "CONTENT_ID_SLOT_MISMATCH",
                f"{selection['jsonPointer']} has no $ref property {json_property!r}",
                {"property": json_property},
            )
        to_file, to_pointer = normalize_reference_target(store.source_root, selection["rootDocument"], part_schema["$ref"])
        if f"{posixpath.basename(to_file)}#{to_pointer}" != REF_TO_BINARY_DATA:
            raise BundleError(
                "CONTENT_ID_SLOT_MISMATCH",
                f"{json_property!r} does not reference TS 29.571 RefToBinaryData",
                {"property": json_property, "ref": part_schema["$ref"]},
            )
        ref_document = store.document(to_file)
        ref_binary = resolve_pointer(ref_document, to_pointer)
        content_id = (ref_binary.get("properties") or {}).get("contentId")
        if not isinstance(content_id, dict) or content_id.get("type") != "string":
            raise BundleError("CONTENT_ID_SLOT_MISMATCH", "RefToBinaryData.contentId must be a string property")
        if "contentId" not in (ref_binary.get("required") or []):
            raise BundleError("CONTENT_ID_SLOT_MISMATCH", "RefToBinaryData.contentId must be required")
        declared = declared_binary.get(part)
        if declared is None:
            raise BundleError(
                "CONTENT_ID_SLOT_MISMATCH",
                f"multipart part {part!r} is not declared by the selected operation",
                {"property": json_property, "part": part},
            )
        if declared["mediaType"] != media_type:
            raise BundleError(
                "CONTENT_ID_SLOT_MISMATCH",
                f"multipart part {part!r} media type {declared['mediaType']!r} != {media_type!r}",
                {"property": json_property, "part": part},
            )
        if not declared["declaresContentIdHeader"]:
            raise BundleError(
                "CONTENT_ID_SLOT_MISMATCH",
                f"multipart part {part!r} does not declare a Content-Id header",
                {"property": json_property, "part": part},
            )
        slots.append(
            {
                "jsonProperty": json_property,
                "jsonPointer": join_pointer(selection["jsonPointer"] + "/properties", json_property) + "/contentId",
                "ref": part_schema["$ref"],
                "contentIdRequired": True,
                "requiredInRootSchema": json_property in required,
                "part": part,
                "mediaType": media_type,
            }
        )
    return slots


# ---------------------------------------------------------------------------
# Source Lock generation
# ---------------------------------------------------------------------------

def _load_audited_file(store: DocumentStore, relative: str, expected: dict[str, Any]) -> tuple[bytes, dict[str, Any]]:
    data = store.bytes_of(relative)
    actual_blob = git_blob_id(data)
    if len(data) != expected["byteLength"]:
        raise BundleError(
            "BYTE_LENGTH_MISMATCH",
            f"{relative}: byte length {len(data)} != audited {expected['byteLength']}",
            {"file": relative, "actual": len(data), "expected": expected["byteLength"]},
        )
    if actual_blob != expected["gitBlob"]:
        raise BundleError(
            "BLOB_MISMATCH",
            f"{relative}: Git blob {actual_blob} != audited {expected['gitBlob']}",
            {"file": relative, "actualBlob": actual_blob, "expectedBlob": expected["gitBlob"]},
        )
    document = store.document(relative)
    identity = {
        "path": relative,
        "gitBlob": actual_blob,
        "byteLength": len(data),
        "standard": expected["standard"],
        "openapi": document.get("openapi"),
        "info": {
            "title": (document.get("info") or {}).get("title"),
            "version": (document.get("info") or {}).get("version"),
        },
        "externalDocsStandard": (document.get("externalDocs") or {}).get("description"),
    }
    if identity["openapi"] != expected["openapi"]:
        raise BundleError("OPENAPI_IDENTITY_MISMATCH", f"{relative}: openapi {identity['openapi']!r} != {expected['openapi']!r}")
    if identity["info"] != expected["info"]:
        raise BundleError("OPENAPI_IDENTITY_MISMATCH", f"{relative}: info {identity['info']!r} != {expected['info']!r}")
    external_docs = identity["externalDocsStandard"] or ""
    if expected["externalDocsStandard"] not in external_docs:
        raise BundleError(
            "STANDARD_VERSION_MISMATCH",
            f"{relative}: externalDocs {external_docs!r} does not declare {expected['externalDocsStandard']!r}",
        )
    return data, identity


SIGN_OFF_FIELDS = ("status", "signOff")


def snapshot_projection(lock: dict[str, Any]) -> dict[str, Any]:
    """Return the snapshot-derived part of a lock.

    ``status`` and ``signOff`` cannot be derived from the source tree, so the audited comparisons
    exclude them and report sign-off separately as an externally asserted claim. Every other field
    must still be reproduced exactly, which is what stops the lock status being a constant that a
    signed lock could never match.
    """
    return {key: value for key, value in lock.items() if key not in SIGN_OFF_FIELDS}

def build_source_lock(source_root: str | Path, seed: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build (or rebuild) the SR-031 Source Lock from an audited snapshot checkout.

    ``source_root`` must be the OpenAMSM directory that corresponds to the
    locked ``source.sourceRoot`` (i.e. it contains ``standard/``). ``seed``
    defaults to the audited SR-031 snapshot; tests may pass a synthetic seed to
    exercise the publisher mechanics without touching 3GPP content.
    """
    store = DocumentStore(Path(source_root))
    seed = seed or SR031_SEED
    selection = dict(seed["selection"])
    selection["standard"] = dict(seed["selection"]["standard"])
    files: list[dict[str, Any]] = []
    for relative, expected in seed["auditedFiles"].items():
        _data, identity = _load_audited_file(store, relative, expected)
        files.append(identity)
    files.sort(key=lambda row: row["path"])

    root_data = store.bytes_of(selection["rootDocument"])
    if git_blob_id(root_data) != seed["auditedFiles"][selection["rootDocument"]]["gitBlob"]:
        raise BundleError("BLOB_MISMATCH", "selection root document is not the audited Git blob")
    root_document = store.document(selection["rootDocument"])
    operation = locate_operation(root_document, selection)
    surface = derive_surface(operation, selection)
    closure = compute_closure(store, selection["rootDocument"], selection["jsonPointer"])
    if closure.files() != [row["path"] for row in files]:
        raise BundleError(
            "CLOSURE_FILE_SET_MISMATCH",
            "reachable closure files differ from the audited four-file selection",
            {"closureFiles": closure.files(), "auditedFiles": [row["path"] for row in files]},
        )
    slots = derive_content_id_slots(store, selection)
    short = seed["source"]["commit"][:12]
    lock: dict[str, Any] = {
        "apiVersion": API_VERSION,
        "kind": KIND,
        "status": "PROPOSED_PENDING_SOURCE_SIGN_OFF",
        "source": dict(seed["source"]),
        "signOff": {
            "status": "PENDING_EXTERNAL",
            "owner": "OpenAMSM repository owner",
            "signedBy": None,
            "signedAt": None,
            "evidenceRef": None,
            "note": "Sign-off of the OpenAMSM build baseline is required before any release; see SR-031 AC-031-01.",
        },
        "selection": selection,
        "files": files,
        "closure": {
            "componentCount": closure.count,
            "components": closure.components_json(),
            "edges": closure.edges_json(),
            "crossFileReferences": [
                edge for edge in closure.edges_json() if edge["external"]
            ],
        },
        "contentIdSlots": slots,
        "bundle": {
            "identity": (
                "urn:connectionagent:openamsm:openapi-3gpp:"
                f"{seed['source']['commit']}:postsmcontexts-requestbody-jsondata"
            ),
            "sourceTree": "openapi-source/",
            "lockPath": "source-bundle.lock.json",
            "handoffPath": "handoff.json",
            "archiveName": f"ca-openapi-3gpp-sr031-{short}.zip",
        },
        "nonGoals": [
            "Not an Interface Package; exports no Capability or Callable and grants no Tool scope.",
            "Does not copy the remaining unselected standard YAML files or eagerly resolve "
            "references from unselected operations.",
            "Does not define NAS or NGAP decoder output Schema (SR-026).",
            "Does not assert consumer-side OAS 3.0 parsing, Compiler Build or Runtime success.",
        ],
    }
    assert_no_forbidden_fields(lock)
    return lock


# ---------------------------------------------------------------------------
# Structural invariants
# ---------------------------------------------------------------------------

_FORBIDDEN_KEYS = (
    "sha1",
    "sha256",
    "sha512",
    "digest",
    "checksum",
    "checksums",
    "signature",
    "packageHash",
    "contentHash",
)


def assert_no_forbidden_fields(node: Any, path: str = "$") -> None:
    """Reject any additional digest/hash/checksum/signature trust mechanism."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key.lower() in {item.lower() for item in _FORBIDDEN_KEYS}:
                raise BundleError(
                    "FORBIDDEN_DIGEST_FIELD",
                    f"forbidden digest/checksum/signature field at {path}.{key}",
                    {"path": f"{path}.{key}"},
                )
            assert_no_forbidden_fields(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            assert_no_forbidden_fields(value, f"{path}[{index}]")


_DYNAMIC_SOURCE_KEYS = ("branch", "ref", "latest", "tag", "channel", "version")


def assert_no_dynamic_source(lock: dict[str, Any]) -> None:
    """Require one exact commit pin; reject dynamic branch/tag/latest locators."""
    source = lock.get("source") or {}
    commit = source.get("commit", "")
    if not isinstance(commit, str) or len(commit) != 40 or any(ch not in "0123456789abcdef" for ch in commit):
        raise BundleError("DYNAMIC_SOURCE_REF", "source.commit must be one full 40-hex OpenAMSM commit")
    forbidden = [key for key in _DYNAMIC_SOURCE_KEYS if key in source]
    if forbidden:
        raise BundleError(
            "DYNAMIC_SOURCE_REF",
            "source must pin exactly one commit; dynamic locators are forbidden: " + ", ".join(forbidden),
        )


def assert_manifest_outside_yaml_tree(lock: dict[str, Any]) -> None:
    source_tree = (lock.get("bundle") or {}).get("sourceTree")
    if not isinstance(source_tree, str) or not source_tree.endswith("/"):
        raise BundleError("MANIFEST_LAYOUT_INVALID", "bundle.sourceTree must be a directory with trailing '/'")
    for key in ("lockPath", "handoffPath"):
        path = (lock.get("bundle") or {}).get(key)
        if not isinstance(path, str) or path.startswith(source_tree) or Path(path).is_absolute():
            raise BundleError(
                "MANIFEST_INSIDE_YAML_TREE",
                f"bundle.{key} must be a non-absolute path outside {source_tree}",
                {"path": path},
            )


def closure_view(lock: dict[str, Any]) -> tuple[list[str], list[tuple[str, str]], list[dict[str, Any]]]:
    """Extract the comparable closure view from a lock document."""
    closure = lock.get("closure") or {}
    files = set()
    components: list[tuple[str, str]] = []
    for row in closure.get("components") or []:
        files.add(row["file"])
        components.append((row["file"], row["pointer"]))
    return sorted(files), sorted(components), closure.get("edges") or []


def handoff_from_lock(lock: dict[str, Any]) -> dict[str, Any]:
    """Build the SR-010 / SR-013 consumer handoff fixture from the Source Lock."""
    closure = lock["closure"]
    return {
        "apiVersion": HANDOFF_API_VERSION,
        "kind": HANDOFF_KIND,
        "status": "PROPOSED_CONSUMER_HANDOFF; CONSUMER_PARSING_NOT_RUN",
        "bundleIdentity": lock["bundle"]["identity"],
        "source": {
            "repository": lock["source"]["repository"],
            "commit": lock["source"]["commit"],
            "sourceRoot": lock["source"]["sourceRoot"],
        },
        "documents": [
            {
                "path": row["path"],
                "gitBlob": row["gitBlob"],
                "byteLength": row["byteLength"],
                "standard": row["standard"],
                "openapi": row["openapi"],
                "info": row["info"],
            }
            for row in lock["files"]
        ],
        "operation": {
            "operationId": lock["selection"]["operationId"],
            "httpMethod": lock["selection"]["httpMethod"],
            "path": lock["selection"]["path"],
            "standard": lock["selection"]["standard"],
        },
        "selectedSurface": {
            "surface": lock["selection"]["surface"],
            "mediaType": lock["selection"]["mediaType"],
            "part": lock["selection"]["part"],
            "rootDocument": lock["selection"]["rootDocument"],
            "rootJsonPointer": lock["selection"]["jsonPointer"],
            "rootRef": "#" + lock["selection"]["jsonPointer"],
        },
        "closure": {
            "componentCount": closure["componentCount"],
            "files": sorted({row["path"] for row in lock["files"]}),
            "components": [
                {"file": row["file"], "pointer": row["pointer"]} for row in closure["components"]
            ],
            "crossFileReferences": closure["crossFileReferences"],
        },
        "contentIdSlots": lock["contentIdSlots"],
        "consumerObligations": [
            "Resolve only the selected surface lazily; do not eagerly resolve references of unselected operations.",
            "Open the original YAML documents from this bundle snapshot; do not rewrite, normalize or project them.",
            "Treat RefToBinaryData.contentId as the Content-ID header value of the mapped binary part; "
            "missing target, duplicate Content-ID, wrong slot or wrong media type fails closed.",
            "Publisher byte-compare PASS is not Compiler / Plugin / Codec product acceptance.",
        ],
    }


# ---------------------------------------------------------------------------
# Bundle build / verify / archive
# ---------------------------------------------------------------------------

def _write_json(path: Path, payload: dict[str, Any]) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=True, sort_keys=False) + "\n"
    path.write_bytes(text.encode("utf-8"))


def build_bundle(source_root: str | Path, lock: dict[str, Any], out_dir: str | Path) -> dict[str, Any]:
    """Copy locked closure files byte-for-byte and write the manifest outside the tree.

    The build re-verifies every selected file's Git blob id and byte length
    against the lock before copying. Copies are raw ``bytes`` only: no YAML
    load/dump, formatting, normalization or newline conversion.
    """
    assert_no_forbidden_fields(lock)
    assert_no_dynamic_source(lock)
    assert_manifest_outside_yaml_tree(lock)
    if lock.get("apiVersion") != API_VERSION or lock.get("kind") != KIND:
        raise BundleError("LOCK_IDENTITY_INVALID", "unexpected Source Lock apiVersion/kind")
    store = DocumentStore(Path(source_root))
    selection = lock["selection"]
    root_document = store.document(selection["rootDocument"])
    operation = locate_operation(root_document, selection)
    derive_surface(operation, selection)
    closure = compute_closure(store, selection["rootDocument"], selection["jsonPointer"])
    lock_files, lock_components, lock_edges = closure_view(lock)
    if closure.files() != lock_files:
        raise BundleError(
            "CLOSURE_DRIFT",
            "reachable closure files differ from the Source Lock",
            {"actual": closure.files(), "locked": lock_files},
        )
    if sorted(closure.components) != lock_components:
        raise BundleError("CLOSURE_DRIFT", "reachable Schema Component closure differs from the Source Lock")
    actual_edges = [
        (edge["from"]["file"], edge["from"]["pointer"], edge["raw"], edge["to"]["file"], edge["to"]["pointer"])
        for edge in closure.edges_json()
    ]
    locked_edges = [
        (edge["from"]["file"], edge["from"]["pointer"], edge["raw"], edge["to"]["file"], edge["to"]["pointer"])
        for edge in lock_edges
    ]
    if actual_edges != locked_edges:
        raise BundleError("CLOSURE_DRIFT", "$ref edge set differs from the Source Lock")
    slots = derive_content_id_slots(store, selection)
    if slots != lock["contentIdSlots"]:
        raise BundleError("CONTENT_ID_DRIFT", "Content-ID slot mapping differs from the Source Lock")

    out = Path(out_dir)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    source_tree = out / lock["bundle"]["sourceTree"].rstrip("/")
    copied = 0
    for relative, locked in ((row["path"], row) for row in lock["files"]):
        source_bytes = store.bytes_of(relative)
        if len(source_bytes) != locked["byteLength"]:
            raise BundleError(
                "BYTE_LENGTH_MISMATCH",
                f"{relative}: byte length {len(source_bytes)} != locked {locked['byteLength']}",
            )
        actual_blob = git_blob_id(source_bytes)
        if actual_blob != locked["gitBlob"]:
            raise BundleError(
                "BLOB_MISMATCH",
                f"{relative}: Git blob {actual_blob} != locked {locked['gitBlob']}",
                {"file": relative, "actualBlob": actual_blob, "expectedBlob": locked["gitBlob"]},
            )
        destination = source_tree / Path(*relative.split("/"))
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(source_bytes)
        # Direct byte-for-byte comparison of the published file against the original.
        if destination.read_bytes() != source_bytes:
            raise BundleError("BYTE_COMPARE_FAILED", f"published file does not byte-match the original: {relative}")
        copied += 1
    _write_json(out / lock["bundle"]["lockPath"], lock)
    _write_json(out / lock["bundle"]["handoffPath"], handoff_from_lock(lock))
    expected_files = {lock["bundle"]["lockPath"], lock["bundle"]["handoffPath"]} | {
        f"{lock['bundle']['sourceTree'].rstrip('/')}/{row['path']}" for row in lock["files"]
    }
    actual_files = {
        str(path.relative_to(out)).replace(os.sep, "/") for path in out.rglob("*") if path.is_file()
    }
    if actual_files != expected_files:
        raise BundleError(
            "BUNDLE_LAYOUT_INVALID",
            "bundle contains unexpected or missing files",
            {"actual": sorted(actual_files), "expected": sorted(expected_files)},
        )
    return {
        "bundleDirectory": str(out),
        "bundleIdentity": lock["bundle"]["identity"],
        "filesCopied": copied,
        "closureComponentCount": closure.count,
        "files": sorted(expected_files),
    }


def verify_bundle(bundle_dir: str | Path, source_root: str | Path | None = None) -> dict[str, Any]:
    """Verify a built bundle: layout, byte identity and manifest placement.

    Without ``source_root`` the Git blob id recorded in the bundle lock is
    recomputed from the published bytes (content-addressed self-consistency).
    With ``source_root`` the published bytes are additionally compared with the
    original checkout bytes.
    """
    bundle = Path(bundle_dir).resolve()
    lock_path = bundle / "source-bundle.lock.json"
    if not lock_path.is_file():
        raise BundleError("BUNDLE_LAYOUT_INVALID", "bundle lock file is missing")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    assert_no_forbidden_fields(lock)
    assert_no_dynamic_source(lock)
    assert_manifest_outside_yaml_tree(lock)
    source_tree_name = lock["bundle"]["sourceTree"].rstrip("/")
    source_tree = bundle / source_tree_name
    if not source_tree.is_dir():
        raise BundleError("BUNDLE_LAYOUT_INVALID", "bundle source tree is missing")
    store = DocumentStore(Path(source_root)) if source_root is not None else None
    bytes_compared = 0
    for row in lock["files"]:
        path = bundle / source_tree_name / Path(*row["path"].split("/"))
        if not path.is_file():
            raise BundleError("CLOSURE_FILE_MISSING", f"published closure file is missing: {row['path']}")
        data = path.read_bytes()
        if len(data) != row["byteLength"]:
            raise BundleError("BYTE_LENGTH_MISMATCH", f"{row['path']}: published byte length mismatch")
        if git_blob_id(data) != row["gitBlob"]:
            raise BundleError("BLOB_MISMATCH", f"{row['path']}: published Git blob differs from the lock")
        if store is not None:
            if store.bytes_of(row["path"]) != data:
                raise BundleError("BYTE_COMPARE_FAILED", f"{row['path']}: published bytes differ from the original")
            bytes_compared += 1
    forbidden_in_tree = sorted(
        str(path.relative_to(bundle)).replace(os.sep, "/")
        for path in source_tree.rglob("*")
        if path.is_file() and path.suffix in {".json", ".lock"}
    )
    if forbidden_in_tree:
        raise BundleError(
            "MANIFEST_INSIDE_YAML_TREE",
            "manifest/lock files must not be placed inside the YAML source tree",
            {"paths": forbidden_in_tree},
        )
    return {
        "status": "PASS",
        "bundleIdentity": lock["bundle"]["identity"],
        "sourceCommit": lock["source"]["commit"],
        "filesVerified": len(lock["files"]),
        "bytesComparedToSource": bytes_compared,
        "sourceRootProvided": source_root is not None,
        "closureComponentCount": lock["closure"]["componentCount"],
    }


def archive_bundle(bundle_dir: str | Path, archive_path: str | Path) -> Path:
    """Write a deterministic zip archive (fixed metadata, sorted entries)."""
    bundle = Path(bundle_dir).resolve()
    archive = Path(archive_path)
    archive.parent.mkdir(parents=True, exist_ok=True)
    names = sorted(
        str(path.relative_to(bundle)).replace(os.sep, "/")
        for path in bundle.rglob("*")
        if path.is_file()
    )
    with zipfile.ZipFile(archive, "w") as zf:
        for name in names:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, (bundle / name).read_bytes())
    return archive


# ---------------------------------------------------------------------------
# Release gate
# ---------------------------------------------------------------------------

# An SR-031 Source Lock carries no `package` block - it identifies itself by `source.commit` and
# `bundle.identity` - so package identity is only required when the lock actually declares one.
AUTHORIZATION_FIELDS = (
    "sourceCommit",
    "bundleIdentity",
    "archiveSha256",
    "approvedBy",
    "triggeredBy",
    "recordedAt",
    "authorizationRef",
)
AUTHORIZATION_PACKAGE_FIELDS = ("packageId", "version")


def load_release_authorization(path: str | Path) -> dict[str, Any]:
    """Load the approval record produced in the protected release environment.

    It lives outside the lock on purpose. A lock field would be written by whoever writes the
    lock; this record is written after a human approval and the gate checks it against the
    artefacts rather than trusting a flag or an environment variable.
    """
    import yaml as _yaml

    document = _yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(document, dict):
        raise BundleError("AUTHORIZATION_NOT_A_MAPPING", "authorization record must be a mapping")
    required = list(AUTHORIZATION_FIELDS)
    if document.get("packageId") or document.get("version"):
        required.extend(AUTHORIZATION_PACKAGE_FIELDS)
    missing = [field for field in required if not document.get(field)]
    if missing:
        raise BundleError(
            "AUTHORIZATION_INCOMPLETE",
            "authorization record is missing required fields",
            {"missing": missing},
        )
    return document


def archive_digest(archive: str | Path) -> str:
    """SHA-256 of the archive that would be published."""
    import hashlib

    return hashlib.sha256(Path(archive).read_bytes()).hexdigest()


def archive_lock_identity(archive: str | Path) -> str:
    """Bundle identity of the Source Lock carried inside the archive."""
    import zipfile

    import yaml as _yaml

    with zipfile.ZipFile(archive) as zf:
        names = [n for n in zf.namelist() if n.endswith("source.lock.yaml") or n.endswith(".lock.json")]
        if not names:
            raise BundleError("ARCHIVE_LOCK_MISSING", "the archive does not carry a Source Lock")
        if len(names) != 1:
            # More than one lock means a decoy can shadow the real one, so refuse instead of
            # picking whichever the zip happens to list first.
            raise BundleError(
                "ARCHIVE_LOCK_AMBIGUOUS",
                "the archive carries more than one lock, so the approved inputs cannot be identified",
                {"locks": sorted(names)},
            )
        carried = _yaml.safe_load(zf.read(names[0]).decode("utf-8")) or {}
    identity = (carried.get("bundle") or {}).get("identity")
    if not identity:
        raise BundleError("ARCHIVE_LOCK_NO_IDENTITY", "the archived lock carries no bundle identity")
    return identity


def authorization_blockers(
    lock: dict[str, Any],
    authorization: dict[str, Any] | None,
    archive: str | Path | None,
) -> list[str]:
    """Every reason the approval record does not cover this lock and this archive.

    Extracted from :func:`release_gate` so the three paths that matter - an approval that
    matches, no approval at all, and an approval for a different archive - are testable in
    isolation rather than through a full bundle build.
    """
    blockers: list[str] = []
    package = lock.get("package") or {}
    source_commit = (lock.get("source") or {}).get("commit")
    bundle_identity = (lock.get("bundle") or {}).get("identity")

    if authorization is None:
        blockers.append(
            "RELEASE_AUTHORIZATION_MISSING: no approval record was supplied; a release needs one "
            "written after approval in the protected environment"
        )
    else:
        # A present-but-empty or partial `package` block is treated as absent rather than
        # silently disabling its two checks.
        package_declared = bool(package.get("id") and package.get("version"))
        if package_declared and authorization.get("packageId") != package.get("id"):
            blockers.append(
                "RELEASE_AUTHORIZATION_PACKAGE_MISMATCH: record approves "
                + repr(authorization.get("packageId"))
                + " but the lock is "
                + repr(package.get("id"))
            )
        if package_declared and authorization.get("version") != package.get("version"):
            blockers.append(
                "RELEASE_AUTHORIZATION_VERSION_MISMATCH: record approves "
                + repr(authorization.get("version"))
                + " but the lock is "
                + repr(package.get("version"))
            )
        if authorization.get("sourceCommit") != source_commit:
            blockers.append(
                "RELEASE_AUTHORIZATION_SOURCE_MISMATCH: record approves snapshot "
                + repr(authorization.get("sourceCommit"))
                + " but the lock pins "
                + repr(source_commit)
            )
        if authorization.get("bundleIdentity") != bundle_identity:
            blockers.append("RELEASE_AUTHORIZATION_BUNDLE_MISMATCH: record approves a different bundle identity")
        if archive is None:
            blockers.append(
                "RELEASE_AUTHORIZATION_ARCHIVE_UNVERIFIED: the approved digest cannot be checked "
                "without the archive that would be published"
            )
        else:
            try:
                actual = archive_digest(archive)
                carried = archive_lock_identity(archive)
            except BundleError as exc:
                blockers.append(f"RELEASE_ARCHIVE_UNREADABLE: {exc.code}")
            except Exception as exc:  # noqa: BLE001 - a broken archive must block, not crash
                blockers.append(f"RELEASE_ARCHIVE_UNREADABLE: {type(exc).__name__}: {exc}")
            else:
                if actual.lower() != str(authorization.get("archiveSha256") or "").lower():
                    blockers.append(
                        "RELEASE_AUTHORIZATION_ARCHIVE_MISMATCH: record approves "
                        + repr(authorization.get("archiveSha256"))
                        + " but the archive is "
                        + repr(actual)
                    )
                if carried != bundle_identity:
                    blockers.append(
                        "RELEASE_ARCHIVE_LOCK_MISMATCH: the lock inside the archive names "
                        + repr(carried)
                        + ", not the approved inputs"
                    )
    return blockers


def release_gate(
    lock: dict[str, Any],
    bundle_dir: str | Path | None = None,
    authorization: dict[str, Any] | None = None,
    archive: str | Path | None = None,
    audited: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Fail-closed release authorisation gate.

    Release requires all of: a signed, release-ready baseline in the lock; a bundle that verifies;
    and an approval record matching *this* lock and *this* archive on package, version, source
    commit, bundle identity and archive digest. No environment variable substitutes for the
    record, and the record cannot authorise a different archive than the one being published.
    """
    blockers: list[str] = []
    sign_off = lock.get("signOff") or {}
    if sign_off.get("status") != "SIGNED_OFF":
        blockers.append("SOURCE_SNAPSHOT_SIGN_OFF_PENDING: OpenAMSM owner has not signed the source baseline")
    if not sign_off.get("signedBy") or not sign_off.get("evidenceRef"):
        blockers.append("SOURCE_SNAPSHOT_SIGN_OFF_EVIDENCE_MISSING")
    if lock.get("status") != "RELEASE_READY":
        blockers.append("LOCK_STATUS_NOT_RELEASE_READY: " + str(lock.get("status")))

    # Require that an audited rebuild ran and passed. Note precisely what this does NOT do:
    # the projection comparison exempts status and signOff on both sides, so a hand-promoted
    # RELEASE_READY with a fabricated signOff still yields an audited PASS and is not caught
    # here. This proves the snapshot-derived fields were rebuilt, nothing more. The sign-off
    # is unverified in code and rests on the protected environment plus the owner actually
    # signing. Do not read this as a brake on status or signOff.
    if not audited or audited.get("status") != "PASS":
        blockers.append(
            "RELEASE_AUDITED_REBUILD_NOT_PASS: the release needs an audited rebuild against the "
            "pinned snapshot; a lock that merely declares RELEASE_READY is not enough"
        )

    blockers.extend(authorization_blockers(lock, authorization, archive))

    if bundle_dir is None:
        blockers.append("BUNDLE_ARTIFACT_NOT_PROVIDED: run build from the signed OpenAMSM snapshot first")
    else:
        try:
            verified = verify_bundle(bundle_dir)
        except BundleError as exc:
            blockers.append(f"BUNDLE_VERIFICATION_FAILED: {exc.code}")
        else:
            if verified["status"] != "PASS":
                blockers.append("BUNDLE_VERIFICATION_NOT_PASS")
    if blockers:
        raise BundleError(
            "RELEASE_GATE_BLOCKED",
            "SR-031 release is blocked",
            {"blockers": blockers},
        )
    return {
        "status": "RELEASE_GATE_PASS",
        "bundleIdentity": (lock.get("bundle") or {}).get("identity"),
        "authorizationRef": authorization.get("authorizationRef"),
        "archiveSha256": authorization.get("archiveSha256"),
    }

def verify_source_lock(source_root: str | Path, lock: dict[str, Any]) -> dict[str, Any]:
    """Rebuild the lock from an audited checkout and require equality."""
    rebuilt = build_source_lock(source_root)
    if snapshot_projection(rebuilt) != snapshot_projection(lock):
        raise BundleError(
            "LOCK_DRIFT",
            "committed Source Lock differs from the lock rebuilt from the audited OpenAMSM snapshot",
        )
    return {
        "status": "PASS",
        "sourceCommit": rebuilt["source"]["commit"],
        "files": len(rebuilt["files"]),
        "closureComponentCount": rebuilt["closure"]["componentCount"],
        "contentIdSlots": len(rebuilt["contentIdSlots"]),
        "signOff": "EXTERNALLY_ASSERTED_UNVERIFIED",
        "declaredSignOffStatus": (lock.get("signOff") or {}).get("status"),
    }
