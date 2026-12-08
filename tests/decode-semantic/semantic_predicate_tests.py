#!/usr/bin/env python3
"""Semantic predicate tests for the CA-SL 1.6.0 PDU-session lifecycle Skills.

Evaluates the *authored* predicate CEL of the three lifecycle Skills with a reference CEL
runtime against real Provider Codec decode captures taken from the real OpenAMSM / Mock
AMF M2 runs. It is a semantic (value-level) complement to the Compiler's static
check/build/verify: the frozen Compiler 3.0.0 validates evaluator shape only and does not
parse or type-check predicate expression bodies, so value-level behaviour has to be shown
here.

Rules honoured by this harness:
  * positives use unmodified real captures; no protocol field is invented to make a
    positive pass;
  * negatives are derived from those same captures (status/qualification/header/PSI/flow
    count/unauthorized-5QI changes) plus two producer-impossible states;
  * anything that cannot be expressed by CA-SL 1.6.0 (the decode -> Owner value equality)
    is reported NOT_RUN, never PASS.

Usage (needs PyYAML + cel-python):
    python3 tests/decode-semantic/semantic_predicate_tests.py
Exit code 0 when every executable case matches its expectation.
"""
from __future__ import annotations

import copy
import json
import pathlib
import sys

import yaml

try:
    import celpy
except ImportError:  # pragma: no cover - environment guidance only
    raise SystemExit("cel-python is required: python -m pip install cel-python")

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
CAPTURES = HERE / 'captures'
RESULTS: list[dict] = []


def load_capture(name: str) -> dict:
    return json.loads((CAPTURES / name).read_text(encoding='utf-8'))


def predicate_expression(skill: str, predicate: str) -> str:
    doc = yaml.safe_load(
        (REPO / 'skills' / skill / 'assurance' / 'predicates.yaml').read_text(encoding='utf-8')
    )
    return ' '.join(str(doc['predicates'][predicate]['evaluator']['expression']).split())


def cel(value):
    return celpy.json_to_cel(value)


def evaluate(expression: str, activation: dict) -> bool:
    env = celpy.Environment()
    return bool(env.program(env.compile(expression)).evaluate(activation))


def case(skill: str, predicate: str, name: str, expression: str, activation: dict,
         expected, note: str) -> None:
    if expected is None:
        RESULTS.append({'skill': skill, 'predicate': predicate, 'case': name,
                        'expected': None, 'actual': None, 'ok': False, 'note': note})
        return
    try:
        actual = evaluate(expression, activation)
    except Exception as exc:  # noqa: BLE001 - a real evaluator failure is reported, not hidden
        RESULTS.append({'skill': skill, 'predicate': predicate, 'case': name,
                        'expected': expected, 'actual': f'ERROR {type(exc).__name__}: {exc}',
                        'ok': False, 'note': note})
        return
    RESULTS.append({'skill': skill, 'predicate': predicate, 'case': name,
                    'expected': expected, 'actual': actual, 'ok': actual == expected,
                    'note': note})


