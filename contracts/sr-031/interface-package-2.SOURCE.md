# Pinned compiler `/2` Interface Package schema (interim bridge)

This directory contains a byte-identical copy of the frozen-candidate Compiler
`/2` Interface Package schema, used by the **interim** SR-031 -> Compiler bridge
(`scripts/sr031_schema_only_package.py`).

| Item | Value |
|---|---|
| Source repository | `https://github.com/odango-chan/ca-skill-compiler` |
| Source path | `contracts/2/interface-package.schema.json` |
| Pinned source commit | `996b536bae8583ac1481b8ad18680b0445d44740` (Compiler main at the Publisher `/2` hand-off; same blob on `0edefe7`, `a9d4fde`, `f021e43`) |
| Source Git blob | `f3ae1fdc161e50619401d5291b484c3b03f8c386` |
| Pinned copy | `contracts/sr-031/interface-package-2.schema.json` |
| Pinned copy Git blob | must equal `f3ae1fd…` (asserted by `tests/test_sr031_schema_only_package.py`) |

## What the bridge is, and is not

- The **formal** SR-031 deliverable is the byte-identical OpenAPI Source Bundle
  plus Source Lock and consumer handoff. An external Source Bundle dependency
  *kind* is not frozen yet.
- The **interim** consumption path is a Schema-only
  `connectionagent.io/interface-package/2` package: exactly one `schema` export
  selecting the audited `requestBody` root via `dialect: openapi-3.0` and an
  exact `#/components/schemas/...` pointer, with every audited YAML document
  declared in `files[]` and copied byte-for-byte.
- The bridge does **not** freeze a wire format. It is derived from the frozen
  Compiler `/2` contract and must be re-reviewed when SR-031 freezes its Source
  Bundle dependency kind.
- A package produced by the bridge is **consumable, not qualified**: it is not
  SR-031 product acceptance, not Compiler product acceptance, and it does not
  change any AC state.
- The four 3GPP YAML documents are never committed or redistributed by this
  repository; the bridge copies them only inside a locally built, Git-ignored
  output directory.
