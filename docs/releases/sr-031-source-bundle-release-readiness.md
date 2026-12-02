# SR-031 Source Bundle 发布就绪资料（供 Owner 签认与发布授权使用）

> 状态：**PROPOSED / NOT_RELEASED / SOURCE_SNAPSHOT_SIGN_OFF_PENDING / RELEASE_NOT_AUTHORIZED**。
> 本文是发布授权前的**证据与检查清单**，不是发布声明；它不创建 tag、Release 或再分发任何 3GPP YAML。
> 依据：SR-031（`ca-agent-next/docs/SR/SR-031-3GPP公共Schema-only-Publisher.md`）、EC01 3GPP 设计、ca-skills `scripts/sr031_bundle.py` / `verify_sr031_source_bundle.py`、Source Lock `contracts/sr-031/openapi-source-bundle-lock.json`。

## 1. 要发布的确定性内容

| 项 | 值 |
|---|---|
| Bundle identity | `urn:connectionagent:openamsm:openapi-3gpp:dc83ccbf5be54dcc7112dd43ba95ea6fa5975550:postsmcontexts-requestbody-jsondata` |
| OpenAMSM repository / commit | `https://github.com/odango-chan/env-openamsm` @ `dc83ccbf5be54dcc7112dd43ba95ea6fa5975550` |
| Locked Source Root | `upstream/openamsm/lib/sbi/support/r19-20260402-openapitools-7.20.0/` |
| Selected surface | TS 29.502 `POST /sm-contexts` → `PostSmContexts.requestBody` → `multipart/related` → `jsonData` → `#/components/schemas/SmContextCreateData` |
| Published documents (byte-identical) | `standard/TS29502_Nsmf_PDUSession.yaml` (203425 B, blob `3572be03…`)、`standard/TS29510_Nnrf_NFManagement.yaml` (204917 B, blob `59d115ee…`)、`standard/TS29518_Namf_Communication.yaml` (171163 B, blob `b695453d…`)、`standard/TS29571_CommonData.yaml` (248010 B, blob `e09e9bb4…`) |
| Reachable closure | 4 files / 102 Schema Components / 154 `$ref` edges（49 跨文件） |
| Content-ID slots | `n1SmMsg→binaryDataN1SmMessage`、`n2SmInfo→binaryDataN2SmInformation`、`n2SmInfoExt1→binaryDataN2SmInformationExt1` |
| Manifest placement | `source-bundle.lock.json` + `handoff.json` 位于 bundle 根；YAML 树 `openapi-source/` 内不得含 manifest/lock |
| Archive name | `ca-openapi-3gpp-sr031-dc83ccbf5be5.zip`（确定性 zip，固定元数据/排序） |
| Digest policy | 无 per-file digest / package hash / signature；定位与完整性由 Git commit/blob + direct byte compare 负责 |

## 2. 发布前必须满足的条件（当前均未全部满足）

| # | 条件 | 当前状态 | 证据/命令 |
|---|---|---|---|
| 1 | OpenAMSM Owner 签认 source snapshot（commit + 四文件 blob/字节数 + 选定 surface） | **PENDING_EXTERNAL**（`lock.status=PROPOSED_PENDING_SOURCE_SIGN_OFF`） | `python -B scripts/verify_sr031_source_bundle.py --json` 的 `sourceSignOff=PENDING_EXTERNAL` |
| 2 | 锁定 Source Lock / handoff wire 格式（独立评审） | 提案 `0alpha1`，未冻结 | `contracts/sr-031/openapi-source-bundle-lock.schema.json` |
| 3 | 从 pinned checkout 执行 audited byte-compare 并留档 | **NOT_RUN in hosted CI**（私有仓）；需在持 checkout 的机器执行并归档 | `--source-root <pinned checkout> --build --out … --archive` |
| 4 | 再分发/许可决策（3GPP YAML 是否随 Release 分发、以何种方式） | 未决策；仓库不提交原始 YAML | 本文 §1 与 §4 |
| 5 | 发布授权（单独授权 tag/Release） | **未授权** | release gate 红：`SOURCE_SNAPSHOT_SIGN_OFF_EVIDENCE_MISSING` / `LOCK_STATUS_NOT_RELEASE_READY` / `BUNDLE_ARTIFACT_NOT_PROVIDED` |
| 6 | 签名/来源证明流程（GitHub Release assets + SHA256SUMS 由哪里生成） | 未定义（不得引入 per-file digest；建议仅发布 archive 级校验和，除非授权方另有要求） | 待授权方决定 |

