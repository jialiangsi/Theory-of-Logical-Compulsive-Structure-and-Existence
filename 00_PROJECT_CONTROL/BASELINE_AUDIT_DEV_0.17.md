# LCSE Middleware V5.0 DEV-0.17 基线初审

状态：初审；不是完整代码审计或生产验收。

## 1. 原件完整性

- 文件：`LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0.zip`
- 归档条目：277
- 压缩后字节：18,362,924
- 解压后列示总字节：23,172,183
- SHA-256：`ed9a3dee59c8cb40c2f24c74d8f6786f1def3b236af067ea0deac9e0b436c60a`
- `unzip -t`：No errors detected

完整性检查只证明归档可读取，不证明代码正确或生产可用。

## 2. 已知架构组件（待逐文件核验）

资料中可见的组件包括 DSL 参考实现、P(S) 有限内核、SIR 校验器、Proof Bundle、RuleProtocol 验证、Durable Governance、Permit、Durable Execution、Fake Provider、Readback、Saga/补偿、Outbox、Offline Replay、API/适配层与测试脚本。

下一步必须对每项组件确认：
- 具体源码路径和公共 API；
- 依赖与持久化模型；
- 信任边界和失败模式；
- 测试覆盖和未覆盖情形；
- 与 V4.1 vendor 基线的隔离关系。

## 3. 资料中已披露的限制（逐项回到代码核实）

- 工程版本标签为 GA-BASELINE-CANDIDATE，不是 Production GA。
- PostgreSQL RLS/真实数据库角色与只读权限验收未完成。
- 一部分源字段只完成传输保全，领域语义仍为 OPAQUE/UNMAPPED 或待 Owner 签署。
- P(S)/SIR/checker 的通用证明能力有限，当前结果不得泛化到开放世界。
- Fake Provider、合成治理和本地执行验证不代表真实外部 Provider 或多节点生产环境。
- 分布式 fencing、完整事务/outbox 集成、完整路由矩阵、Shadow/Canary 准入仍需核实。

## 4. 审计计划

1. 解包并登记全部 277 条目与 MANIFEST 哈希。
2. 识别主包与 vendor/V4.1 的边界，确认依赖和覆盖关系。
3. 阅读 README、架构、部署、威胁模型、数据模型和版本说明。
4. 审阅 DSL/P(S)/SIR/Proof Bundle/RuleProtocol 核心实现。
5. 审阅 checker 的独立性，排除同源逻辑或共享错误。
6. 审阅 Permit、治理、签名、持久化和租户边界。
7. 审阅 Durable Execution、幂等、fencing、Saga、Outbox、Readback、恢复。
8. 审阅 API、适配器、错误模型和观测能力。
9. 安装依赖并复跑测试；记录实际环境和每个命令。
10. 形成缺陷分级、生产化差距和可执行修复计划。

## 5. 当前结论

DEV-0.17 是值得作为审计对象和组件来源的中间件候选基线，但目前证据不足以称为成熟生产产品。应继承其已形成的结构约束与受控执行工程资产，同时用真实代码和测试重新确认，不沿用未经复核的历史测试数字作为本轮验收结果。
