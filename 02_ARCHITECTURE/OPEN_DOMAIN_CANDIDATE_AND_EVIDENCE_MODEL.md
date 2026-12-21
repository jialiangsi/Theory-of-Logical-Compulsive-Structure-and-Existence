# 开放域候选接纳与证据谱系模型（NGM 参考实现）

## 1. 信任边界

模型、检索、解析器和外部适配器产生的结构/关系/操作候选一律是 PROPOSED_UNVERIFIED。候选不能凭自带 status、模型置信度或重复生成次数升级为事实、规则或授权。

候选要先通过格式/类型/范围检查，再由统一元逻辑和领域规则检查，最后结合有来源谱系的证据状态进行范围内判定。VALIDATED_WITHIN_SCOPE 仅表示在明确 scope 和当前证据快照下通过，不表示全局真理或开放域完备。

## 2. 证据图与四值状态

ClaimRecord 绑定 subject、predicate、object、scope 和语义版本。EvidenceRecord 绑定 claim、支持/反驳极性、source_ref、source_family、scope、观测时间、有效期、载荷摘要、来源验证状态和溯源引用。

EvidenceGraph：
- 不把 `verification=VERIFIED` 单字段当作充分条件；
- 必须验证 receipt 对 evidence_id、claim_id、polarity、payload_digest、source_ref、source_family、scope、observed_at、valid_until、provenance_refs 的绑定；
- 检查 scope、载荷摘要、来源验证状态、时间有效性和撤销状态；
- 按 source_family 去重镜像/转载，避免重复网页被误算为独立来源；
- 分别保留支持和反驳，输出 TRUE/FALSE/UNKNOWN/CONFLICT；
- 不把 payload hash 当作来源真实性证明；真实性由外部连接器/PKI/可信来源验证器提供。

T/F/U/C 是证据层状态。对象层逻辑成立/不成立仍须绑定固定定义、范围、语义和证明条件。UNKNOWN/CONFLICT 不等于对象具有某种“第三种身份”，也不能被压成 FALSE 或 TRUE。

## 3. 候选状态机

PROPOSED_UNVERIFIED → WELL_FORMED → VALIDATED_WITHIN_SCOPE

旁路状态：
- UNRESOLVED：缺少形式或证据条件；
- EVIDENCE_CONFLICT：支持与反驳并存；
- REJECTED：形式失败或证据反驳。

候选状态不构成永久事实。每次准入都绑定 scope、claim、candidate subject、evidence refs、formal-check receipt 与 evidence-assessment receipt。收据过期后必须重新检查；撤销或新反证可使旧准入失效。

## 4. OpenDomainPipeline

`OpenDomainPipeline` 将候选生成、证据提供和形式校验拆成三个适配器：
- `CandidateGenerator`：生成结构/关系候选，不赋予事实地位；
- `EvidenceProvider`：收集有来源谱系的证据及其验证收据；
- `FormalCandidateChecker`：对候选的结构形式、范围和约束给出独立签名检查收据。

Pipeline 先检查 scope/claim/source refs，再把证据写入 `SQLiteEvidenceStore`，候选写入 `SQLiteCandidateStore`，执行形式校验和四值证据评估。仅当正式校验收据可信、证据评估收据可信、source refs 完整且四值结果为 TRUE 时，候选才可标记为 VALIDATED_WITHIN_SCOPE。Pipeline 本身不执行候选动作，也不把生成文本当作事实。

## 5. 持久化与撤销

- `SQLiteEvidenceStore` 提供 claim/evidence/receipt 不可覆盖写入、稳定快照摘要、签名撤销 tombstone 与事件 hash chain。
- EvidenceVerifier 与独立 EvidenceRevocationVerifier 分离，避免来源验证密钥自动获得撤销权。
- `SQLiteCandidateStore` 提供版本化候选记录、CAS 状态转换、保留 formal/evidence 收据和 hash-chain 审计。
- `is_admissible` 在每次使用时重新检查 formal receipt、assessment receipt、scope、claim、evidence refs 和有效期。
- `EvidenceGraph.verify_record` 为 SIR/0.2 提供单条证据 attestation 检查；SIR/0.2 还必须绑定 graph ref、snapshot ref 与 snapshot digest。

## 6. 仍未完成的生产边界

HMAC verifier 只是参考实现；生产需 KMS/HSM/PKI、真实来源认证、可信时间、密钥轮换和撤销传播。SQLite hash chain 未签名且不等于 WORM；生产需 PostgreSQL/RLS、跨节点一致性和不可变审计。当前没有实际 LLM/检索 Provider 适配、来源家族可信评分、规则驱动证据策略服务或生产级候选复核工作台。
