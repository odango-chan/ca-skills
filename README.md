# ConnectionAgent Skills

[简体中文](README.zh-CN.md)

ConnectionAgent Skill Language (CA-SL) describes how a Skill declares its inputs, calls tools, and verifies that it reached its goal. This repository publishes the language specification, authoring guides, and Skill examples.

## Current release

**CA-SL 1.6.0** (`connectionagent.io/v1.6.0`) is the only new authoring language. Its source record is [docs/releases/ca-sl-1.6.0.md](docs/releases/ca-sl-1.6.0.md); final tag/asset publication is owned by CI, not this repository state.

- Use the [CA-SL 1.6.0 language specification](docs/skill-language-spec.v1.6.0.zh-CN.md), [author profile](contracts/ca-sl-1.6.0/author-profile.json) and [author schemas](contracts/ca-sl-1.6.0/schemas).
- See the [documentation index](docs/README.md) for schemas, diagnostics, and historical material.
- The historical **CA-SL v1alpha5** material ([release record](docs/releases/ca-sl-v1alpha5.md)) remains read-only audit evidence. No v1alpha5 compatibility, alias, conversion, fallback or dual-acceptance path exists.

## Active CA-SL 1.6.0 Skills

| Skill | Lifecycle |
| --- | --- |
| [`establish-pdu-session-mas`](skills/establish-pdu-session-mas/SKILL.md) | Create — policy-first initial PDU Session Establishment through the OpenAMSM SMF MAS Owner transaction. |
| [`modify-pdu-session-mas`](skills/modify-pdu-session-mas/SKILL.md) | Modify — UE-requested QoS modification, decoded with the published Provider NAS 5GSM Codec READ. |
| [`release-pdu-session-mas`](skills/release-pdu-session-mas/SKILL.md) | Release — UE-requested Scheme C release with N1/N2 command build and confirmations. |

The three Skills are re-authored CA-SL 1.6.0 YAML-only packages; their coverage, archive location and local Compiler evidence are recorded in [docs/skills/mas-lifecycle-1.6.0.md](docs/skills/mas-lifecycle-1.6.0.md). Local Compiler Check/Build/Verify evidence is **not** Runtime, Owner, Provider, 5GC E2E or Bundle publication.

## Archived v1alpha5 Skill sources

The pre-1.6.0 v1alpha5 Skill sources and their language-specific docs are moved read-only to [archive/v1alpha5/](archive/v1alpha5/README.md): the conventional 5G Core PDU Session, the OpenAMSM MAS PDU Session, Modify and Release examples, and the earlier `skills/establish-pdu-session-mas` package. They are not an active authoring path.

## Local verification

With Git, Make, and Python 3.11 available, run:

```sh
git clone https://github.com/odango-chan/ca-skills.git
cd ca-skills
make verify
```

This checks package layout, local references, specification structure, Wait and Ingress registries, and the MAS Modify / Release source-mapping and safe-route regression suite. It does not run Runtime, Qualification or live 5GC tests.

## Contributing

See the [contribution guide](CONTRIBUTING.md) for reporting issues, preparing changes, and verifying a pull request.

## License

A repository-wide license is pending. See the [source provenance and licensing notes](docs/source-provenance.md).
