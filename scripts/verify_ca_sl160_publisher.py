#!/usr/bin/env python3
"""CA-SL 1.6.0 Publisher qualification gate.

Runs author YAML-object structural JSON Schema fixtures and verifies the
machine language boundary. Does not implement or claim Compiler CEL/OAS3
evaluation, dependency linking, Runtime, or 5GC qualification.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "contracts/ca-sl-1.6.0"
FIXTURES = ROOT / "tests/golden/ca-sl-1.6.0/author-schema-fixtures.json"
SEMANTIC = ROOT / "tests/golden/ca-sl-1.6.0/golden-cases.json"
SPEC = ROOT / "docs/skill-language-spec.v1.6.0.zh-CN.md"
RECORD = ROOT / "docs/releases/ca-sl-1.6.0.md"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def qualify(release: bool = False) -> dict:
    profile = load(BASE / "author-profile.json")
    require(profile["profileVersion"] == "1.6.0", "wrong profile version")
    require(profile["languageTarget"] == "connectionagent.io/v1.6.0", "wrong machine identity")
    require(profile["author"]["whenLocation"] == "assurance/contract.yaml", "wrong when owner")
    require(not profile["author"]["skillFrontMatterWhenAllowed"], "legacy SKILL.md when allowed")
    require(profile["author"]["publicCapabilityToCallableCardinality"] == "one-to-one", "cardinality drift")
    require(not profile["versionPolicy"]["legacyCompatibility"], "legacy compatibility enabled")
    require(set(profile["when"]["bindings"]["event"]["exposedFields"]) == {"type"}, "unexpected Event metadata")
    require(profile["when"]["bindings"]["event"]["exposedFields"]["type"]["minLength"] == 1, "event.type must be non-empty")
    require(profile["when"]["unknownEventMemberDiagnostic"] == "CEL_INVALID", "wrong unknown member diagnostic")
    local = profile["schema"]["local"]
    oas = profile["schema"]["externalOas3"]
    require(local["rootObjectClosed"], "local root not closed")
    require(not set(("allOf", "anyOf", "oneOf")) & set(local["allowedAssertions"]), "G4 dialect pollution")
    require(oas["onlyViaSingleRefAlias"] and oas["requiresPinnedSourceBundle"], "OAS3 pin missing")
    require(oas["preserveOriginalBytes"] and oas["neverApplyLocalG4ClosureToExternalOas"], "OAS3 rewritten")

    schemas = {}
    for name in ("contract", "procedure", "predicates", "scripts-manifest"):
        schema = load(BASE / "schemas" / (name + ".schema.json"))
        Draft202012Validator.check_schema(schema)
        require(schema["type"] == "object" and schema["additionalProperties"] is False, name + " root not closed")
        schemas[name] = Draft202012Validator(schema)

    fixtures = load(FIXTURES)["cases"]
    seen = set()
    passed = 0
    positive = 0
    negative = 0
    for case in fixtures:
        label = case["id"]
        require(label not in seen, "duplicate fixture: " + label)
        seen.add(label)
        require(case["schema"] in schemas, "unknown author schema: " + label)
        valid = schemas[case["schema"]].is_valid(case["source"])
        require(valid == case["valid"], f"{label}: expected valid={case['valid']}, actual={valid}")
        passed += 1
        positive += bool(case["valid"])
        negative += not case["valid"]
    require(positive > 0 and negative > 0 and passed >= 20, "insufficient author fixture coverage")

    golden = load(SEMANTIC)
    require(len(golden["cases"]) >= 24, "semantic expectation inventory incomplete")
    require(len({x["id"] for x in golden["cases"]}) == len(golden["cases"]), "duplicate semantic Golden")
    require("NOT_RUN" in golden["purpose"], "semantic cases are being misrepresented")
    spec = SPEC.read_text(encoding="utf-8")
    require("CA-SL 1.6.0" in spec and "connectionagent.io/v1.6.0" in spec, "spec identity mismatch")
    require("### 9.1 Event metadata" in spec, "Event metadata design not carried through")
    require("assurance/contract.yaml" in spec, "Contract.when owner missing")

    if release:
        require(profile["status"] == "RELEASE_READY", "publisher profile not approved for release")
        require(golden["status"] == "RELEASE_READY", "Golden inventory not approved for release")
        require("DRAFT / REVIEW_REQUESTED" not in spec, "upstream design copy still DRAFT")
        require(RECORD.is_file(), "final release record missing")
        record = RECORD.read_text(encoding="utf-8")
        require("CA-SL 1.6.0" in record and "READY_FOR_RELEASE" in record, "final record not ready")

    result = {
        "status": "PASS",
        "publisher_profile": profile["languageTarget"],
        "author_fixture_pass": passed,
        "author_positive": positive,
        "author_negative": negative,
        "declarative_semantic_goldens": len(golden["cases"]),
        "semantic_golden_executed": False,
        "compiler_or_runtime_qualified": False,
        "release_gate": release,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()
    qualify(release=args.release)
