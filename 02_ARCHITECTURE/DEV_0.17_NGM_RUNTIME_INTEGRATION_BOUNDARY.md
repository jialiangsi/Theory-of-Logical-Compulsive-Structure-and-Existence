# DEV-0.17 与 NGM 的运行时集成边界审计

状态：受限的 NGM SIR/0.1 → V5 SIR/1.0.0 兼容桥已实现；桥接测试使用归档内 V5 DEV-0.17 validator 快照。尚未接入完整 V5 API、Proof Bundle、PostgreSQL 生产服务或真实 Provider。

## 1. 三套表示仍然不同，不能混称为同一 SIR

| 表示 | 版本 | 载体 | 主要边界 |
|---|---|---|---|
| DEV-0.17 V5 SIR | LCSE-SIR/1.0.0 | JSON dict | 单一目标结构、操作节点、依赖边、任务/环境约束、证据/证明引用和后端能力 |
| NGM runtime SIR | LCSE-SIR/0.1.0 | SIRModule dataclass | 多结构快照、关系断言、P_ID/P_TASK/P_EXEC/领域约束、Nmind/ThinkGraph/Event、证明义务、后端要求和 readback contract |
| NGM SIR/0.2 | draft | JSON Schema / 设计文档 | anchor、precision、abstraction layer、AST/source map、evidence graph 等扩展字段；尚未由当前 runtime dataclass 实现 |

V5 SIR validator 只验证自身 JSON 契约和给定上下文中的结构/证据/约束引用，不等于 NGM 完整结构运算语义验证。NGM SIR/0.1 与 V5 SIR/1.0 不能直接互换。

## 2. RuleProtocol 仍是两种不同协议对象

DEV-0.17 V5 RuleProtocol 固定十字段：protocol_id、sir_hash、structure_ref、structure_version、identity_contract_ref、preconditions、postconditions、evidence_refs、proof_obligations、operation_scope。

NGM RuleProtocol/2.0.0 是完整请求治理对象，另含 rule snapshot、P_ID certificate、scope、P_ID/P_TASK/P_EXEC 划分、风险/权限/回退/审计策略、actor context、capability request、nonce、expiry 和 idempotency key。它不是 Permit，也不签发 capability。

当前 bridge 不把 NGM RuleProtocol JSON 直接送入 V5。它先完整验证 NGM SIR、NGM RuleProtocol 和二者 hash alignment，再基于明确的 action/resource/constraint bucket 映射构造新的 V5 十字段协议，并重新绑定 V5 SIR hash。原 NGM protocol hash 被作为 opaque metadata 保留。V5 protocol conformance 仍然不授予授权或执行权。

## 3. 已实现的受限桥接契约

src/lcse_nextgen/v5_bridge.py 提供 bridge_ngm_to_v5；默认使用 src/lcse_nextgen/compat/v5_0_17_sir.py 中固定的 V5 DEV-0.17 SIR/RuleProtocol validator 快照。该兼容快照来自用户提供的 V5.0 DEV-0.17 ZIP，原文件 SHA-256 为 c235cc73ccd2e9452c95b7c005c7ad8435130c92db48735aaca6f57b440780da；归档 SHA-256 为 ed9a3dee59c8cb40c2f24c74d8f6786f1def3b236af067ea0deac9e0b436c60a。

当前只允许：
- 一个目标结构身份，单输入/单输出的连续操作；
- PRESERVE / TRANSFORM_CONTINUOUS 身份策略；
- 显式 action_map、resource_scope_map、constraint_bucket_map；
- 显式 evidence_index 与 constraint_verdicts；
- 每个约束必须明确映射到 task 或 environment bucket；
- 一个精确匹配 target/version/identity 的 readback contract；
- 所有 NGM proof obligations、操作前置/后置检查均 PASS；
- V5 原始 validator 再次验证 SIR 与 RuleProtocol。

明确拒绝：
- 多结构目标、关系断言/关系生态语义；
- split/merge 或身份改变操作；
- 缺失 action/resource/constraint 映射；
- 未验证、未知、冲突或缺失的证据/约束；
- 缺失或歧义 readback contract。

Events、schema snapshots、source refs、NGM protocol hash、operation law/side-effect metadata 会作为 opaque metadata 写入 V5 expected_observation，不宣称被 V5 解释或执行。桥接 artifact 的 semantic_equivalence_claim 固定为 false，authorization=NOT_GRANTED，execution=NOT_STARTED。该桥接是受限兼容层，不是完整双向语义等价证明。

## 4. V5 资产复用与禁止越界

可继承但必须保留其证据等级的资产：
- V5 DSL / 有限 P(S) / Proof Bundle 与独立重算框架；
- V4.1 只读适配器、14-route API 契约和租户隔离测试；
- SQLite synthetic durable workflow、lease/fencing、idempotency、Fake Provider、readback、Saga、Outbox 与离线回放设计。

不得当作生产能力：
- V5 API 中的 validated_proof_bundles 是进程内字典，不能作为多实例、重启可恢复的生产授权状态；
- DEV-0.17 Provider 是 Fake Provider，治理使用 synthetic trust material；
- 当前本地 durable execution / governance 不是 PostgreSQL 多节点经验验证；
- V5 的 VERIFIED_COMMITTED_SIMULATED 不能映射成真实业务的 VERIFIED_COMMITTED；
- 受限 V5 bridge 通过不能替代 V5 Proof Bundle 的独立重算、真实授权、生产读回或多节点一致性测试。

## 5. 后续集成准入

1. 对 bridge 的每个字段维护版本化 mapping ledger 和拒绝条件；
2. 在 V5 实际 API 运行时内执行 bridge，再运行 V5 Proof Bundle build/check 的独立重算；
3. 对 bridge output 与 source NGM module 做 differential/property tests，覆盖所有不支持语义；
4. 只有 V5 Proof Bundle、V5 auth/permit、PG RLS、lease/fencing、provider readback、outbox/saga、审计与恢复全部通过，才进入受控 Shadow/Canary；
5. 未映射语义永远 fail-closed，不能填默认值或丢弃后继续。

## 6. 结论

NGM 与 DEV-0.17 仍是两代不同实现资产。现在已经有一个明确拒绝不可表示语义的受限单结构兼容桥；它不是完整生产集成，也不宣称 SIR/0.1 与 V5 SIR/1.0.0 的全语义等价。正确路径是逐步扩大有证明的可映射子集，并始终保留 V5 作为受限 legacy backend 的边界。
