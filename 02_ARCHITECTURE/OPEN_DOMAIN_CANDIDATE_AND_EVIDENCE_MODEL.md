# 开放域候选接纳与证据谱系模型（NGM 参考实现）

## 1. 信任边界

模型、检索、解析器和外部适配器产生的结构/关系/操作候选一律是 PROPOSED_UNVERIFIED。候选不能凭自带 status、模型置信度或重复生成次数升级为事实、规则或授权。

候选要先通过格式/类型/范围检查，再由统一元逻辑和领域规则检查，最后结合有来源谱系的证据状态进行范围内判定。VALIDATED_WITHIN_SCOPE 仅表示在明确 scope 和当前证据快照下通过，不表示全局真理或开放域完备。

## 2. 证据图

ClaimRecord 绑定 subject、predicate、object、scope 和语义版本。EvidenceRecord 绑定 claim、支持/反驳极性、source_ref、source_family、scope、观测时间、有效期、载荷摘要、来源验证状态和溯源引用。

EvidenceGraph:
- 验证 scope、来源验证状态、载荷摘要和时间有效性；
- 排除未验证、撤销、过期、未来时间、损坏或跨 scope 的证据；
- 按 source_family 去重镜像/转载，避免重复网页被误算为独立来源；
- 分别保留支持和反驳，输出 TRUE/FALSE/UNKNOWN/CONFLICT；
- 不把 payload hash 当作来源真实性证明；真实性由连接器/签名/可信来源验证器提供。

## 3. 四值证据与结构判定

T/F/U/C 是证据层状态。对象层逻辑成立/不成立仍须绑定固定定义、范围、语义和证明条件。UNKNOWN/CONFLICT 不等于对象具有某种“第三种身份”，也不能被压成 FALSE 或 TRUE。

## 4. 候选状态机

PROPOSED_UNVERIFIED → WELL_FORMED → VALIDATED_WITHIN_SCOPE

旁路状态：
- UNRESOLVED：缺少形式或证据条件；
- EVIDENCE_CONFLICT：支持与反驳并存；
- REJECTED：形式失败或证据反驳。

新增证据可以使 VALIDATED_WITHIN_SCOPE 重新进入 UNRESOLVED/EVIDENCE_CONFLICT；冲突解除后可以重新评估。REJECTED 不会因新证据自动复活，必须有显式重新登记/复核流程。

## 5. 当前实现边界

src/lcse_nextgen/evidence.py 与 candidates.py 是内存态参考模型，没有持久化、签名验证器、可信时间服务、证据撤销总线、隐私访问控制或生产级来源信誉体系。生产实现必须把来源验证委托给可信连接器/PKI，并将每次评估绑定不可变证据快照、规则版本和审计记录。

## Verification receipt 与持久化边界（NGM 当前实现）

- `EvidenceVerification.VERIFIED` 只是记录字段，不能单独构成可信事实。EvidenceGraph 只有在 receipt 与 evidence_id、claim_id、polarity、payload_digest、source_ref、source_family、scope、observed_at、valid_until、provenance_refs 全部绑定，且注入的 EvidenceVerifier 验签通过后，才把证据纳入四值聚合。
- `HMACEvidenceVerifier` 是参考实现；密钥必须由外部 KMS/HSM 或可信验证服务托管。不能把测试 HMAC key 或本地进程作为生产信任根。
- `SQLiteEvidenceStore` 提供 claim/evidence/receipt 不可覆盖写入、revocation 追加记录、稳定快照摘要及 hash-chain 审计。篡改检测会校验 canonical JSON、记录摘要、事件连续性和事件与数据表的绑定。
- 该 SQLite 存储是单机参考实现；hash chain 未签名且不等于 WORM。生产仍需 PostgreSQL/RLS、外部签名/不可变审计、密钥轮换、跨节点一致性及灾备验证。

## OpenDomainPipeline 参考编排

`OpenDomainPipeline` 将生成、证据提供、形式校验拆成独立适配器，并通过 `SQLiteEvidenceStore` 与 `SQLiteCandidateStore` 完成可恢复的持久化工作流。候选只会在 formal checker receipt 验证通过、evidence receipts 验签通过、scope/claim/source_refs 一致且四值结果为 TRUE 时标记为 `VALIDATED_WITHIN_SCOPE`。该状态仍受短期 assessment receipt 和 formal receipt 到期约束；调用方必须通过 `is_admissible` 复核当前有效性。该 Pipeline 不执行任何候选动作，也不把生成文本当作事实。候选状态由独立 formal-check receipt 与 evidence-assessment receipt 共同约束；收据过期后 `is_admissible` 返回 false，Pipeline 可重新签发/评估，而不是沿用过期状态。撤销使用独立 revocation verifier，不与证据来源验证密钥混用。

## 候选级证据隔离

同一 claim 可以同时有多个候选解释。不能把同一 claim 的所有证据聚合后再拿去评估每个候选，否则一个候选的支持证据可能污染另一个候选，或把其他候选的反证误计入当前候选。当前实现要求 EvidenceAssessment 绑定 subject_ref，并按候选自己的 evidence_ids 构造签名快照；CandidateStore 在准入时校验 subject_ref、claim、scope 和来源引用集合。候选证据相互隔离，但原始 claim 证据仍保留在同一 EvidenceStore 供审计。
