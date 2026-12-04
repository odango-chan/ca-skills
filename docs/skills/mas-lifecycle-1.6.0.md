# PDU Session Lifecycle Skills — CA-SL 1.6.0 (issue #104)

**Status: CA-SL 1.6.0 author source + local Compiler `/2` static evidence. NOT a Bundle
publication, NOT Runtime/Owner/Provider/5GC E2E or product qualification.**

This record covers the CA-SL 1.6.0 re-authoring of the three PDU Session lifecycle Skills
and the historical archiving of their v1alpha5 sources. Only CA-SL 1.6.0
(`connectionagent.io/v1.6.0`) is an authoring path; there is no v1alpha5 compatibility,
alias, converter, fallback or dual-acceptance path.

## Active Skills

| Skill | Lifecycle | Deterministic source |
| --- | --- | --- |
| [`skills/establish-pdu-session-mas`](../../skills/establish-pdu-session-mas/SKILL.md) | Create | `assurance/{contract,procedure,predicates}.yaml` + `schemas/*.schema.yaml` |
| [`skills/modify-pdu-session-mas`](../../skills/modify-pdu-session-mas/SKILL.md) | Modify | `assurance/{contract,procedure,predicates}.yaml` + `schemas/*.schema.yaml` |
| [`skills/release-pdu-session-mas`](../../skills/release-pdu-session-mas/SKILL.md) | Release | `assurance/{contract,procedure,predicates}.yaml` + `schemas/*.schema.yaml` |

Every package has a 1.6.0 `SKILL.md` Front Matter (`name`, `description` only — no `when`),
a Skill-owned closed G.4 request Schema, a documentation-only result projection Schema,
the Assurance trio, and no Python procedure / second Runtime. Procedure selection uses
`assurance/contract.yaml` top-level `when` over `event.type` and typed `input`.

## Published identities consumed

- Owner MAS 1.6.0 publication: `urn:openamsm:mas:tool-contracts` version `1.6.0`, owner
  `openamsm.smf.mas` (`openamsm.mas-publication/v2`, release 2026-11-30). Only the 22
  public Capability IDs/callables are referenced. The retired
  `SSM.PARSE_N1_MODIFY` / `SSM.PARSE_N1_RELEASE` are **not** used.
- Provider Interface Package v3.0.0: `urn:wtlab:ca-client-tools:openamsm-sbi-interface`,
  publisher `urn:wtlab:ca-client-tools`, `connectionagent.io/interface-package/2`.
  The NAS/N2 decode READs use the published Capabilities `protocol.nas.5gsm.decode` and
  `protocol.ngap.n2-sm-transfer.decode`; the Create final read-back uses
  `openamsm.smf.mas.context.read`.
- Owner / Provider IO Schemas are referenced by exact published Schema export IDs; no
  Provider/Owner Schema is copied into a Skill-owned Schema.

## Historical archive

The v1alpha5 sources and language-specific docs are moved read-only to
[`archive/v1alpha5/`](../../archive/v1alpha5/README.md): the former
`skills/establish-pdu-session-mas`, the four `examples/skills/*` packages (conventional PDU
Session, MAS PDU Session, MAS Modify, MAS Release) and the former example index. Repository
tests and source-hygiene scripts were re-pointed at the archive so the historical
v1alpha5 regression guards keep running against read-only history. No active import,
compatibility or migration path points at the archive.

## Local Compiler evidence

The reproducible builder is
[`scripts/build_ca_sl_160_bundles.py`](../../scripts/build_ca_sl_160_bundles.py). It
snapshots each active Skill tree and its resolved dependency snapshots into deterministic
Compiler BuildRequest `/2` JSON files (sorted POSIX paths, base64 bytes, no digest fields),
then runs the official `skillc2` v3.0.0 binary for `check`, `build` and `verify` and writes
`artifacts/ca-sl-160/<skill>/{build-request,build-result,check-result,verify-result}.json`
plus `artifacts/ca-sl-160/summary.json`. Generated artifacts and the generated CANDIDATE
Owner package are git-ignored and never vendored.

Run it from the repository root with the fixed release inputs:

