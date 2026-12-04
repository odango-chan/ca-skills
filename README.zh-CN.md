# ConnectionAgent Skills

[English](README.md)

ConnectionAgent Skill Language（CA-SL）定义 Skill 如何声明输入、调用工具，以及验证业务目标是否达成。本仓库发布语言规范、编写指南和 Skill 示例。

## 当前版本

**CA-SL 1.6.0**（`connectionagent.io/v1.6.0`）是唯一的新编写语言。其源码记录见 [发布记录](docs/releases/ca-sl-1.6.0.md)；最终 tag/资产发布由 CI 负责，不由本仓库状态预先声明。

- 使用 [CA-SL 1.6.0 语言规范](docs/skill-language-spec.v1.6.0.zh-CN.md)、[作者机器 Profile](contracts/ca-sl-1.6.0/author-profile.json) 与[作者 Schema](contracts/ca-sl-1.6.0/schemas)。
- 通过[文档索引](docs/README.md)查找 Schema、诊断和历史资料。
- 历史 **CA-SL v1alpha5** 资料（[发布记录](docs/releases/ca-sl-v1alpha5.md)）仅作只读审计证据；不存在 v1alpha5 兼容、别名、转换、fallback 或双轨实现。

## 活跃的 CA-SL 1.6.0 Skill

| Skill | 生命周期 |
| --- | --- |
| [`establish-pdu-session-mas`](skills/establish-pdu-session-mas/SKILL.md) | Create — 通过 OpenAMSM SMF MAS Owner 事务完成策略优先的初始 PDU 会话建立。 |
| [`modify-pdu-session-mas`](skills/modify-pdu-session-mas/SKILL.md) | Modify — UE 请求的 QoS 修改，使用已发布 Provider NAS 5GSM Codec READ 解码。 |
| [`release-pdu-session-mas`](skills/release-pdu-session-mas/SKILL.md) | Release — UE 请求的 Scheme C 释放，包含 N1/N2 命令构建与确认。 |

三个 Skill 均为重新编写的 CA-SL 1.6.0 YAML-only 包；覆盖范围、归档位置与本地 Compiler 证据见 [docs/skills/mas-lifecycle-1.6.0.md](docs/skills/mas-lifecycle-1.6.0.md)。本地 Compiler Check/Build/Verify 证据**不是** Runtime、Owner、Provider、5GC E2E 或 Bundle 发布资格。

## 归档的 v1alpha5 Skill 源码

1.6.0 之前的 v1alpha5 Skill 源码及其语言相关文档已只读迁移至 [archive/v1alpha5/](archive/v1alpha5/README.md)，包括传统 5GC PDU 会话、OpenAMSM MAS PDU 会话、Modify、Release 示例，以及早期的 `skills/establish-pdu-session-mas` 包。它们不是活跃的编写路径。

## 本地验证

准备 Git、Make 和 Python 3.11，然后运行：

```sh
git clone https://github.com/odango-chan/ca-skills.git
cd ca-skills
make verify
```

该命令检查 Skill 包结构、本地引用、规范结构和 Wait／Ingress 注册表。

## 参与贡献

提交 Issue 或 PR 前，请参阅[贡献指南](CONTRIBUTING.md)中的问题报告、修改与验证流程。

## 许可证

仓库级许可证待定，详见[来源与许可证记录](docs/source-provenance.md)。
