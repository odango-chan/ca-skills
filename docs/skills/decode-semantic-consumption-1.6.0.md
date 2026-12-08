# Decode semantic consumption correction (CA-SL 1.6.0 lifecycle Skills)

Correction applied to the three CA-SL 1.6.0 PDU Session lifecycle Skills after the
Provider Codec Decode integration. Goal: make the decoded 3GPP N1/N2 structured result
actually participate in the business gate and keep the Owner parameters consistent with
the real protocol input semantics. This is an author-source correction only; no
Compiler/Runtime/Host/Provider/Owner change is made and no CA-SL 1.6.0 language feature
is added.

## Data-flow rule

```
real 3GPP N1/N2
  -> Provider Codec Decode (protocol.nas.5gsm.decode / protocol.ngap.n2-sm-transfer.decode)
  -> structured business facts (status / qualification / header / projection)
  -> admission predicate
  -> Owner operation / receipt / commit proof
```

## Per-Skill correction

### establish-pdu-session-mas (0xC1)

- Removed the wrong requirement that the 0xC1 decode projection provide `dnn` and
  `snssai`. The Provider v3 profile-field-ownership declares those only for the
  network-to-UE Establishment Accept; DNN/S-NSSAI are SBI `PostSmContexts` JSON inputs
  and remain sourced from `inputs.dnn` / `inputs.sNssai`.
- The decode gate now requires `status == "SUCCESS"`, `qualification.qualified == true`,
  a present Header whose `pduSessionIdentity` equals the SBI PDU Session ID, and
  `projection.pduSessionType == 1` (IPv4) before any Owner operation may use
  `pduSessionType: "IPV4"`. `sscMode` is not consumed (not required by the Owner 1.6.0
  create operations; outside this IPv4-only Goal).

### modify-pdu-session-mas (0xC9)

- Decode gate rewritten from “not INVALID/UNSUPPORTED” to strict qualification:
  `status == "SUCCESS"` AND `qualification.qualified == true`, mandatory Header with
  `header.pduSessionIdentity == pduSessionId`, exactly one `requestedQosFlows` entry, and
  `projection.requestedQosHasUnauthorizedFiveQi` absent or false.
- A requested 5QI is never treated as an authorized 5QI: `fiveQiWithoutAuthorization` is
  never forwarded as the Owner `five_qi`; a decode carrying it is unqualified and fails
  closed.
- **Blocked:** binding the decoded integer QFI/GFBR/MFBR fields to the Owner
  decimal-string parameters (and the mandated field-by-field equality check) is not
  expressible in CA-SL 1.6.0 / Compiler 3.0.0:
  1. no int ↔ decimal-string conversion or cross-type comparison (`string()`/`int()` are
     `CEL_INVALID`; int vs string `==` has no overload);
  2. no array element access / macros, and argument SourcePath cannot address
     `requestedQosFlows[0]` (an unsupported path silently becomes a string literal);
  3. the Compiler does not parse/type-check predicate `evaluator.expression` bodies.
  The Owner mutation keeps the Host-normalized `inputs.qosTarget`; this is execution-path
  behavior only and Decode-to-Operation semantic binding is **NOT claimed**. Minimal fix:
  add a canonical decimal-string projection/conversion + array element access + predicate
  expression compilation to the CA-SL Profile (or change the Provider/Owner contract so
  the codec projects canonical decimal strings).

### release-pdu-session-mas (0xD1)

- Decode gate now requires `status == "SUCCESS"`, `qualification.qualified == true`,
  mandatory Header with `header.pduSessionIdentity == pduSessionId`.
- **Blocked:** the decoded integer PTI cannot be bound to or strictly compared with the
  Owner decimal-string `pti` before `mas.ssm.n1.release.build` (same language gaps as
  modify). `inputs.pti` therefore remains the Owner input; the pre-build PTI consistency
  gate is not expressible and Decode-to-Operation PTI binding is **NOT claimed**.
- N2 Release Command decode: the existing `root` / `lifecycle` / `direction` / `status` /
  `qualification.qualified` checks are retained. The N2 Codec Schema provides **no**
  transaction identifier (no `psi`, `pti`, `release_txn`, `release_generation`); the
  transaction ids exist only in the Owner build output and are carried into the confirm
  operations.

## Validation (author source, local)

- Compiler `v3.0.0` (`sha256:65e9ffd8…1342`): all three Skills `check` / `build` /
  `verify` exit 0, zero diagnostics.
- Host path (ca-agent-next PR #217 runtime): `/2` layout, `import_package`,
  `validate_assurance`, `preflight_compiler2_artifact`, per-capability Owner/Provider
  binding and `verify_procedure_bindings` — 82/82 checks PASS.
- Semantic predicate tests (reference CEL runtime `cel-python 0.5.0`) against the real M2
  decode captures: 19 PASS, 0 FAIL, 4 NOT_RUN. The real captured 0xC9 is
  `NOT_QUALIFIED` with `requestedQosHasUnauthorizedFiveQi = true`, so the corrected gate
  correctly rejects the previous execution-path scenario; the real 0xD1 and the real
  Owner-built N2 command pass. NOT_RUN items are exactly the blocked bindings above plus
  the Create positive case (no captured 0xC1 decode; Host-driven Create not executed —
  no protocol field fabricated).

## Boundaries

- No change to Goal #197 acceptance, Stage M/U split or UERANSIM limits.
- No Compiler/Runtime/Host/Provider/Owner change, no Codec Schema change, no new node
  type, no `operation.script`, no unsupported expression, no UNKNOWN→PASS.
- PR #105 remains Draft/OPEN; this note is not a product or E2E qualification.
