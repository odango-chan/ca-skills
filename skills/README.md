# Skills

## Active CA-SL 1.6.0 packages

| Package | Role |
| --- | --- |
| [`establish-pdu-session-mas`](establish-pdu-session-mas/SKILL.md) | CA-SL 1.6.0 Create — policy-first initial PDU Session Establishment through the published OpenAMSM SMF MAS 1.6.0 Owner capabilities. |
| [`modify-pdu-session-mas`](modify-pdu-session-mas/SKILL.md) | CA-SL 1.6.0 Modify — UE-requested QoS modification using the published Provider v3.0.0 NAS 5GSM Codec READ. |
| [`release-pdu-session-mas`](release-pdu-session-mas/SKILL.md) | CA-SL 1.6.0 Release — UE-requested Scheme C release with build/confirm N1+N2 and ordered cleanup. |

See [docs/skills/mas-lifecycle-1.6.0.md](../docs/skills/mas-lifecycle-1.6.0.md) for the PDU Session lifecycle scope, archive location and local Compiler evidence.

## Legacy v1alpha5 package

| Package | Role |
| --- | --- |
| [`establish-pdu-session`](establish-pdu-session/SKILL.md) | Conventional 5GC behavior baseline |

The legacy package was synchronized from `odango-chan/ca-agent-demo` commit `4395982fa6efb97714b97901603b2dfb7018c4d0`. The former v1alpha5 `establish-pdu-session-mas` package is moved read-only to [`archive/v1alpha5/skills/establish-pdu-session-mas`](../archive/v1alpha5/skills/establish-pdu-session-mas/SKILL.md). See the [legacy 5GC baseline](../docs/current-5gc-skill-baseline.md) for provenance and open Owner references.
