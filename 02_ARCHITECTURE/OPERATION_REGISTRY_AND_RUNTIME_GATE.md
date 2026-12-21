# Signed Operation Registry and Structural Runtime Gate

状态：NGM 参考实现规范。不是生产授权服务，也不代表外部副作用已可执行。

## 1. 为什么操作定义必须注册

Nmind 中携带的 OperationContract 是待验证请求的一部分，不能由调用方自我声明为可信。StructuralRuntime 在进入领域提案前，必须通过注入的 OperationRegistry 或 SQLiteOperationStore，按 operation_id、semantic_version、scope_id 精确解析一个已签名、有效的 OperationDefinitionRecord。

运行时随后要求注册表返回的完整 OperationContract 与请求中的 OperationContract 逐字段相等。未注册版本、scope 不匹配、签名失效、定义过期或契约被调用方修改，均不得进入结构提案阶段。

## 2. 发布记录与凭证

OperationDefinitionRecord 绑定：
- 完整 OperationContract；
- issuer、role、approval_ref；
- source_ref、source_content_hash；
- created_at、effective_at、expires_at；
- 当前记录状态。

OperationPublicationReceipt 绑定 operation_id、semantic_version、definition_digest、issuer、role、approval_ref、PUBLISH action、签发/过期时间和 verifier_id。

同一 operation_id + semantic_version 不可覆写。新语义必须发布新版本。未来生效版本可提前发布，但在 effective_at 之前解析结果为 UNRESOLVED。

## 3. 运算代数声明与副作用约束

- 任一代数律声明（deterministic、commutative、associative、idempotent、invertible、monotone、parallel_safe）必须提供 proof_refs。
- parallel_safe 必须同时 deterministic；ThinkGraphPlanner 仍需检查读写 footprint 无冲突。
- IDEMPOTENT 副作用类别必须同时声明 idempotent law。
- 所有非 PURE 副作用必须声明 idempotency_scope 和 idempotency_key_ref。
- COMPENSATABLE 副作用必须提供 compensation_ref。
- OperationContract.reversible=true 必须提供 compensation_ref。
- NON_COMPENSATABLE 操作不得声明 parallel_safe。

这些字段是契约和证明引用，不是证明求值器本身。proof_refs 必须在未来接入可验证的形式证明注册表；仅有非空字符串不能证明代数律真实成立。

## 4. 持久化

SQLiteOperationStore 提供：
- operation_id + semantic_version 不可变主键；
- 事务写入；
- 原始定义和发布凭证摘要；
- append-only 发布事件 hash chain；
- 重启后解析和篡改检测；
- 对当前请求精确版本的解析，避免无关过期版本阻塞。

这是单节点参考存储。hash chain 未外部签名，不能抵抗拥有数据库写权限的管理员篡改，也不提供多实例一致性、WORM、备份恢复演练或 KMS/HSM。

## 5. 运行时边界

StructuralRuntime 的顺序为：
1. 校验请求结构和身份变更策略；
2. 解析已签名 OperationDefinition；
3. 精确比较请求 OperationContract 与注册版本；
4. 领域适配器提出结构候选；
5. 完整统一元逻辑检查；
6. 约束服务检查；
7. 证据服务检查；
8. 独立 checker 复核并要求结果一致；
9. 生成可审计结果摘要。

该运行时只生成和验证结构候选，不执行外部写操作。任何后续执行器都必须独立完成授权、幂等键、资源锁、事务/补偿、超时、撤销和执行后状态回读。

## 6. 尚未达到生产 GA 的事项

1. issuer/role/level 的授权 ACL、双人审批、撤销和紧急停用；
2. KMS/HSM、密钥轮换、吊销和审计签名；
3. 操作定义的 suspend/revoke 生命周期；
4. PostgreSQL/RLS、多实例一致性与 WORM 审计；
5. 对 proof_refs 的真实形式证明解析和验证；
6. 领域执行器、执行前授权和执行后状态回读；
7. 并发、故障注入、灾备、性能与安全渗透测试。
