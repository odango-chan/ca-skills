# SR-031 OpenAPI Source Bundle — Publisher proposal (not released)

> Status: **PROPOSED / NOT_RELEASED / SOURCE_SNAPSHOT_SIGN_OFF_PENDING**.
> This page records the ca-skills Publisher implementation candidate for
> [SR-031](../SR/SR-031-3GPP公共Schema-only-Publisher.md) and the authority
> design [EC01.3GPP](https://github.com/odango-chan/ca-agent-next/blob/main/docs/设计说明书/EC01-3GPP公共Schema/3GPP公共Schema发布与Skill分阶段消费设计说明书.md).
> No tag, GitHub Release or redistributed upstream YAML is created by this PR.

## 1. What this Publisher does

It publishes the **original** OpenAMSM 3GPP OpenAPI 3.0 YAML of one selected
consumption surface, byte-for-byte, with a Source Lock outside the YAML tree:

| Item | Value |
|---|---|
| OpenAMSM repository | `https://github.com/odango-chan/env-openamsm` |
| Pinned commit | `dc83ccbf5be54dcc7112dd43ba95ea6fa5975550` |
| Locked Source Root | `upstream/openamsm/lib/sbi/support/r19-20260402-openapitools-7.20.0/` |
| Selected surface | TS 29.502 `POST /sm-contexts` → `PostSmContexts.requestBody` → `multipart/related` → `jsonData` → `#/components/schemas/SmContextCreateData` |
| Reachable closure | 4 original YAML files, 102 Schema Components, 154 `$ref` edges (49 cross-file) |
| Content-ID slots | `n1SmMsg`→`binaryDataN1SmMessage`, `n2SmInfo`→`binaryDataN2SmInformation`, `n2SmInfoExt1`→`binaryDataN2SmInformationExt1` |

It is **not** an Interface Package: it exports no Capability / Callable, grants
no Tool scope, and does not define NAS/NGAP decoder output Schema (SR-026).

## 1.1 Interim Compiler `/2` bridge (Schema-only Interface Package)

Until SR-031 freezes an external Source Bundle dependency *kind*, the frozen
Compiler `/2` contract offers one interim consumption path: a **Schema-only
Interface Package** derived from the built bundle.

- `python -B scripts/sr031_schema_only_package.py --bundle <built bundle> --out <dir>`
  emits `connectionagent.io/interface-package/2` with
  `publisher.kind = 3gpp-common` and exactly one `schema` export:
  `dialect: openapi-3.0`, `path: openapi-source/standard/TS29502_Nsmf_PDUSession.yaml`,
  `pointer: #/components/schemas/SmContextCreateData`.
- Every audited YAML document is declared in `files[]` and copied byte-for-byte;
  no digest/checksum/signature/trust field exists anywhere; the YAML is never
  loaded/dumped/normalized.
- The bridge validates against a byte-identical pinned copy of the Compiler `/2`
  schema (`contracts/sr-031/interface-package-2.schema.json`, blob `f3ae1fd…`)
  and is exercised by `tests/test_sr031_schema_only_package.py` plus the
  Compiler-side `TestRealSR031SchemaOnlyPackage` gate (real 3GPP bytes stay
  local; synthetic fixtures in CI).
- `--require-release-ready` stays blocked while the Source Lock status is
  `PROPOSED_PENDING_SOURCE_SIGN_OFF`.

**Boundary:** the bridge is an interim consumer shape, not a frozen SR-031 wire
format and not product acceptance. A package produced by it is consumable, not
qualified; it does not change AC-031 or any Compiler AC.

## 2. Machine artifacts in this repository

| Path | Purpose |
|---|---|
| [`contracts/sr-031/openapi-source-bundle-lock.json`](../../contracts/sr-031/openapi-source-bundle-lock.json) | Proposed Source Lock (`connectionagent.io/openapi-source-bundle-lock/0alpha1`): commit, Source Root, four audited files with Git blob id + byte length + standard version, selected operation/surface, 102-component closure and edges, Content-ID slots, bundle layout, sign-off state |
| [`contracts/sr-031/openapi-source-bundle-lock.schema.json`](../../contracts/sr-031/openapi-source-bundle-lock.schema.json) | Closed Draft 2020-12 structural schema for the Source Lock |
| [`contracts/sr-031/openapi-source-bundle-handoff.json`](../../contracts/sr-031/openapi-source-bundle-handoff.json) | Consumer handoff fixture for SR-010 / SR-013 (AC-031-05): original documents, operation + surface identity, closure, Content-ID slot mapping; status records `CONSUMER_PARSING_NOT_RUN` |
| [`scripts/sr031_bundle.py`](../../scripts/sr031_bundle.py) | Publisher/verifier library: lock rebuild, selection-scoped lazy `$ref` closure, byte-preserving copy, deterministic archive, release gate |
| [`scripts/verify_sr031_source_bundle.py`](../../scripts/verify_sr031_source_bundle.py) | Structural gate + audited byte-compare gate + bundle build + fail-closed release gate |
| [`tests/test_sr031_source_bundle.py`](../../tests/test_sr031_source_bundle.py) | Positive/negative publisher tests on a synthetic fixture |
| [`tests/test_sr031_committed_lock.py`](../../tests/test_sr031_committed_lock.py) | Committed Source Lock / handoff audit; audited byte-compare runs only with a pinned checkout |
| [`.github/workflows/sr-031-source-bundle.yml`](../../.github/workflows/sr-031-source-bundle.yml) | Linux CI for the structural gates and the synthetic publisher tests |

No `sha256` / `digest` / `checksum` / `signature` / package hash is introduced.
The only source locator is the Git commit + Git blob id, plus direct
byte-for-byte comparison of published files against the original checkout.

## 3. Bundle layout (release candidate)

```text
ca-openapi-3gpp-sr031-dc83ccbf5be5.zip
├── source-bundle.lock.json         # Source Lock / manifest, outside the YAML tree
├── handoff.json                    # SR-010 / SR-013 consumer handoff fixture
└── openapi-source/                 # mirrored locked Source Root
    └── standard/
        ├── TS29502_Nsmf_PDUSession.yaml
        ├── TS29571_CommonData.yaml
        ├── TS29510_Nnrf_NFManagement.yaml
        └── TS29518_Namf_Communication.yaml
```

Original relative paths and relative `$ref` values are preserved; the four YAML
files are raw byte copies. The lock and handoff are not inside
`openapi-source/`, so the YAML tree stays byte-identical to the upstream
snapshot.

## 4. Publisher commands

```bash
# Structural gate (runs in hosted CI; the AC-031-02 byte-compare is NOT_RUN there)
python -B scripts/verify_sr031_source_bundle.py

# Audited gate: rebuild the lock from the pinned checkout, byte-compare all
# four published files and prove deterministic rebuild
python -B scripts/verify_sr031_source_bundle.py \
  --source-root /path/to/env-openamsm/upstream/openamsm/lib/sbi/support/r19-20260402-openapitools-7.20.0

# Build the release-candidate directory and deterministic zip
python -B scripts/verify_sr031_source_bundle.py \
  --source-root /path/to/.../r19-20260402-openapitools-7.20.0 \
  --build --out dist/ca-openapi-3gpp-sr031 --archive

# Verify an already built bundle, optionally against the original checkout
python -B scripts/verify_sr031_source_bundle.py --verify-bundle dist/ca-openapi-3gpp-sr031
```

The audited gate is only meaningful with the pinned OpenAMSM checkout. Hosted
CI does not have that (private) repository, so the byte-compare is reported as
`NOT_RUN` there and must not be read as PASS.

## 5. Release authorization (separate decision)

`python -B scripts/verify_sr031_source_bundle.py --release` is a **fail-closed**
gate. It currently returns `RELEASE_GATE_BLOCKED` with at least:

- `SOURCE_SNAPSHOT_SIGN_OFF_PENDING`: the OpenAMSM owner has not signed the
  source build baseline (SR-031 AC-031-01 requires owner sign-off);
- `LOCK_STATUS_NOT_RELEASE_READY`: this lock is
  `PROPOSED_PENDING_SOURCE_SIGN_OFF`;
- `BUNDLE_ARTIFACT_NOT_PROVIDED` when no built bundle is supplied.

A release (new tag + GitHub Release asset + immutable bundle identity) requires
a separate explicit authorization after:

1. OpenAMSM owner sign-off of commit `dc83ccbf…` as the build baseline;
2. independent review of the proposed lock / handoff wire format (they are
   `0alpha1` proposals, not frozen CA-SL 1.6.0 machine contract);
3. an authorized publisher building the archive from the pinned checkout and
   recording the audited byte-compare evidence;
4. a decision on redistribution: the four original 3GPP YAML files are **not**
   committed to this public repository; they would only appear in the release
   asset once that step is authorized.

Until then this Publisher PR changes no tag, no GitHub Release and no published
contract.

## 6. Resolved ambiguities

- **YAML redistribution vs public repository.** The repository keeps publishing
  the *lock and evidence* while the original 3GPP YAML is copied only into a
  locally/authorized-built bundle artifact, not into git. This keeps the public
  repo free of redistributed 3GPP documents and still produces a byte-identical
  release candidate; CI proves structure and failure semantics, while the
  audited byte-compare requires the pinned checkout.
- **"manifest outside the YAML tree"** is implemented as bundle-root
  `source-bundle.lock.json` + `handoff.json` and the YAML tree under
  `openapi-source/`. A lock or handoff placed inside `openapi-source/` fails
  verification with `MANIFEST_INSIDE_YAML_TREE`.
- **YAML parsing for closure discovery** is read-only and only used to walk
  `$ref` edges. Producing published bytes never calls YAML load/dump/format;
  a test monkeypatches `yaml.dump*` to fail if the publisher ever tries to
  re-serialize.
- **`../` inside the Source Root** is allowed after `posixpath.normpath`;
  targets that normalize outside the locked Source Root (or are absolute /
  remote) fail closed.
- **Git blob id** is used only as the SR-031-approved source locator
  (`sha1("blob <len>\0" + bytes)`); it is not a new digest/trust mechanism and
  is never embedded as a `digest`-style field name.

## 7. Executed evidence (2026-12-01, local Windows host with the pinned checkout)

| Command | Result |
|---|---|
| `python -B scripts/verify_sr031_source_bundle.py` | `SR-031_SOURCE_BUNDLE_STRUCTURE_PASS`; audited byte-compare `NOT_RUN` (no checkout supplied) |
| `python -B ... --source-root <pinned r19-20260402-openapitools-7.20.0>` | lock rebuild PASS; 4/4 published files byte-compare PASS; deterministic rebuild PASS; 102 Components / 154 edges / 49 cross-file refs / 3 Content-ID slots |
| `python -B ... --build --out dist/ca-openapi-3gpp-sr031 --archive` | bundle directory + `ca-openapi-3gpp-sr031-dc83ccbf5be5.zip` produced; `verify_bundle(..., source_root)` PASS |
| `python -B ... --release` | exit 1 `RELEASE_GATE_BLOCKED` (owner sign-off pending; no release artifact) |
| `python -B -m unittest discover -s tests -p 'test_sr031_source_bundle.py'` | 22/22 PASS |
| `python -B -m unittest discover -s tests -p 'test_sr031_committed_lock.py'` (with `CA_OPENAMSM_SOURCE_ROOT`) | 15/15 PASS |
| same committed-lock suite without the checkout (hosted-CI behaviour) | PASS with 1 skip: `NOT_RUN` for audited byte-compare |
| `python -B scripts/verify.py`, `python -B scripts/verify_docs.py`, existing unittest patterns | PASS (no regressions) |

Not executed / not claimed: hosted-CI audited byte-compare (no private
OpenAMSM checkout), Compiler `/2` consumption of this bundle, Plugin ingress
multipart / Content-ID validation, Codec decoding, release/tag publication,
and the AC-031-01 owner source sign-off.

