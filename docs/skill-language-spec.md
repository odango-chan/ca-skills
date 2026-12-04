# CA-SL 1.6.0 — Current language specification / 当前语言规范入口

**Language target / 语言目标：** `connectionagent.io/v1.6.0`.

## Authoritative source and publication

- **Central design authority:** [Next CA-SL 1.6.0](https://github.com/odango-chan/ca-agent-next/blob/main/docs/规范/CA-SL%201.6.0完整语言规范.md).
- **Versioned published source:** [CA-SL 1.6.0 complete text](skill-language-spec.v1.6.0.zh-CN.md).
- **Machine contract:** [1.6.0 author profile](../contracts/ca-sl-1.6.0/author-profile.json) and [author schemas](../contracts/ca-sl-1.6.0/schemas).
- **Golden expectations:** [1.6.0 Golden](../tests/golden/ca-sl-1.6.0/golden-cases.json) and [executable author-schema fixtures](../tests/golden/ca-sl-1.6.0/author-schema-fixtures.json).
- **Release and qualification boundaries:** [1.6.0 release record](releases/ca-sl-1.6.0.md). CI release tag: `ca-sl-1.6.0`.

## Single-version authoring

New Skill authoring, Compiler interfaces, Bundle publication, Runtime and Studio target only CA-SL **1.6.0**. `SKILL.md` is required, `assurance/` optional, and `when` belongs only in `assurance/contract.yaml` when Assurance is present. Public author operations reference Capability IDs; Capability ↔ public Callable is one-to-one.

There is **no** v1alpha5 parser compatibility, alias, migration, fallback, mixed runtime or automatic conversion. Legacy source must be rewritten and republished before 1.6.0 consumption.

## Historical, read-only language records

- [CA-SL v1alpha5 normative source](skill-language-spec.v1alpha5.zh-CN.md) and [historical release record](releases/ca-sl-v1alpha5.md).
- [CA-SL v1alpha4 baseline](skill-language-spec.v1alpha4.zh-CN.md).
- The archived read-only `archive/v1alpha5/examples/skills/`, Wait/Ingress registries and legacy Compiler v2.0.2 checks remain audit/behavior fixtures; they are **not** CA-SL 1.6.0 authoring or Compiler qualification.

## Qualification boundary

A passing Publisher author-schema CI verifies language structure and reference fixtures. It does **not** qualify CEL execution, full OAS3 resolver semantics, Compiler 3.0.0, Provider/Owner packages, Runtime/Agent, Skill Bundles, or 5GC E2E. Those have separate published assets and tests.
