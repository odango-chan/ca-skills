# Decode semantic predicate tests (CA-SL 1.6.0 lifecycle Skills)

Value-level tests for the corrected admission gates of
`establish-pdu-session-mas`, `modify-pdu-session-mas` and `release-pdu-session-mas`.

The frozen Compiler 3.0.0 validates the evaluator *shape* only — it does not parse or
type-check predicate `expression` bodies and the built `/2` artifact carries predicate IDs
but no expression text. These tests therefore evaluate the authored CEL directly with a
reference CEL runtime (`cel-python`), which is a test harness, **not** the SR-013
production runtime (still external).

## Run

```bash
python3 -m pip install pyyaml cel-python
python3 tests/decode-semantic/semantic_predicate_tests.py
```

Exit code `0` means every executable case matched its expectation; `results.json` is
rewritten with the per-case detail.

## Captures (real, not synthesized)

`captures/` holds Provider Codec decode results copied verbatim from the real M2 runs
(real OpenAMSM SMF/UPF behind the mandatory SCP, Mock AMF as the only AMF-side SBI peer):

| file | content | provenance |
| --- | --- | --- |
| `modify-0xc9-decode.json` | `protocol.nas.5gsm.decode` result of the real 33-byte 5GSM `0xC9` (sha256 `21c9f0f9…`) | ca-agent-next M2 Host-driven Modify evidence |
| `release-0xd1-decode.json` | decode of the real 4-byte 5GSM `0xD1` | ca-agent-next M2 Host-driven Release evidence |
| `release-n2Command-decode.json` | decode of the real Owner-built N2 release command | same run |
| `release-build-command.json` | the Owner `SSM.BUILD_RELEASE_COMMAND` output used by the N2 predicate | same run |
| `predicate-expressions.json` | historical extract of the predicate bodies (the harness now reads the authored YAML directly; kept for traceability) | generated from this package |

The real `0xC9` capture is `NOT_QUALIFIED` with `fiveQiWithoutAuthorization = 9` and
`requestedQosHasUnauthorizedFiveQi = true`. That is the Provider's by-design outcome for a
Requested QoS carrying a 5QI, and it is why the corrected gate (correctly) rejects the
earlier execution-path scenario.

## Design rules

- A positive case may only use an unmodified real capture. No protocol field is invented
  to make a positive pass. Two required positives therefore run as `NOT_RUN`: no captured
  `0xC1` decode exists (Host-driven Create was not executed) and no real *qualified* `0xC9`
  exists.
- Negative cases are derived from those same real captures (message type, status,
  qualification, header presence, PSI mismatch, flow count, unauthorized-5QI marker) plus
  two states the real producer never emits (already-qualified + unauthorized marker; two
  requested flows).
- Blocked bindings (decoded integer QoS values vs Owner decimal-string parameters; decoded
  PTI vs Owner `pti`) are reported `NOT_RUN`, never `PASS`.

## Out of scope

This harness does not run the Host Runtime, the Provider process, the Owner or the 5GC. It
proves predicate *values* only; the Host/Provider/Owner execution path is evidenced
separately (ca-agent-next M2 runs).
