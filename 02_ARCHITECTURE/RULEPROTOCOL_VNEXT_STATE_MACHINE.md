# RuleProtocol 下一代协议边界与状态机（设计草案）

## 1. 协议角色

RuleProtocol 是请求治理与执行编排协议，不是 SIR，也不是授权凭据。它承载一次具体任务请求的规则快照、目标结构版本、SIR 引用、约束/证据/证明引用、风险/重试/冲突/回退策略、actor context、capability request、nonce、expiry 和 idempotency key。

AI/LLM 不得签发 capability。授权服务必须独立于语义候选生成与形式化求值服务，发放短时、最小权限、资源范围/动作白名单/目标版本绑定且可撤销的授权。

## 2. 请求关键字段

- protocol_id / protocol_version / request_id / task_id；
- rule_refs / rule_snapshot_hash；
- target_structure_ref / structure_version / identity_contract_ref / p_id_certificate_ref；
- sir_ref / sir_hash；
- operation_type / task_goal / semantic_scope / execution_scope；
- required_structure / required_schema；
- core_constraints / formal_constraints；
- preconditions / postconditions；
- evidence_policy / evidence_snapshot_ref；
- process_steps；
- permission_policy / risk_policy；
- retry_policy / conflict_policy / fallback_policy；
- output_contract / audit_policy；
- actor_context / capability_request；
- nonce / issued_at / expires_at / idempotency_key。

## 3. 状态机

DRAFT → VALIDATING → (REJECTED | NEEDS_EVIDENCE | NEEDS_HUMAN | VALIDATED)
VALIDATED → AUTH_PENDING → (DENIED | AUTHORIZED)
AUTHORIZED → EXECUTION_PENDING → EXECUTING → (EXECUTION_FAILED | EXECUTED_UNVERIFIED | EXECUTION_OUTCOME_UNKNOWN)
EXECUTION_OUTCOME_UNKNOWN → RECONCILIATION_PENDING → (EXECUTION_FAILED | EXECUTED_UNVERIFIED | MANUAL_RECOVERY)
EXECUTED_UNVERIFIED → READBACK_PENDING → (VERIFIED_COMMITTED | VERIFICATION_FAILED)
VERIFICATION_FAILED → COMPENSATION_PENDING → (COMPENSATED | MANUAL_RECOVERY)

核心不变量：
- VALIDATED ≠ AUTHORIZED；
- AUTHORIZED ≠ EXECUTED；
- EXECUTED_UNVERIFIED ≠ VERIFIED_COMMITTED；
- 只有真实 readback、postconditions、P_id/P_task/P_exec 复核和提交条件全部通过，才允许 VERIFIED_COMMITTED；
- REJECTED、DENIED、NEEDS_EVIDENCE、NEEDS_HUMAN 不得进入写执行器；
- 超时和重复请求必须检查 nonce、expiry、idempotency key 和目标版本；
- `EXECUTION_OUTCOME_UNKNOWN` 表示请求可能已产生外部副作用但调用方未取得确定结果；它不是失败，也不是可重试状态；
- 未知结果只能进入 `RECONCILIATION_PENDING`，并以外部 Provider 的可验证正/负观察证据消歧；不得仅凭本地异常或超时推断“未执行”；
- 正向消歧进入 `EXECUTED_UNVERIFIED`，仍必须经过独立 readback；有证据证明未执行才可进入 `EXECUTION_FAILED`；无法消歧则进入人工恢复；
- 状态版本与 `expected_version` 可用于拒绝过期调用，但内存检查不是数据库原子 CAS，生产实现仍须在持久化事务中执行 `UPDATE ... WHERE version = expected_version` 并检查影响行数。

## 4. SIR 对齐

RuleProtocol 必须引用 SIR 的 hash、scope、target structure/version、identity contract、P_id certificate、preconditions、postconditions 和 evidence snapshot。任一引用不匹配返回 PROTOCOL_SIR_MISMATCH。

RuleProtocol 可引用规则表达、操作策略和执行约束，但不能代替 SIR 表达结构语义和完整结构运算。

## 5. 生产化要求

持久化状态机、乐观锁/版本栅栏、幂等键唯一约束、nonce 重放保护、capability 签发/撤销、审批、审计链、Outbox、Saga/补偿、外部执行结果回读、故障恢复、人工恢复工作台和状态迁移审计。当前文档只定义协议方向，尚非生产可用协议实现。