def main() -> int:
    modify = load_capture('modify-0xc9-decode.json')
    release_n1 = load_capture('release-0xd1-decode.json')
    release_n2 = load_capture('release-n2Command-decode.json')
    build_output = load_capture('release-build-command.json')

    create_pred = predicate_expression('establish-pdu-session-mas', 'pdu.establish.n1_request_admitted')
    modify_pred = predicate_expression('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted')
    release_pred = predicate_expression('release-pdu-session-mas', 'release.n1_request_admitted')
    n2_pred = predicate_expression('release-pdu-session-mas', 'release.n2_command_built')

    # ------------------------------------------------------------------ establish
    case('establish-pdu-session-mas', 'pdu.establish.n1_request_admitted', 'real-0xc1-positive',
         create_pred, {'decoded': None, 'pduSessionId': 6}, None,
         'NOT_RUN: no captured 0xC1 decode exists (Host-driven Create not executed); '
         'a positive would require inventing protocol fields')
    case('establish-pdu-session-mas', 'pdu.establish.n1_request_admitted', 'real-0xc9-as-create',
         create_pred, {'decoded': cel(modify), 'pduSessionId': 6}, False,
         'a real 0xC9 capture must not satisfy the Create admission predicate')

    # --------------------------------------------------------------------- modify
    case('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted', 'real-0xc9-capture',
         modify_pred, {'decoded': cel(modify), 'pduSessionId': 6}, False,
         'real capture is NOT_QUALIFIED / qualified=false / unauthorized 5QI -> FAIL')
    case('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted', 'psi-mismatch',
         modify_pred, {'decoded': cel(modify), 'pduSessionId': 7}, False,
         'SBI PSI differs from the decoded header PSI -> FAIL')
    no_header = copy.deepcopy(modify)
    no_header.pop('header', None)
    case('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted', 'missing-header',
         modify_pred, {'decoded': cel(no_header), 'pduSessionId': 6}, False,
         'missing 5GSM header -> FAIL')
    invalid = copy.deepcopy(modify)
    invalid['status'] = 'INVALID'
    case('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted', 'status-invalid',
         modify_pred, {'decoded': cel(invalid), 'pduSessionId': 6}, False, 'status INVALID -> FAIL')
    partial = copy.deepcopy(modify)
    partial['status'] = 'PARTIAL'
    case('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted', 'status-partial',
         modify_pred, {'decoded': cel(partial), 'pduSessionId': 6}, False, 'status PARTIAL -> FAIL')
    unqualified = copy.deepcopy(modify)
    unqualified['qualification']['qualified'] = False
    case('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted', 'qualified-false',
         modify_pred, {'decoded': cel(unqualified), 'pduSessionId': 6}, False,
         'qualification.qualified false -> FAIL')
    unauth = copy.deepcopy(modify)
    unauth['status'] = 'SUCCESS'
    unauth['qualification']['qualified'] = True
    unauth['projection']['requestedQosHasUnauthorizedFiveQi'] = True
    case('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted', 'unauthorized-fiveqi-flag',
         modify_pred, {'decoded': cel(unauth), 'pduSessionId': 6}, False,
         'unauthorized-5QI marker set -> FAIL (5QI never treated as authorized)')
    two_flows = copy.deepcopy(modify)
    two_flows['projection']['requestedQosFlows'] = [
        dict(modify['projection']['requestedQosFlows'][0]),
        dict(modify['projection']['requestedQosFlows'][0]),
    ]
    case('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted', 'two-requested-flows',
         modify_pred, {'decoded': cel(two_flows), 'pduSessionId': 6}, False,
         'more than one requested QoS flow -> FAIL')
    case('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted', 'decode-owner-equality',
         modify_pred, {'decoded': cel(modify), 'pduSessionId': 6}, None,
         'NOT_RUN: CA-SL 1.6.0 cannot express decoded integer QoS == Owner decimal-string '
         'parameter (no array indexing, no conversion, no cross-type compare)')
    case('modify-pdu-session-mas', 'pdu.modify.n1_request_admitted', 'real-qualified-0xc9',
         modify_pred, {'decoded': None, 'pduSessionId': 6}, None,
         'NOT_RUN: no real qualified 0xC9 capture exists; no field fabricated')

    # -------------------------------------------------------------------- release
    case('release-pdu-session-mas', 'release.n1_request_admitted', 'real-0xd1-positive',
         release_pred, {'decoded': cel(release_n1), 'pduSessionId': 6}, True,
         'real 0xD1 capture: SUCCESS, qualified, header PSI 6')
    case('release-pdu-session-mas', 'release.n1_request_admitted', 'psi-mismatch',
         release_pred, {'decoded': cel(release_n1), 'pduSessionId': 7}, False,
         'SBI PSI differs from the decoded header PSI -> FAIL')
    rel_no_header = copy.deepcopy(release_n1)
    rel_no_header.pop('header', None)
    case('release-pdu-session-mas', 'release.n1_request_admitted', 'missing-header',
         release_pred, {'decoded': cel(rel_no_header), 'pduSessionId': 6}, False,
         'missing 5GSM header -> FAIL')
    rel_partial = copy.deepcopy(release_n1)
    rel_partial['status'] = 'PARTIAL'
    case('release-pdu-session-mas', 'release.n1_request_admitted', 'status-partial',
         release_pred, {'decoded': cel(rel_partial), 'pduSessionId': 6}, False,
         'non-SUCCESS status -> FAIL')
    rel_unq = copy.deepcopy(release_n1)
    rel_unq['qualification']['qualified'] = False
    case('release-pdu-session-mas', 'release.n1_request_admitted', 'qualified-false',
         release_pred, {'decoded': cel(rel_unq), 'pduSessionId': 6}, False,
         'qualification.qualified false -> FAIL')
    case('release-pdu-session-mas', 'release.n1_request_admitted', 'real-0xc9-as-release',
         release_pred, {'decoded': cel(modify), 'pduSessionId': 6}, False,
         'a real 0xC9 capture must not satisfy the Release admission predicate')
    case('release-pdu-session-mas', 'release.n1_request_admitted', 'decode-pti-binding',
         release_pred, {'decoded': cel(release_n1), 'pduSessionId': 6}, None,
         'NOT_RUN: decoded integer PTI cannot be bound/compared with the Owner '
         'decimal-string pti (optional-header SourcePath + no conversion)')

    case('release-pdu-session-mas', 'release.n2_command_built', 'real-n2-command-positive',
         n2_pred, {'decoded': cel(release_n2), 'command': cel(build_output)}, True,
         'real Owner-built N2 release command decodes to the release root and is qualified')
    wrong_root = copy.deepcopy(release_n2)
    wrong_root['root'] = 'PDUSessionResourceSetupRequestTransfer'
    case('release-pdu-session-mas', 'release.n2_command_built', 'wrong-root',
         n2_pred, {'decoded': cel(wrong_root), 'command': cel(build_output)}, False,
         'non-release N2 root -> FAIL')
    n2_invalid = copy.deepcopy(release_n2)
    n2_invalid['status'] = 'INVALID'
    case('release-pdu-session-mas', 'release.n2_command_built', 'status-invalid',
         n2_pred, {'decoded': cel(n2_invalid), 'command': cel(build_output)}, False,
         'status INVALID -> FAIL')
    n2_unq = copy.deepcopy(release_n2)
    n2_unq['qualification']['qualified'] = False
    case('release-pdu-session-mas', 'release.n2_command_built', 'qualified-false',
         n2_pred, {'decoded': cel(n2_unq), 'command': cel(build_output)}, False,
         'qualification.qualified false -> FAIL')
    bad_command = dict(build_output)
    bad_command['n2_sm_info_type'] = 'PDU_RES_SETUP_REQ'
    case('release-pdu-session-mas', 'release.n2_command_built', 'owner-command-mismatch',
         n2_pred, {'decoded': cel(release_n2), 'command': cel(bad_command)}, False,
         'Owner build output n2_sm_info_type mismatch -> FAIL')

    summary = {
        'total': len(RESULTS),
        'pass': sum(1 for item in RESULTS if item['ok']),
        'fail': sum(1 for item in RESULTS if not item['ok'] and item['expected'] is not None),
        'notRun': sum(1 for item in RESULTS if item['expected'] is None),
    }
    for item in RESULTS:
        if item['expected'] is None:
            status = 'NOT_RUN'
        else:
            status = 'PASS' if item['ok'] else 'FAIL'
        print(f"[{status}] {item['skill']} / {item['predicate']} / {item['case']}: "
              f"expected={item['expected']} actual={item['actual']}")
    print(json.dumps(summary))
    (HERE / 'results.json').write_text(
        json.dumps({'summary': summary, 'cases': RESULTS}, indent=2) + '\n', encoding='utf-8'
    )
    return 0 if summary['fail'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