```sh
python -B scripts/build_ca_sl_160_bundles.py \
  --compiler <skillc2_v3.0.0_windows_amd64.exe> \
  --owner-release <Owner MAS 1.6.0 expanded publication> \
  --provider-interface <ca-client-tools 3.0.0 interface/>
```

The exact author commit, request hashes, compiler hash, exit codes and diagnostics are
recorded in [the release record](../releases/ca-sl-1.6.0.md#pdu-session-lifecycle-skills-issue-104).

Recorded local result (fixed author commit `7360c70659768f46b35cf9bfa4ac78bdf9b13473`,
clean working tree, Compiler `/2` v3.0.0 sha256
`65e9ffd8432339598af09ed31cf442b32bdfb07e44f930c7f1340ff034ca1342`):

| Skill | Check | Build | Verify | Diagnostics |
| --- | --- | --- | --- | --- |
| `establish-pdu-session-mas` | PASS exit 0 | PASS exit 0 (6 files) | PASS exit 0 | none |
| `modify-pdu-session-mas` | PASS exit 0 | PASS exit 0 (7 files) | PASS exit 0 | none |
| `release-pdu-session-mas` | PASS exit 0 | PASS exit 0 (6 files) | PASS exit 0 | none |

This is static evidence against the CANDIDATE Owner/Host-Context snapshots described
below, not a release or product acceptance.

### Dependency identity status

| Dependency | Identity | Status |
| --- | --- | --- |
| Provider v3.0.0 Interface Package | `urn:wtlab:ca-client-tools:openamsm-sbi-interface` 3.0.0 | **OFFICIAL** release asset, used directly as a resolved snapshot. |
| Owner MAS 1.6.0 | `urn:openamsm:mas:tool-contracts` 1.6.0 | **CANDIDATE** Compiler `/2` projection generated by the build script from the fixed Owner release. The Owner release is a `openamsm.mas-publication/v2` publication, not a `/2` Interface Package. |
| Host Context 1.6.0 | `urn:connectionagent:ca:host-context` `1.6.0-CANDIDATE` | **CANDIDATE** Schema-only fixture at `contracts/ca-sl-1.6.0/fixtures/host-context-1.6.0-CANDIDATE/`. No official Host Context Publisher package is released. |

## Frozen Compiler `/2` boundaries observed

The released `skillc2` v3.0.0 `/2` candidate used for this evidence has two hard limits
that shaped the author source and are reported as gaps, not worked around with fake data:

1. **Invocation terminals.** The Check surface accepts only `SUCCEEDED` / `FAILED` route
   terminal tokens. `UNRESOLVED` / `SAFE_STOPPED` are not accepted. The Skills therefore
   keep the exact `UNKNOWN` / `OUTCOME_UNKNOWN` / `NOT_COMMITTED` / `DENIED` author route
   keys (semantics are preserved in source) but they fail closed to `FAILED` because the
   terminal token cannot be represented.
2. **Script Operation producers.** The argument resolver does not treat a
   `operation.script` output as a linkable Producer. The ideal Modify data path
   (Provider decode → deterministic local transform → Owner QoS delta) therefore cannot be
   expressed on this `/2` surface. The Modify Skill instead takes the admitted normalized
   QoS target as a closed Skill request field, uses the Provider NAS 5GSM Codec READ as
   independent admission evidence, and passes the target to the Owner QoS-delta callable;
   it never fabricates or converts a QoS value. This is a Compiler `/2` limitation to
   record, not a semantic endorsement.

## Not qualified / next actions

- No official Publisher-produced Owner `/2` Interface Package and no official Host
  Context `/2` Package exist yet; both resolved snapshots above are CANDIDATE.
- Build/Verify here are **static** Compiler evidence against CANDIDATE dependency
  snapshots. They are not Owner acceptance, Runtime, Bundle publication or live 5GC.
- The Modify decode→transform→Owner path remains blocked on Compiler `/2` Script-output
  producer support (or an official Publisher capability that exposes the normalized
  target).
- Next action: obtain the official Publisher-produced Owner 1.6.0 `/2` Interface Package
  and Host Context Schema-only `/2` package, then re-run
  `scripts/build_ca_sl_160_bundles.py` unchanged and record the new evidence.