## 2.1 受保护发布流水线（已入仓，fail-closed）与运营配置项

`.github/workflows/sr-031-source-bundle-release.yml`：

- 触发：`sr-031-*` tag push 或 `workflow_dispatch`（`dry_run` 默认 true、`confirm_release` 默认 false）；工作流本身不创建 tag；
- 恒跑结构 gate（无需私有源）；私有源不可用时 audited byte-compare / bundle 构建明确 **NOT_RUN**；
- 发布前必须同时满足三项守卫：
  1. secret `CA_OPENAMSM_READ_TOKEN` 可用（获取 pinned `env-openamsm@dc83ccbf` 做 audited byte-compare）；
  2. `verify_sr031_source_bundle.py --release` 通过（源锁 `RELEASE_READY`，即 Owner 已签认）；
  3. 仓库变量 `SR031_RELEASE_APPROVED = "true"`（显式发布 + 3GPP YAML 再分发授权，由总控设置）；
- release gate 步骤在私有源可用时把已构建、已 byte-compare 的 `dist/ca-openapi-3gpp-sr031` 与 pinned source root 一并传给 `--release`（否则 `BUNDLE_ARTIFACT_NOT_PROVIDED` 恒成立，gate 永不可通过——见 §2.2）；
- 资产级 `SHA256SUMS` 仅覆盖 archive；bundle 内仍无 per-file digest。

**授权时需要设置的运营项（当前均未设置）**：

| 项 | 类型 | 设置者 | 作用 |
|---|---|---|---|
| `CA_OPENAMSM_READ_TOKEN` | repo secret | 总控/Owner | 拉取私有 OpenAMSM 源做 audited byte-compare |
| `SR031_RELEASE_APPROVED` | repo variable | 总控 | 显式发布 + YAML 再分发授权；未设置则发布步骤必然拒绝 |

**已实测的 fail-closed 行为（2026-12-01）**：

| 触发 | 结果 |
|---|---|
| `workflow_dispatch` dry_run=true / confirm_release=false | success（结构 gate 通过，私有源 NOT_RUN，未发布）— run 46641804812 |
| `workflow_dispatch` dry_run=false / confirm_release=true（模拟授权尝试） | **failure，按设计拒绝**：`##[error]refusing to publish: audited OpenAMSM source is NOT available (CA_OPENAMSM_READ_TOKEN missing)` — run 46641870878 |

### 2.2 发布后验证（Gate E 补齐；尚未执行）

2026-12-02 Gate E 审计发现：原 release gate 步骤从未向 `--release` 传入已构建 bundle，
`BUNDLE_ARTIFACT_NOT_PROVIDED` 恒成立，流水线在 Owner 签认 / token / 授权变量全部到位后
**仍然无法发布**；同时缺少发布后验证。已在本分支最小整改：

| 项 | 整改前 | 整改后 |
|---|---|---|
| release gate 可达性 | `--release` 永不通过（恒含 `BUNDLE_ARTIFACT_NOT_PROVIDED`） | 私有源可用时传入 `--verify-bundle dist/ca-openapi-3gpp-sr031 --source-root .openamsm/...`，仍须满足签认、私有源访问和发布授权 |
| release 资产 | `dist/*` 会把构建目录当资产上传（`gh release create` 不接受目录） | 只上传 `dist/*.zip` 与 `dist/SHA256SUMS` |
| 发布后验证 | 无 | 新增 `Verify the published release assets`：下载已发布资产、`sha256sum -c SHA256SUMS`、与本地确定性 archive 逐字节 `cmp`、资产数必须为 2 |
| main push 触发覆盖 | `docs/releases/sr-031-*.md` 仅在 PR 触发中 | push 触发同样包含该路径 |

