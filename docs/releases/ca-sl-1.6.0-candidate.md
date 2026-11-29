# CA-SL 1.6.0 Publisher Release Record — CANDIDATE

**Status: CANDIDATE / NOT_RELEASED / NOT_QUALIFIED. This file is not a published Release.**

- Language target: `connectionagent.io/v1.6.0`
- Publisher: `odango-chan/ca-skills`
- Central design: `odango-chan/ca-agent-next` — design candidate commit `40466652cfe6a0fe27275d10b25c72c3bab792c5`, [design PR #158](https://github.com/odango-chan/ca-agent-next/pull/158)
- Design gate: [Next #157](https://github.com/odango-chan/ca-agent-next/issues/157)
- Publisher issue: [ca-skills #90](https://github.com/odango-chan/ca-skills/issues/90)
- Compiler G0: [Next #153](https://github.com/odango-chan/ca-agent-next/issues/153)
- Publisher PR: [ca-skills #91](https://github.com/odango-chan/ca-skills/pull/91)
- Publisher reviewed head SHA: NOT_ESTABLISHED
- Published commit/tag: NOT_RELEASED
- GitHub Release asset(s): NOT_RELEASED
- Release verification: NOT_RUN

## Candidate inputs

- `docs/skill-language-spec.v1.6.0.zh-CN.md`: candidate copy of the pinned Next design at the above commit; still says DRAFT / REVIEW_REQUESTED.
- `contracts/ca-sl-1.6.0/author-profile.json`: declarative language target, author boundary, CEL/G.4 and Event metadata machine profile. Candidate, not an approved product/Compiler schema.
- `contracts/ca-sl-1.6.0/schemas/{contract,procedure,predicates,scripts-manifest}.schema.json`: **candidate** closed author-structure JSON Schema for the four author YAML roots. These schemas deliberately do not replace Compiler cross-file linking/type checks.
- `tests/golden/ca-sl-1.6.0/golden-cases.json`: declarative positive/negative expectation inventory, not an executable Compiler conformance suite.
- `tests/test_ca_sl_160_publisher.py`: static candidate integrity tests (including author-schema structural inventory, not CEL/OAS parser validation).

## Gates before this can become a released record

1. **Next design**: independently review latest CA-SL 1.6.0 / SR-029 / G0-01～04, close blocking findings, merge approved Next PR(s), and pin final NextDesignSHA. Do not publish from unapproved `#158` or draft text.
2. **Publisher machine contract**: verify complete author Schema, CEL/G.4/OAS3 dialect profile, Event metadata and executable Golden against the final approved Next semantic contract; correct any missing machine detail without inventing new language semantics.
3. **No legacy compatibility**: update the default language entry and new author instructions to 1.6.0 only at publication; leave v1alpha5 historical spec/record unchanged, no parser/admission fallback.
4. **Validation**: run `make verify` plus a real published-case conformance runner when available, and retain commands, inputs, statuses, environment and fixed SHA. Passing static inventory checks alone is insufficient.
5. **Independent review**: final ca-skills PR Head reviewed by a fresh reviewer; each round appended as a new PR Conversation top-level comment and independent Artifact. Platform approval/required checks must be satisfied separately.
6. **Publication**: merge with verified SHA; publish immutable commit/tag and an actual GitHub Release with the normative spec, machine contract, Golden and final Release Record. Re-read GitHub and record the exact immutable identities; never invent them.
7. **Handoff**: update Next #153 G0-01～04 based solely on actual released artifacts. Do not mark Compiler G0 8/8 or Compiler product AC complete.

## Historical baseline retained

`docs/skill-language-spec.v1alpha5.zh-CN.md` and `docs/releases/ca-sl-v1alpha5.md` remain unchanged as archival evidence. The new 1.6.0 product line has no old-version parser, conversion tool, alias, dual-track implementation or fallback.
