# L0–L4 规则治理、发布凭证与层级冲突解析

状态：NGM 参考实现规范（非生产授权策略）。

## 1. 设计目标

规则系统必须把长期有效的规则定义、一次请求的 RuleProtocol、实际授权凭证分开：
- RuleRecord：规则内容、层级、适用 scope、来源、形式表达、版本、有效期和修改权限。
- RulePublicationReceipt：授权主体对某个不可变规则版本执行发布动作的签名凭证。
- RuleRegistry / RuleSnapshot：对给定 scope 与时间解析适用规则，并生成不可变快照摘要。
- RuleProtocol：引用 RuleSnapshot，不自行定义长期规则，也不自行签发执行 capability。

L0–L4 是规则治理层级，不是可信度分数。当前代码把 L0→L4 作为由高到低的权威顺序；最终产品发布前必须逐条对照原始规则文本冻结层级定义、修改权限和冲突语义。

## 2. RuleRecord 必须绑定的字段

- `rule_id`、`rule_level`、`name`、语义版本与不可变版本号；
- 精确 scope 键值（如 tenant/domain/task_type），禁止隐式通配；
- issuer、role、approval_ref；
- source_ref 与 source_content_hash；
- formal_expression_ref 与 formal_expression_hash；
- effective_at / expires_at；
- conflict_policy；
- modification_permissions；
- evidence_requirements；
- status。

同一 rule_id 的多个版本不得存在有效时间重叠。规则变更通过新版本和明确有效区间表达，不得覆盖历史记录。

## 3. 发布凭证与信任根

发布必须携带 RulePublicationReceipt，签名绑定：
- rule_id、rule_version、完整 rule_digest；
- issuer、role、approval_ref；
- action=PUBLISH；
- issued_at、expires_at、verifier_id。

注册时和解析时均须验证签名与时间窗。普通模型输出、文本中的“已批准”字段、规则自带状态或来源哈希均不构成发布授权。

当前 `HMACRuleAuthorityVerifier` 是参考签名器。它不提供生产身份认证、角色权限目录、KMS/HSM、PKI、密钥轮换、双人审批或撤销服务。生产必须接入外部 authority service，并明确哪些 issuer/role 可发布哪些层级规则。

## 4. 层级解析不变量

- 默认要求 L0、L1、L2 三个核心层级在 scope 内有有效规则；缺失任一层级，结果为 UNRESOLVED。
- L3/L4 可按 scope 细化，但不能以更低层级放宽或覆盖更高层级。
- lower rule 的 scope 必须至少与 higher rule 一样具体，并保持 higher scope 中所有键值一致。
- 每一条 lower→higher 规则对都必须由注入的 RuleRefinementChecker 给出 PASS，证明 lower rule 是 higher rule 的收紧/细化；没有 checker、UNKNOWN、FAIL 或 CONFLICT 均不得静默接受。
- 规则表达文本相似、优先级数字更高、创建时间更晚或来源更权威，都不能替代形式蕴含证明。
- 同层规则冲突必须由 RuleConflictChecker 判定；若无法判断，结果 UNRESOLVED。

## 5. 同层冲突策略

每条同层规则声明显式冲突策略；成对规则策略不一致时不自动猜测。

- DENY：冲突时拒绝本次规则解析。
- REQUIRE_HUMAN：进入人工审查。
- MOST_SPECIFIC：只有存在严格 scope 包含关系时才选择更具体规则；同等具体或不可比较则 UNRESOLVED。
- LATEST_AUTHORIZED：只按已签名发布凭证的 issued_at 决定；时间相同则 UNRESOLVED。

MOST_SPECIFIC / LATEST_AUTHORIZED 仅决定同层冲突选择，不允许它们绕过跨层级的 refinement proof。

## 6. 快照与持久化

RuleSnapshot 绑定：
- 解析时所有匹配规则及其版本；
- 对应 publication receipt digest；
- scope context；
- resolved_at；
- selected_rule_ids（同层冲突策略处理后的实际生效集合）；
- snapshot_digest，摘要同时覆盖规则版本、回执摘要、scope、解析时间和 selected_rule_ids。

RuleProtocol 编译器必须使用注入的 RuleRegistry/SQLiteRuleStore resolver 获取 ACCEPTED RuleResolution，并独立校验 RuleSnapshot digest 与 scope；rule_refs/hash 从快照派生，拒绝调用方自报值不一致。

`SQLiteRuleStore` 提供不可变版本写入、事务、发布事件 hash chain、重启后重建 Registry 和篡改检测。它是单机参考实现，hash chain 未签名，不等于 WORM、防管理员篡改、分布式一致性或 PostgreSQL/RLS。

## 7. 当前代码能力与明确缺口

当前实现：
- `src/lcse_nextgen/rules.py`：RuleRecord、L0–L4、发布 receipt、Registry、跨层级 refinement 和同层冲突策略。
- `src/lcse_nextgen/rule_store.py`：SQLite 不可变规则账本、receipt 保留、审计链与快照。
- `tests/nextgen/test_rules.py` 与 `test_rule_store.py`：签名、版本冲突、核心层级缺失、跨层级收紧、同层冲突、过期凭证和持久化篡改测试。

尚未完成：
1. 已有 `FiniteDomainRuleLogicChecker`：对 `finite-rule/1` 显式有限域进行穷举蕴含与冲突检查；仍缺完整 DSL/开放域逻辑、SMT/证明对象独立重放和表达式注册表持久化；
2. 对复杂规则表达的冲突、不可满足性和范围包含证明；
3. Rule suspend/revoke/replace 生命周期及紧急失效传播；
4. 生产 authority service、issuer/role/level ACL、双人审批和 KMS/HSM；
5. PostgreSQL/RLS、多实例并发、外部不可变审计和灾备。

因此，当前 RuleRegistry 只能在外部 checker 和 verifier 提供可信实现时给出范围内规则快照；它本身不证明规则内容在现实语义上正确，也不授予任何执行权限。
