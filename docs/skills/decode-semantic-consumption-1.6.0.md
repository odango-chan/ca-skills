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

Decode input source (never a Skill argument or LLM parameter):

| Procedure | Raw bytes | Provider READ Capability | Output Schema (`$id`) |
| --- | --- | --- | --- |
| Create `0xC1` | Host-owned `n1Message` artifact slot, injected as the private `n1_sm` argument | `protocol.nas.5gsm.decode` | `urn:wtlab:ca-client-tools:openamsm:codec-nas-5gsm-decode-output:v3` |
| Modify `0xC9` | same Host-owned slot / `n1_sm` | `protocol.nas.5gsm.decode` | `urn:wtlab:ca-client-tools:openamsm:codec-nas-5gsm-decode-output:v3` |
| Release `0xD1` | same Host-owned slot / `n1_sm` | `protocol.nas.5gsm.decode` | `urn:wtlab:ca-client-tools:openamsm:codec-nas-5gsm-decode-output:v3` |
| Release N2 command | Owner build output `n2_sm_hex` staged by the Host as `n2Message` / `n2_sm` + Host-owned `n2_root` | `protocol.ngap.n2-sm-transfer.decode` | `urn:wtlab:ca-client-tools:openamsm:codec-ngap-n2-sm-transfer-decode-output:v3` |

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

## Consolidated decode field -> business parameter matrix

Types are the real Provider v3 codec output types against the real Owner MAS 1.6.0 input
types (Owner QoS numerics are decimal strings, minLength 1). "Gate" means the field is
consumed by a Predicate; "Operation" means it would flow into an Owner argument.

| # | Procedure | Decode field (Provider v3) | Decode type | Consumed by | Owner parameter (type) | Binding status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Create 0xC1 | `protocol` / `status` / `messageType` / `lifecycle` / `direction` | string enums | gate | — | enforced (message identity) |
| 2 | Create 0xC1 | `qualification.qualified` | boolean | gate | — | enforced (must be true) |
| 3 | Create 0xC1 | `header.pduSessionIdentity` | integer 1..15 | gate | — (SBI PDU Session ID is the same value) | enforced: `== inputs.pduSessionId` |
| 4 | Create 0xC1 | `projection.pduSessionType` | integer (no bounds) | gate | `pduSessionType` (string const `"IPV4"`) on PA.CREATE_SM_POLICY / PA.UPDATE_SM_POLICY / UPN.CREATE_UP_SESSION | enforced as `== 1` (IPv4) before the Owner literal `"IPV4"` is used; direct binding impossible (int vs string, plus code→literal mapping) |
| 5 | Create 0xC1 | `projection.dnn`, `projection.snssai` | — | — | `dnn`, `sNssai` | **absent from the 0xC1 profile**; sourced from SBI PostSmContexts JSON only |
| 6 | Create 0xC1 | `projection.sscMode`, `capability5GSM`, `maxSupportedPacketFilters`, `alwaysOnRequested`, `integrityProtectionMaxDataRate` | mixed | — | — | not consumed: not required by Owner 1.6.0 create ops and outside the IPv4-only Goal |
| 7 | Modify 0xC9 | `protocol` / `status` / `messageType` / `lifecycle` / `direction` | string enums | gate | — | enforced (SUCCESS + modification request) |
| 8 | Modify 0xC9 | `qualification.qualified` | boolean | gate | — | enforced (must be true) |
| 9 | Modify 0xC9 | `header.pduSessionIdentity` | integer 1..15 | gate | `psi` (integer 1..15) on UPN.MODIFY_QOS_DELTA | gate enforces `== inputs.pduSessionId`; argument still uses `inputs.pduSessionId` (header is optional, so it is not a SourcePath) |
| 10 | Modify 0xC9 | `projection.requestedQosFlows` size | integer | gate | — | enforced `== 1` |
| 11 | Modify 0xC9 | `projection.requestedQosHasUnauthorizedFiveQi` | boolean (optional) | gate | — | enforced absent-or-false |
| 12 | Modify 0xC9 | `projection.requestedQosFlows[0].qfi` | integer | — | `qfi` (string) | **BLOCKED** (no array element access, no int→string) |
| 13 | Modify 0xC9 | `...gfbrUplinkBps` / `gfbrDownlinkBps` / `mfbrUplinkBps` / `mfbrDownlinkBps` | integer (bit/s) | — | `gfbr_ul` / `gfbr_dl` / `mfbr_ul` / `mfbr_dl` (string, bit/s decimal) | **BLOCKED** |
| 14 | Modify 0xC9 | `projection.requestedQosFlows[0].fiveQiWithoutAuthorization` | integer | — | must never map to `five_qi` | forbidden by design (unauthorized 5QI); a decode carrying it is unqualified |
| 14b | Modify 0xC9 | `projection.requestedQosFlows[0].operation` (QoS-flow operation code: 1 create / 2 delete / 3 modify) | integer | — | `qos_flows_delta: "1"` (string const) on UPN.MODIFY_QOS_DELTA | **not consumed and NOT expressible as a guard**: the gate cannot read the array element, so a *qualified* single-flow **Delete** request would pass admission and invoke the modify delta. Documented residual semantic risk (no such capture exists; inferred from the Profile and the real producer). |
| 15 | Release 0xD1 | `protocol` / `status` / `messageType` / `lifecycle` / `direction` | string enums | gate | — | enforced (SUCCESS + release request) |
| 16 | Release 0xD1 | `qualification.qualified` | boolean | gate | — | enforced (must be true) |
| 17 | Release 0xD1 | `header.pduSessionIdentity` | integer 1..15 | gate | `psi` (integer) on SSM.BUILD_RELEASE_COMMAND and the cleanup ops | gate enforces `== inputs.pduSessionId`; arguments keep `inputs.pduSessionId` |
| 18 | Release 0xD1 | `header.procedureTransactionIdentity` (PTI) | integer 0..254 | — | `pti` (string) on SSM.BUILD_RELEASE_COMMAND | **BLOCKED** (int→string, and optional header is not a SourcePath) |
| 19 | Release (N2 command) | `root` / `lifecycle` / `direction` / `status` / `qualification.qualified` | enums/boolean | gate | — | enforced (release-command transfer, RELEASE, REQUEST, SUCCESS, qualified) |
| 20 | Release (N2 command) | transaction identifiers (`psi`, `pti`, `release_txn`, `release_generation`) | — | — | `release_txn` / `release_generation` on the confirm ops | **not provided by the N2 Codec Schema**; they exist only in the Owner build output (`build_command.operation.output.*`), which the confirms already bind |

