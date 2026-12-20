# DEV-0.17 与 NGM 的运行时集成边界审计

状态：静态代码审计；未建立可执行的生产桥接器。

## 1. 当前存在三套不同表示，不能混称为同一 SIR

| 表示 | 版本 | 载体 | 主要边界 |
|---|---|---|---|
| DEV-0.17 V5 SIR | `LCSE-SIR/1.0.0` | JSON dict | 单一目标结构、操作节点、依赖边、任务/环境约束、证据/证明引用和后端能力 |
| NGM runtime SIR | `LCSE-SIR/0.1.0` | `SIRModule` dataclass | 多结构快照、关系断言、P_ID/P_TASK/P_EXEC/领域约束、Nmind/ThinkGraph/Event、证明义务、后端要求和 readback contract |
| NGM SIR/0.2 | draft | JSON Schema / 设计文档 | anchor、precision、abstraction layer、AST/source map、evidence graph 等扩展字段；尚未由当前 runtime dataclass 实现 |

V5 SIR validator 只验证其自身 JSON 契约和给定上下文中的结构/证据/约束引用，不等于 NGM 完整结构运算语义验证。NGM SIR/0.1 和 V5 SIR/1.0 版本号不同、对象模型不同，不能直接互换。

## 2. RuleProtocol 也不是同一个协议对象

DEV-0.17 V5 RuleProtocol 的固定字段集合为：
`protocol_id, sir_hash, structure_ref, structure_version, identity_contract_ref, preconditions, postconditions, evidence_refs, proof_obligations, operation_scope`。

NGM RuleProtocol/2.0.0 则是完整请求治理对象，另含 rule snapshot、P_ID certificate、scope、P_ID/P_TASK/P_EXEC 划分、风险/权限/回退/审计策略、actor context、capability request、nonce、expiry 和 idempotency key。它仍然不是 Permit，也不签发 capability。

因此不能将 NGM RuleProtocol/2.0.0 JSON 直接送入 V5 conformance endpoint；也不能将 V5 的十字段协议补齐为 NGM 请求。任何字段补默认值、把 execution scope 推断为 action/resource scope、或将 P_EXEC 折叠进 environment constraints 的做法，都可能改变语义。

## 3. V5 运行时复用资产与禁止越界

可继承但必须保留其证据等级的资产：
- V5 DSL / 有限 P(S) / Proof Bundle 与独立重算框架；
- V4.1 只读适配器、14-route API 契约和租户隔离测试；
- SQLite synthetic durable workflow、lease/fencing、idempotency、Fake Provider、readback、Saga、Outbox 与离线回放设计。

不得当作生产能力：
- V5 API 中的 `validated_proof_bundles` 是进程内字典，不能作为多实例、重启可恢复的生产授权状态；
- DEV-0.17 的 Provider 是 Fake Provider，治理使用 synthetic trust material；
- 当前本地 durable execution / governance 不是 PostgreSQL 多节点经验验证；
- V5 的 `VERIFIED_COMMITTED_SIMULATED` 不能映射成真实业务的 `VERIFIED_COMMITTED`。

## 4. 集成准入规则

在桥接器实现前，先冻结版本化转换契约，并对每个字段标注：
1. source field / target field；
2. 转换函数及前置条件；
3. 信息是否丢失、是否引入默认值；
4. identity / relation / constraint / evidence / operation / target semantics 的保持义务；
5. 独立 checker 与反例测试；
6. 不支持语义的 fail-closed 行为。

只有当所有必需语义均被精确表示、转换证书通过独立 checker、ProofBundle 绑定同一输入快照，且 V5 外部授权服务重新核验权限时，才允许进入受控执行。任何无法表达的语义都必须拒绝转换，而不是降级后继续执行。

## 5. 结论

当前 NGM 与 DEV-0.17 是并行演进、边界明确的两代实现资产。正确路径不是立即把 NGM SIR“塞入”V5 API，而是先完成版本化语义映射和不可丢失性证明，再把 V5 当作一个受限 legacy backend。生产集成仍未完成。
