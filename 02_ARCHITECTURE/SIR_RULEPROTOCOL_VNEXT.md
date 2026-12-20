# SIR 与 RuleProtocol 下一代边界规范（草案）

## 1. 两者不是同一个抽象对象

- SIR：结构语义和完整结构运算语义的中间表示，描述计算对象、结构关系、操作、变化、依赖、目标结构和后端语义。
- RuleProtocol：一次运算/执行请求的规则治理协议，描述适用规则、证据与证明引用、权限边界、主体、资源、执行约束和审计关联。
- ProofBundle：可复核地绑定输入快照、证据、证明义务、SIR、协议、checker 版本与结果。
- Capability：授权服务独立签发的执行权限凭据，不由 SIR、协议或 LLM 自身产生。

RuleProtocol 当前字段和约束可以成为未来 SIR 的重要来源之一，但不能因此将两者合并。SIR 的语义承载范围比执行协议广；RuleProtocol 的治理和授权语义不能被隐含进 SIR 操作节点。

## 2. SIR/2 候选顶层

以下仍是候选轮廓，不是冻结 schema：

~~~json
{
  "sir_version": "LCSE-SIR/2.0-draft",
  "sir_id": "sir:...",
  "status": "CANDIDATE",
  "ontology_theory_ref": {"version": "...", "digest": "..."},
  "computation_semantics_ref": {"version": "...", "digest": "..."},
  "meta_logic_contract": {"version": "...", "scope_ref": "...", "obligations": []},
  "goal": {"intent_ref": "...", "target_structure_contract_ref": "..."},
  "structures": [],
  "relations": [],
  "constraints": {"identity_refs": [], "task_refs": [], "environment_refs": []},
  "evidence_snapshot_ref": "...",
  "nmind_nodes": [],
  "think_graph": {"nodes": [], "edges": [], "merge_rules": [], "termination": {}},
  "event_ref": "...",
  "proof_obligations": [],
  "backend_requirements": [],
  "semantic_preservation": {"obligations": [], "error_model_ref": "..."},
  "resource_budget": {},
  "provenance": {},
  "version_manifest": {}
}
~~~

当前 `sir_v2.py` 已有候选类型与参考 validator，但尚未冻结为 SIR/0.2 正式规范；`schemas/sir-0.2-draft.schema.json` 仍为草案。不能把 0.2 draft 与 0.1 runtime schema 混用。

## 3. Nmind operation 节点

每个 Nmind 节点至少需要：nmind_id、语义版本、多输入结构引用及类型、具体领域操作引用及操作定义版本、meta_logic_context_ref、关系上下文和约束上下文、输入身份契约、P(S) 证书引用、前置条件、效果模型、后置条件、目标输出结构契约、一个或多个候选输出结构、身份变化策略（PRESERVE / TRANSFORM_CONTINUOUS / CREATE_NEW / SPLIT / MERGE）、证据快照、操作轨迹、资源预算、证明义务、验证结果和失败/未知/冲突状态。

不得用任意自由文本 operation name 代替有版本的 OperationDefinition。

## 4. ThinkGraph 组合语义

ThinkGraph 必须声明顺序依赖、分支、并行、迭代、合并规则和终止条件。不能从 DAG 无环这一项推断所有节点可并行或结果可合并。需要检查类型兼容、资源冲突、状态版本、关系依赖、证据快照和身份策略。

## 5. RuleProtocol/2 请求边界

RuleProtocol 至少绑定：protocol/version/id；主体、租户、任务、目标和 scope；适用规则位阶、RuleRecord 版本和授权来源；SIR digest 与 ProofBundle digest；结构版本、身份契约、证据快照；本次操作范围、允许/禁止动作；前置条件、后置条件和回读要求；资源、环境、风险、预算和期限；幂等键、nonce、版本栅栏；审批策略、授权状态引用；审计 correlation ID。

RuleProtocol 本身不等于 Permit。授权服务必须独立核验主体、策略、审批、资源、时间、撤销和请求摘要后签发 capability。

## 6. 语义保持义务

从上层语义到 SIR、从 SIR 到后端 IR、从后端 IR 到实际执行，每个映射都必须定义观察范围、保持的结构身份和关系、允许的状态变化、精度/近似误差、未支持语义、前后置条件、可复核映射证据和独立 checker。

无法证明严格保持时，必须明确标记近似语义及误差模型；高风险操作不允许使用未证明的近似映射。

## 7. 当前 SIR/0.2 证据绑定实现

- `SIRModuleV2` 的候选 validator 不再把普通 `evidence_index` 中的 `verification=VERIFIED` 当作信任根。
- 必须注入可信 `EvidenceGraph`，并同时匹配 graph ref、snapshot ref 与 snapshot digest。
- SIR 中出现的每个 evidence ref 都必须由 EvidenceGraph 对应的签名 VerificationReceipt 验证，且 scope、payload digest、来源、观测时间和有效期通过。
- 该机制只证明证据记录符合当前 verifier 的信任策略；它不证明来源内容在语义上真实，也不等于 SIR/0.2 schema、compiler 和 backend 已完整冻结。
- `compile_rule_protocol_request` 必须注入可信 RuleRegistry/SQLiteRuleStore resolver；只接受 `RuleResolutionStatus.ACCEPTED`，验证 RuleSnapshot 的规范 digest、scope context 和 selected_rule_ids，并从该快照派生 RuleProtocol 的 rule_refs 与 rule_snapshot_hash。调用方传入的 hash/ref 若与解析结果不一致，编译失败。
