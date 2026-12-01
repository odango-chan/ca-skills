# ca-skills repository automation rules

## Authority and version

- **Only new authoring language:** CA-SL 1.6.0, `languageTarget=connectionagent.io/v1.6.0`.
- **Central design authority:** [ca-agent-next CA-SL 1.6.0](https://github.com/odango-chan/ca-agent-next/blob/main/docs/规范/CA-SL%201.6.0完整语言规范.md), SR-023/SR-029, and the central SKILL author guide.
- **Publisher release source:** [current language entry](docs/skill-language-spec.md), [machine profile](contracts/ca-sl-1.6.0/author-profile.json), [author schemas](contracts/ca-sl-1.6.0/schemas), [Golden](tests/golden/ca-sl-1.6.0) and [release record](docs/releases/ca-sl-1.6.0.md).
- The v1alpha5 normative text and [historical record](docs/releases/ca-sl-v1alpha5.md), old MAS examples, legacy Wait/Ingress registry and Compiler v2.0.2 tests remain **read-only historical evidence**. They are not accepted as 1.6.0 authoring or product qualification.

Do not maintain a competing architecture or language semantics in this implementation repository. Propose new public contract semantics in Next first and obtain the applicable design gate before changing the published machine contract.

## CA-SL 1.6.0 authoring

- Each Skill has `SKILL.md`. `assurance/` is optional; without Assurance, shared Schema/Script resources remain usable and the Skill is LLM-guided only.
- When Assurance is present, its authoritative source is `assurance/contract.yaml`, `assurance/procedure.yaml`, and `assurance/predicates.yaml`. `when` is a **top-level optional Contract CEL bool expression**, never a SKILL.md Front Matter field.
- The Skill author references Capability IDs only. Every Skill-facing Capability maps to exactly one public Callable, and each public Callable belongs to exactly one Capability. Callable IDs and backendOperationIds are internal Provider/Compiler/Runtime identities, not author source.
- Procedure Nodes use precondition, operation, observation, postcondition stages; no author-level wait/await/polling or dynamic free-form execution.
- Request Schema is Skill-owned `schemas/*.schema.yaml`. Local G.4 is a closed JSON Schema Draft 2020-12 subset; pinned original OpenAPI 3.0 Schema Component aliases retain their native dialect and reachable closure. Do not rewrite original 3GPP YAML or force G.4 onto the OAS3 target.
- The `when` static Event binding exposes only `event.type` (required non-empty string), and typed `input` requires a declared requestSchema; optional/nullable input must be guarded. Selection does not call Codec.
- No v1alpha5 reader, converter, compatibility alias, mixed Catalog, fallback or release re-interpretation.

## Publisher validation and CI

- `make verify` preserves historical v1alpha5 source-hygiene checks, runs 1.6.0 publisher static inventory tests and the SR-031 Source Bundle structural / fixture tests.
- `python scripts/verify_ca_sl160_publisher.py` runs 1.6.0 machine author-schema positive/negative fixtures (requires pinned `jsonschema` in CI).
- `python scripts/verify_sr031_source_bundle.py` validates the SR-031 Source Lock and consumer handoff (requires pinned `jsonschema` + `PyYAML`). `--source-root <pinned OpenAMSM Source Root>` additionally rebuilds the lock, byte-compares the four published original YAML files and proves a deterministic rebuild; hosted CI reports that audited step `NOT_RUN`. `--release` is a fail-closed gate: it must stay blocked until the OpenAMSM owner signs the source snapshot and a release is separately authorized.
- SR-031 publishes the original OpenAMSM OpenAPI 3.0 YAML byte-for-byte: no YAML load/dump/format/normalization, no per-file digest or package hash, manifest outside the YAML tree, selection-scoped lazy `$ref` closure. The four original 3GPP YAML documents are not committed to this repository; they are only copied into an authorized release-candidate bundle.
- `python -B scripts/sr031_schema_only_package.py --bundle <built bundle> --out <dir>` derives the **interim** Schema-only `connectionagent.io/interface-package/2` bridge package from a built Source Bundle (one `schema` export selecting the audited OpenAPI 3.0 requestBody root via exact `#/components/schemas/...` pointer; all audited YAMLs declared in `files[]` and copied byte-for-byte; no digest). The pinned Compiler `/2` schema copy and provenance are in `contracts/sr-031/interface-package-2.schema.json` / `.SOURCE.md`. This bridge does not freeze an SR-031 dependency kind, is not SR-031/Compiler product acceptance, and `--require-release-ready` must stay blocked until the owner signs the source snapshot and a release is authorized.
- `python scripts/verify_ca_sl160_publisher.py --release` is a **fail-closed** release gate. CI publishes only from main after all required schemas, Golden inventory and immutable source/version metadata are release-ready.
- GitHub CI publishing is defined in `.github/workflows/ca-sl-1.6.0-release.yml`; tag `ca-sl-1.6.0`. It packages the normative source, profile, author schemas, Golden fixtures and Release Record. Never forge a tag/asset or weaken tests to force publishing.
- Passing Publisher checks is **not** Compiler/Runtime/Owner/Provider/5GC E2E PASS. Preserve independent qualification boundaries and exact tested SHAs.
- Review rounds are append-only PR top-level comments and separately retained artifacts; do not replace earlier findings by rewriting the PR description.

## Implementation evidence

For any PR, record Next design fixed SHA, Publisher head/base, machine schema / Golden paths, tests run, CI URLs and resulting immutable Release identity. Separate author language publication from Compiler G0-05～08 and Bundle product readiness.
