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
