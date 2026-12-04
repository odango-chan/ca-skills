# CA-SL v1alpha5 historical archive (read-only)

This directory is a **read-only historical archive** of CA-SL v1alpha5 Skill sources and
their language-specific docs, moved here by issue #104 when the PDU Session lifecycle
Skills were re-authored for CA-SL 1.6.0.

- Nothing here is an active authoring path, a compatibility layer, a converter, a
  migration tool or a fallback. CA-SL 1.6.0 tooling rejects v1alpha5 source.
- The active packages are [`skills/establish-pdu-session-mas`](../../skills/establish-pdu-session-mas/SKILL.md),
  [`skills/modify-pdu-session-mas`](../../skills/modify-pdu-session-mas/SKILL.md) and
  [`skills/release-pdu-session-mas`](../../skills/release-pdu-session-mas/SKILL.md).
- The archived content is preserved for source audit and business-semantics traceability
  only. It is not qualified, not published and must not be edited except for provenance
  corrections that do not change language semantics.

## Contents

| Path | Former location | Content |
| --- | --- | --- |
| [`skills/establish-pdu-session-mas/`](skills/establish-pdu-session-mas/SKILL.md) | `skills/establish-pdu-session-mas/` | v1alpha5 OpenAMSM MAS policy-first session package (11 files). |
| [`examples/skills/establish-pdu-session/`](examples/skills/establish-pdu-session/SKILL.md) | `examples/skills/establish-pdu-session/` | Conventional 5GC PDU Session example with Node-entry Wait. |
| [`examples/skills/establish-pdu-session-mas/`](examples/skills/establish-pdu-session-mas/SKILL.md) | `examples/skills/establish-pdu-session-mas/` | OpenAMSM MAS PDU Session example and pinned operation mapping. |
| [`examples/skills/modify-pdu-session-mas/`](examples/skills/modify-pdu-session-mas/SKILL.md) | `examples/skills/modify-pdu-session-mas/` | OpenAMSM Scheme C Modify example and operation mapping. |
| [`examples/skills/release-pdu-session-mas/`](examples/skills/release-pdu-session-mas/SKILL.md) | `examples/skills/release-pdu-session-mas/` | OpenAMSM Scheme C Release example and operation mapping. |
| [`examples/README.md`](examples/README.md) | `examples/README.md` | Former example index. |

Repository-wide v1alpha5 normative text, release records and machine Golden remain in
their published historical locations under `docs/` and `tests/golden/` as required by
`AGENTS.md`; they are likewise read-only evidence, not an authoring or compatibility path.
