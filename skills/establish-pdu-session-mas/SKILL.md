---
name: establish-pdu-session-mas
description: Fulfil an admitted UE-requested initial PDU Session Establishment through the published OpenAMSM SMF MAS 1.6.0 Owner capabilities.
---

# Establish PDU Session through the OpenAMSM SMF MAS (CA-SL 1.6.0)

**Language target:** `connectionagent.io/v1.6.0` only. There is no v1alpha5 compatibility
path, alias, fallback or migration. The former v1alpha5 source of this Skill is read-only
history under [`archive/v1alpha5/skills/establish-pdu-session-mas/`](../../../archive/v1alpha5/skills/establish-pdu-session-mas/SKILL.md).

## When to use

Use this Skill for one clearly identified, admitted **initial UE-requested PDU Session
Establishment** (`event.type == "nsmf.create-sm-context"`). The admitted profile is a local,
non-roaming IPv4 session with an explicit DNN, S-NSSAI and **no required secondary
authentication**.

Do not use it for a generic Service Request, session modification, session release,
AMF-initiated release, or a late N1/N2 continuation of an earlier occurrence. Do not
invent a SUPI, PDU Session ID, DNN or S-NSSAI, and do not silently select another profile.
If the exact UE, PDU Session and request occurrence cannot be established, stop.

## Deterministic source of truth

The deterministic contract is the CA-SL 1.6.0 Assurance in this package:
`assurance/contract.yaml`, `assurance/procedure.yaml`, `assurance/predicates.yaml` and the
Skill-owned `schemas/*.schema.yaml`. There is no Python procedure, no generated
procedure and no local Script in this package.

## Business semantics

- The normalized request is admitted first and the retained N1 PDU Session Establishment
  Request (5GSM `0xC1`) is decoded with the published Provider v3.0.0 READ Capability
  `protocol.nas.5gsm.decode`. A non-CREATE/establishment N1, an unqualified decode, or a
  DNN / S-NSSAI that disagrees with the request fails closed.
- Subscription validation must produce the Owner's `sc.subscription-validated` evidence;
  a protocol acknowledgement without the subscription restriction summary is not enough.
- Secondary authentication disposition is explicitly settled (the admitted profile skips
  it under the published Owner contract) before any session context is created.
- The SM Context, UECM registration and the initial policy association are created in the
  published Owner order. The policy association is created **before** anchor selection and
  address allocation; after the address exists the same policy association is updated
  with the actual allocated address.
- Anchor decision, address allocation and charging follow using the current authorized
  policy. The initial N4 session is created on that same session occurrence; the UE/RAN
  access is signalled and the access tunnel is applied to the same user-plane session
  (`mas.upn.up.session.modify`).
- The establishment event is recorded and the final SC context is read back with the
  published Provider READ Capability `openamsm.smf.mas.context.read`. Completion requires
  an `AVAILABLE` SC context plus the forwarding and event facts, not merely successful
  action responses.

Every step binds the exact producer input and the exact current-session output. A value is
never copied from a request field where the Owner/Provider must observe it (allocated
address, N4 SEID, access tunnel), and a previous action response is never used as proof of
a later business fact.

## Completion

For this exact establishment occurrence, completion requires all of the following:

1. The Owner recorded forwarding readiness on the same user-plane session (`n3_synced`).
2. The establishment event marker is recorded.
3. The SC context read-back is `AVAILABLE`.

A model response, an HTTP status or a single successful Owner outcome cannot assert
completion. The final aggregate Postcondition PASS is the only route to `SUCCEEDED`.

## Failure and uncertainty

An explicit, proven business rejection follows the fail-closed route of the failing stage.
After a mutation may have been sent, timeout, disconnect, malformed response or an
ambiguous error must not be treated as proof that the mutation did not commit: the
Procedure routes `OUTCOME_UNKNOWN` to `UNRESOLVED` and never retries the mutation under a
new identity. `FAILED` and `NOT_COMMITTED` are only used where the Owner proof says no
side effect occurred; otherwise the run stops `SAFE_STOPPED` with responsibility preserved.

## Qualification boundary

This is author source plus static Compiler Check/Build evidence only. It is **not** Runtime,
Owner, Provider, 5GC E2E or product qualification, and the dependency snapshots used for
local Compiler evidence are marked CANDIDATE where they are not official Interface
Packages. See `docs/releases/ca-sl-1.6.0.md` and `docs/skills/mas-lifecycle-1.6.0.md`.
