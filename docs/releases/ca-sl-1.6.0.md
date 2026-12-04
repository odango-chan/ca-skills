# CA-SL 1.6.0 — Language Publisher Release Record

**Status at source freeze: READY_FOR_RELEASE.** GitHub CI is the only publisher of the final immutable tag and actual Release. This source record does not claim a Release before the CI job succeeds.

## Frozen author language identity

- Language version: **1.6.0**
- Unique language target: `connectionagent.io/v1.6.0`
- Central normative design: [ca-agent-next, frozen main commit 9061fe45a5f36d529dc3060348355c6909ad98a7](https://github.com/odango-chan/ca-agent-next/blob/9061fe45a5f36d529dc3060348355c6909ad98a7/docs/规范/CA-SL%201.6.0完整语言规范.md).
- Central design change: [Next PR #158](https://github.com/odango-chan/ca-agent-next/pull/158), merged commit `9061fe45a5f36d529dc3060348355c6909ad98a7`.
- Publisher source PR: [ca-skills #91](https://github.com/odango-chan/ca-skills/pull/91).
- Target immutable tag: `ca-sl-1.6.0`; created **only** by CI from the verified `main` SHA.
- Target GitHub Release: [CA-SL 1.6.0](https://github.com/odango-chan/ca-skills/releases/tag/ca-sl-1.6.0) (valid only after actual publication).
- Package asset: `ca-sl-1.6.0-language.zip`.

## Normative and machine deliverables

- `docs/skill-language-spec.v1.6.0.zh-CN.md` — verbatim central 1.6.0 author-language source from frozen Next design commit.
- `contracts/ca-sl-1.6.0/author-profile.json` — language target, author boundaries, CEL/G.4/OAS3 typed selection profile, Event metadata (`event.type` only).
- `contracts/ca-sl-1.6.0/schemas/contract.schema.json` — Contract author YAML structural schema.
- `contracts/ca-sl-1.6.0/schemas/procedure.schema.json` — Procedure four-stage structural schema.
- `contracts/ca-sl-1.6.0/schemas/predicates.schema.json` — PredicateSet structural schema.
- `contracts/ca-sl-1.6.0/schemas/scripts-manifest.schema.json` — Script Registry structural schema.
- `tests/golden/ca-sl-1.6.0/author-schema-fixtures.json` — executable author schema positive and negative objects.
- `tests/golden/ca-sl-1.6.0/golden-cases.json` — declarative CEL/G.4/OAS3/Event expectation inventory consumed by future Compiler conformance.

The four author schemas validate source structure, not all cross-file linking, CEL expression typing, imported Schema resolution or Runtime Evidence. No unpublished Owner/Provider/Compiler identity is invented.

## CI qualification and publication

- PR CI: `CA-SL 1.6.0 Publisher Qualification` verifies real positive and negative structural fixtures against the four published author schemas, machine identity, G.4/OAS3 boundary and Golden inventory.
- Repository CI: `Source Hygiene` continues validating historical sources and new Publisher static integrity.
- Release CI: `.github/workflows/ca-sl-1.6.0-release.yml` runs `scripts/verify_ca_sl160_publisher.py --release`, corresponding unit tests, and `make verify`, then bundles the pinned source and publishes the tag/asset from the exact `main` SHA.
- Release CI fails closed if source status, profile, Golden or record are not ready; it never moves an existing release tag to another SHA or changes an existing GitHub Release.
- PR Review/CI result is not the same as platform APPROVED. Every available required repository protection/check gate must pass before merge.

## Historical and product qualification boundaries

CA-SL v1alpha5 and earlier normative text, tag, fixtures and release record remain immutable historical artifacts. **No** v1alpha5 compatibility parser, alias, fallback, automatic migration or dual-acceptance path is introduced.

**Not qualified by this release:** Compiler v3.0.0 parser/Check/Build/Verify, CEL execution against all semantic Golden, original OAS3 full-dialect resolver, Owner/Provider packages, Runtime/Agent, Bundle publisher, Studio and real 5GC E2E. These retain separate implementation/qualification gates, especially Next G0-05～08 and Compiler #62.

## Immutable publication evidence

The authoritative source commit/tag/release identity is reported by GitHub Release CI and must be read back from GitHub when updating [Next G0 #153](https://github.com/odango-chan/ca-agent-next/issues/153). This file deliberately does not preclaim the CI's future published SHA.

## PDU Session lifecycle Skills (issue #104)

**Status: re-authored in CA-SL 1.6.0 and locally Check/Build/Verify PASS against the fixed
Compiler `/2` release; NOT a Bundle publication and NOT product qualification.** Details:
[docs/skills/mas-lifecycle-1.6.0.md](../skills/mas-lifecycle-1.6.0.md).

| Skill | Author source | Check | Build | Verify |
| --- | --- | --- | --- | --- |
| `establish-pdu-session-mas` | `skills/establish-pdu-session-mas` | PASS (exit 0) | PASS (exit 0, 6 output files) | PASS (exit 0) |
| `modify-pdu-session-mas` | `skills/modify-pdu-session-mas` | PASS (exit 0) | PASS (exit 0, 7 output files) | PASS (exit 0) |
| `release-pdu-session-mas` | `skills/release-pdu-session-mas` | PASS (exit 0) | PASS (exit 0, 6 output files) | PASS (exit 0) |

All three Skills produced **zero** Compiler diagnostics. The v1alpha5 sources and
language-specific docs are moved read-only to
[`archive/v1alpha5/`](../../archive/v1alpha5/README.md); only CA-SL 1.6.0 remains an
authoring path.

### Recorded local evidence (not CI, not published)

- Author commit (clean working tree at run time): `7360c70659768f46b35cf9bfa4ac78bdf9b13473`.
- Compiler: `skillc2_v3.0.0_windows_amd64.exe`,
  sha256 `65e9ffd8432339598af09ed31cf442b32bdfb07e44f930c7f1340ff034ca1342`.
- Reproducible builder: `python -B scripts/build_ca_sl_160_bundles.py`; outputs (git-ignored,
  not published) under `artifacts/ca-sl-160/`.
- BuildRequest `/2` sha256 per Skill: `establish-pdu-session-mas`
  `sha256:01eed182ccfad28215b1d239d676245cb22a78059c79182aea9e6c90e7661ebb`;
  `modify-pdu-session-mas`
  `sha256:641a5092b8f2948dab614cf4b2ac994ba845e65ce85bb1fbe82bd96f71184c5e`;
  `release-pdu-session-mas`
  `sha256:c97f3b1ed906a6cbd43c850d60b543e8cf9eb8084c24d94afcbe7323326b685c`.
- Commands per Skill: `skillc2 check --request build-request.json`,
  `skillc2 build --request build-request.json --out artifact`,
  `skillc2 verify --request build-request.json --artifact artifact`; all exit `0` with
  `success: true`, `diagnostics: []`.

### Dependency identity (PARTIAL — candidate dependencies)

- **OFFICIAL:** Provider v3.0.0 Interface Package
  `urn:wtlab:ca-client-tools:openamsm-sbi-interface` (publisher
  `urn:wtlab:ca-client-tools`, kind `provider`), used directly as a resolved snapshot.
- **CANDIDATE (not official):** Owner MAS 1.6.0 `/2` Interface Package
  `urn:openamsm:mas:tool-contracts` 1.6.0, generated locally from the fixed Owner
  `openamsm.mas-publication/v2` release (the Owner publication is not itself a Compiler
  `/2` Interface Package). The generated package is not committed, published or
  redistributable.
- **CANDIDATE (not official):** Host Context Schema-only `/2` package
  `urn:connectionagent:ca:host-context` `1.6.0-CANDIDATE` committed only as a clearly
  labelled fixture at
  `contracts/ca-sl-1.6.0/fixtures/host-context-1.6.0-CANDIDATE/`.

Missing official release batches: a Publisher-produced Owner 1.6.0 `/2` Interface
Package, an official Host Context Schema-only `/2` package, and the OAS3 Source Bundle
dependency kind (still BLOCKED on SR-031). Therefore Build/Verify PASS here is **static
Compiler evidence against candidate dependency snapshots**, not Owner acceptance,
Runtime, Bundle publication or 5GC E2E.

### Observed Compiler `/2` limits (reported, not hidden)

- The frozen `/2` Check surface accepts only `SUCCEEDED` / `FAILED` route terminal tokens;
  `UNRESOLVED` / `SAFE_STOPPED` are rejected. The Skills keep the exact
  `UNKNOWN` / `OUTCOME_UNKNOWN` / `NOT_COMMITTED` / `DENIED` author route keys and fail
  closed to `FAILED`.
- The `/2` argument resolver does not treat `operation.script` outputs as linkable
  Producers. The ideal Modify decode → local transform → Owner QoS-delta path is blocked;
  the Skill takes the admitted normalized QoS target as a closed request field and uses
  the Provider NAS 5GSM Codec READ as independent admission evidence. No value is
  fabricated or converted by the Skill.

**Not claimed:** Bundle publication, release tag/asset, Owner/Provider acceptance,
Runtime/Agent import, Studio, or live 5GC E2E. Next action is to obtain the official
Publisher `/2` packages and re-run the unchanged builder.