整改**不放松任何门禁**：仍要求 `CA_OPENAMSM_READ_TOKEN`、源锁 `RELEASE_READY`、
`SR031_RELEASE_APPROVED=true` 同时成立；dry-run 仍不发布；结构回归由
`tests/test_sr031_release_workflow.py` 与新 release-gate 正例断言保护。

**发布后验证状态：NOT_RUN**（尚未有正式 Release）。该步骤只有真实发布时才会执行；
在发布前不得把它写成 PASS。

发布身份仍待整改。分支手动运行在 `dry_run=false`、`confirm_release=true` 且三个发布门禁均通过时，会把 `sr-031-dry-run` 传给 `gh release create`。当前命令未使用 `--verify-tag`，GitHub CLI 可能自动创建该 Tag。正式发布前应限制发布路径到正式 Tag ref，并要求远端 Tag 已存在。Source Lock 当前仍为 `PROPOSED_PENDING_SOURCE_SIGN_OFF`，签认为 `PENDING_EXTERNAL`。

## 3. 复现命令（在持有私有 OpenAMSM checkout 的机器上）

```bash
# 1) 结构 gate + 锁状态（hosted CI 等价）
python -B scripts/verify_sr031_source_bundle.py

# 2) 审计 byte-compare + 重建 lock（pinned checkout）
python -B scripts/verify_sr031_source_bundle.py \
  --source-root <path-to>/r19-20260402-openapitools-7.20.0 \
  --write-lock

# 3) 构建确定性 bundle + archive
python -B scripts/verify_sr031_source_bundle.py \
  --source-root <path-to>/r19-20260402-openapitools-7.20.0 \
  --build --out dist/ca-openapi-3gpp-sr031 --archive

# 4) 发布就绪 gate（在源快照签认 + 授权前必须保持失败）
python -B scripts/verify_sr031_source_bundle.py --release
# 期望：exit 1，含 SOURCE_SNAPSHOT_SIGN_OFF_EVIDENCE_MISSING /
#      LOCK_STATUS_NOT_RELEASE_READY / BUNDLE_ARTIFACT_NOT_PROVIDED
```

## 4. Owner 签认模板（待 Owner 回复）

| 项 | 需 Owner 确认 |
|---|---|
| OpenAMSM commit | `dc83ccbf5be54dcc7112dd43ba95ea6fa5975550` |
| 四文件 Git blob / 字节数 | 见 §1 表（逐项核对） |
| 选定 operation/surface | `PostSmContexts.requestBody / multipart-jsonData / #/components/schemas/SmContextCreateData` |
| 标准版本 | TS 29.502 19.5.0、TS 29.510 19.6.0、TS 29.518 19.x、TS 29.571 19.x（以 lock 记录为准） |
| 再分发许可 | 是否允许以 Release asset 形式分发原始 YAML；不允许时的交付方式 |
| 签认记录 | comment/签名位置与日期 |

签认完成后：lock `status` 才会从 `PROPOSED_PENDING_SOURCE_SIGN_OFF` 进入 `RELEASE_READY`（由授权流程更新，不得手改绕过 gate）。

## 5. 消费侧现状（供授权方评估价值与边界）

- Compiler `/2` 侧已可用**interim Schema-only `/2` bridge** 消费该 bundle（`scripts/sr031_schema_only_package.py`）；真实 3GPP bundle 本机端到端已 PASS（Compiler `TestRealSR031SchemaOnlyPackage`）。
- 正式 SR-031 dependency kind / wire 仍未冻结；bridge 不替代正式 Bundle 契约。
- 发布 Bundle 后，AC-013-07 的 07a/07b/07g 才具备正式输入；发布本身不会自动升级任何 AC，仍需 Compiler 正式消费与独立复评。

## 6. 明确不声称

- 不声称 SR-031 已发布或 AC-031 通过；
- 不声称 Compiler AC-013-07 解除 BLOCKED；
- 不发布 tag/Release、不再分发 3GPP YAML、不引入 per-file digest。
