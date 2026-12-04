# Repository documentation / 仓库文档

## Language / 语言

- [CA-SL 1.6.0 current specification](skill-language-spec.md) · 当前 1.6.0 单版本作者语言入口
- [CA-SL 1.6.0 release record](releases/ca-sl-1.6.0.md) · 机器契约、Golden、发布及资格边界
- [Historical v1alpha5 release record](releases/ca-sl-v1alpha5.md) · 仅只读历史证据
- [IngressCatalog v1alpha1](design/integration-ingress-operation-contract-vnext.zh-CN.md) · 入站事件与配对响应契约
- [Ingress diagnostics](design/ingress-diagnostic-registry-v1alpha1.md) · 诊断注册表及 [JSON](design/ingress-diagnostic-registry-v1alpha1.json)
- [Schema Closure Digest v1](design/schema-closure-digest-v1.md) · Ingress Schema 摘要算法
- [Specification editorial guidelines](design/ca-sl-editorial-guidelines.md) · 规范编辑准则

## Authoring / 编写

- Authoring guide · [English](authoring.md) / [中文](authoring.zh-CN.md)
- Package structure · [Layout](project-layout.md), [authoring model](authoring-model.md) and [Schema ownership](schema-ownership.md)
- [Active CA-SL 1.6.0 PDU Session lifecycle Skills](skills/mas-lifecycle-1.6.0.md) · Create / Modify / Release re-authored source, archive location and local Compiler evidence
- [Historical v1alpha5 PDU Session sources](../archive/v1alpha5/README.md) · 只读旧语言样本，非 1.6.0 合规源码
- [MAS Modify / Release source mapping](mas-lifecycle-source-mapping.md) · pinned OES steps, callable identities and candidate Schemas
- [MAS Modify / Release Owner contract](mas-lifecycle-owner-contract.md) · mutation outcomes, receipts, Evidence and Scope
- [MAS Modify / Release acceptance matrix](mas-lifecycle-acceptance-matrix.md) · static regression coverage and unrun runtime cases

## Repository layout / 目录

| Path | Contents |
| --- | --- |
| [`archive/v1alpha5/`](../archive/v1alpha5/README.md) | Read-only v1alpha5 Skill sources and language-specific docs (moved by issue #104) |
| [`skills/`](../skills/README.md) | Active CA-SL 1.6.0 lifecycle packages and the legacy conventional package |
| [`contracts/ca-sl-1.6.0/`](../contracts/ca-sl-1.6.0/author-profile.json) | 1.6.0 author profile, author schemas and the CANDIDATE host-context fixture |
| [`lib/`](../lib/README.md) | Imported legacy ToolCatalog snapshot |
| [`language/`](../language/README.md) and [`spec/`](../spec) | Historical semantic-token registries |
| [`scripts/`](../scripts) and [`tests/`](../tests) | Source and document verification |
| [`artifacts/acceptance/`](../artifacts/acceptance) | Dated acceptance records and their harnesses |

## Historical material / 历史资料

- [Design and review archive](archive/README.md) · 早期设计、评审和迁移材料
- [Legacy 5GC source baseline](current-5gc-skill-baseline.md) and [integration notes](skills/establish-pdu-session-integration.md)
- [Legacy Python Script contract](script-contract.md)
- File-transfer behavior contracts · [Business resource identity](business-resource-identity.md) and [network policy identity](network-policy-identity.md)