### Minimal blockers for the three binding rows (12, 13, 18)

All three need an extension of the frozen CA-SL 1.6.0 language/Profile (or a coordinated
Provider/Owner contract change); none can be fixed inside a Skill:

1. **Canonical decimal-string projection or conversion.** Owner QoS numeric inputs are
   strings; the decoder emits integers. CA-SL 1.6.0 has no `string(x)`/`int(x)`
   (`CEL_INVALID`) and no cross-type `==` overload, and an int SourcePath is rejected for a
   string argument (`INPUT_TYPE_MISMATCH`).
2. **Array element access.** `_[_]` and the list macros (`exists` / `all` / `map`) are
   rejected by the checked CEL profile (`has()` and `size()` are allowed), and
   argument/predicate SourcePath cannot address `requestedQosFlows[0]` (an unsupported
   path is silently treated as a string literal and only fails when the target is not a
   string).
3. **Predicate expression compilation.** Compiler 3.0.0 validates only the evaluator shape
   (expression vs script); predicate CEL bodies are neither parsed nor type-checked, so
   the mandated equality gate cannot even be statically proven today. The local semantic
   tests therefore evaluate the authored CEL with the reference `cel-python` runtime.

A Provider-side alternative also closes rows 12/13/18 (the Codec projects canonical
decimal strings); an Owner-side alternative is an Owner callable that exposes the
normalized target for comparison. Neither was implemented here: this correction is
author-source only.

## Validation (author source, local)

- Compiler `v3.0.0` (`sha256:65e9ffd8…1342`): all three Skills `check` / `build` /
  `verify` exit 0, zero diagnostics.
- Host path (ca-agent-next PR #217 runtime): `/2` layout, `import_package`,
  `validate_assurance`, `preflight_compiler2_artifact`, per-capability Owner/Provider
  binding and `verify_procedure_bindings` — 82/82 checks PASS. Scope of this claim: it
  validates import / Assurance / preflight / capability-binding only. The Host defines the
  predicate seam as an injected port and the local park is non-executing, so 82/82 does
  **not** execute any predicate CEL (see blocker 3). The Host Context and Owner Interface
  Packages used are CANDIDATE snapshots, not official 1.6.0 publications.
- Semantic predicate tests (reference CEL runtime `cel-python 0.5.0`) against the real M2
  decode captures: 19 PASS, 0 FAIL, 4 NOT_RUN. The real captured 0xC9 is
  `NOT_QUALIFIED` with `requestedQosHasUnauthorizedFiveQi = true`, so the corrected gate
  correctly rejects the previous execution-path scenario; the real 0xD1 and the real
  Owner-built N2 command pass. NOT_RUN items are exactly the blocked bindings above plus
  the Create positive case (no captured 0xC1 decode; Host-driven Create not executed —
  no protocol field fabricated).

## Product consequence (must be stated for reviewers)

The only real captured `0xC9` request in the M2 evidence carries a 5QI, so the Provider
marks it `NOT_QUALIFIED` **by design** (`fiveQiWithoutAuthorization` +
`requestedQosHasUnauthorizedFiveQi`). With the corrected gate there is therefore currently
**no passing real Modify path for any 5QI-carrying request** (the only real capture we
have): it fails closed at `decode_n1` before any Owner call. A request that omits the 5QI
parameter could in principle be qualified, but no such real capture exists, so that path is
`NOT_RUN` rather than proven. The earlier M2 Host-driven Modify run (which reached a COMMITTED Owner receipt
while this decode was `NOT_QUALIFIED`) is **superseded** by this gate decision: it proved
the execution path, not decode-semantic compliance. Create/Release admission gates do not
have this problem (their real captures are qualified), but their decode→Owner value
binding is the separate blocked row set above.

## Reproducibility

The semantic predicate tests and their real decode captures are committed under
`tests/decode-semantic/` (`captures/`, `semantic_predicate_tests.py`, `README.md`) and run
against the reference `cel-python` CEL runtime; the Compiler evidence is reproduced by
`scripts/build_ca_sl_160_bundles.py` with the released `skillc2 v3.0.0`. The Host
82-check validation requires the ca-agent-next PR #217 worktree and is therefore recorded
as an environment-dependent result, not as a repository-only artifact.

## Boundaries

- No change to Goal #197 acceptance, Stage M/U split or UERANSIM limits.
- No Compiler/Runtime/Host/Provider/Owner change, no Codec Schema change, no new node
  type, no `operation.script`, no unsupported expression, no UNKNOWN→PASS.
- PR #105 remains Draft/OPEN; this note is not a product or E2E qualification.
