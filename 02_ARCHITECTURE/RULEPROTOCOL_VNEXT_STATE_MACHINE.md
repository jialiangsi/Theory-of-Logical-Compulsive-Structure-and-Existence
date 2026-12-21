# RuleProtocol 下一代协议边界与状态机（工程参考实现）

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

## 4. 不变量与签名回执

- VALIDATED ≠ AUTHORIZED；AUTHORIZED ≠ EXECUTED；EXECUTED_UNVERIFIED ≠ VERIFIED_COMMITTED。
- 只有真实 readback、postconditions、P_id/P_task/P_exec 复核和提交条件全部通过，才允许 VERIFIED_COMMITTED。
- REJECTED、DENIED、NEEDS_EVIDENCE、NEEDS_HUMAN 不得进入写执行器。
- 超时和重复请求必须检查 nonce、expiry、idempotency key 和目标版本。
- `EXECUTION_OUTCOME_UNKNOWN` 表示请求可能已产生外部副作用但调用方未取得确定结果；它不是失败，也不是可重试状态。未知结果只能进入 `RECONCILIATION_PENDING`，并以外部 Provider 的可验证正/负观察证据消歧；不得仅凭本地异常或超时推断“未执行”。

当前状态机实现对关键边界增加独立签名回执：
- **AuthorizationReceipt** 绑定 protocol_id、request_hash、sir_hash、idempotency_key、actor、decision、capability refs 与有效期；缺失、伪造、过期或请求不匹配时不得进入 AUTHORIZED/DENIED。
- **ExecutionReceipt** 绑定请求摘要、执行引用、provider/provider_request_id、STARTED/SUCCESS/FAILED/UNKNOWN 结果和时间；未知结果不得直接重试。
- **ReadbackReceipt** 绑定执行引用、readback contract、目标结构、观测版本/状态摘要与 MATCH/MISMATCH；只有 MATCH 才可 VERIFIED_COMMITTED，MISMATCH 进入 VERIFICATION_FAILED。
- **CompensationReceipt** 绑定原执行引用、补偿引用、provider 和 SUCCESS/FAILED；补偿成功才能 COMPENSATED，补偿失败后才能进入 MANUAL_RECOVERY。
- 回执验证器均通过接口注入。HMAC 版本只作参考/测试实现，不等于生产 KMS/HSM、PKI 或外部 Provider 原生签名。

## 5. 持久化参考实现

`SQLiteProtocolStore` 以 BEGIN IMMEDIATE 事务执行状态变更、expected-version CAS、nonce/idempotency 唯一约束，并将每次状态变化写入 hash-chain transition event。签名回执正文随对应事件归档；审计链验证会重新验证 receipt 签名并核对生命周期头部与事件摘要。读取当前 lifecycle 前也会先检查完整审计链。

这仍是单机 SQLite 参考后端。hash chain 未签名，不等于 WORM、防管理员篡改、PostgreSQL RLS、多节点一致性或生产灾备。

## 6. 生产化要求

生产环境还需真实授权服务、capability 签发/撤销、KMS/HSM、PKI、可信时间、Provider 原生回执、PostgreSQL/RLS、分布式幂等、lease/fencing、Outbox、Saga/补偿、外部执行结果回读、故障恢复、人工恢复工作台、审计留存/WORM、监控与安全验收。
