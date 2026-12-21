# LCSE-SIR/0.2.0 — 类型化完整结构运算中间表示

状态：研究规范草案；不是已冻结的行业标准或生产协议。

## 1. 目标

SIR 不是 RuleProtocol 的别名，也不是单纯的结构还原记录。它表达从锚定、身份、关系、约束、推理、投影、变换、演化、组合到验证的完整结构运算。

## 2. 顶层字段

SIRModule 包含：
- sir_id / sir_version / semantic_version / scope_id；
- abstraction_layer：INTENT、COGNITION、SCHEDULING、COMPUTE_PRIMITIVE、HARDWARE_PRIMITIVE；
- precision：EXISTENCE、FUNCTIONAL、FULL_ATTRIBUTE；
- computation_precision：DEFAULT_BASIC、MAX_PRECISION、EFFICIENCY_PRIORITY、NUMERIC_PRECISION；
- anchor：reference、scope、context、版本和 E+/E-/E?/E! 证据桶；
- identity_constraint_refs / task_constraint_refs / environment_constraint_refs；
- atom_asts：规范化 DSL AST、AST hash、schema ref/hash 和语义版本；
- source_map：SIR 节点/约束到原始材料的可追溯映射；
- evidence_graph_ref / evidence_snapshot_ref；
- target_structure_ref / target_structure_version / identity_contract_ref；
- structures / relations / constraints / think_graph / events；
- proof_obligations / backend_requirements / readback_contracts / source_refs。

## 3. 约束空间

P_ID、P_TASK、P_EXEC 必须分别建索引，且与约束表按 ID 精确一致。约束 AST 必须规范化并绑定 schema hash；SIR validator 重算 AST hash。独立 conformance checker 必须从不可变 schema registry 解析 schema hash 并重新 typecheck。

## 4. 完整结构运算与元逻辑

每个 Nmind 节点必须独立通过统一元逻辑验证；SIR validator 不得只检查 ThinkGraph 无环。M1/M2 在每个操作上适用；M3 的非判断性/单结构分支必须有显式协议切换和 scope 锚定。

OperationCategory 覆盖 IDENTIFY、REDUCE、RELATE、CONSTRAIN、INFER、TRANSFORM、EVOLVE、COMPOSE、VERIFY、LIFECYCLE、PROJECT、EXECUTE。ΠΩ 投影要求主/独立 checker 一致。

## 5. 身份、关系和目标

StructureRef 正交记录 STATIC/DYNAMIC 与 NON_TEMPORAL/TEMPORAL_BOUND。身份状态区分 LOCKED、BROKEN、RESTORED_EQUIVALENT、NEW_ISOMORPHIC。时间绑定结构破坏后不得恢复原身份。

RelationAssertion 使用类型注册表；关系有效性须有关系专属参数、端点、scope 和证据。关系不是 P(S)。

TargetStructureContract 显式锁定四个要素：意图、必须条件、方法路径、结果契约。缺失或未锁定时不得进入 admissible。

## 6. 编译与 RuleProtocol

编译路径：语义候选/DSL → 规范化与类型检查 → 统一元逻辑验证 → SIR → 后端能力匹配 → RuleProtocol 请求 → 独立授权 → 受控执行 → readback → 后置条件与身份复核 → 提交。

当前 compile_sir_to_protocol 只完成 SIR 到治理请求的字段保持和后端能力匹配；其 certificate 是结构字段对齐记录，不是完整数学语义保持证明，也不签发 capability。

## 7. 开放域边界

锚点、scope、精度和语义版本必须显式。有限 P(S) 仅在有限可定义语言中可认证。LLM/启发式候选默认不完备；未知、冲突、未锚定和超预算必须显式返回，不得强判。

## 8. 当前实现状态

NGM 研究内核已具备：有限 EAG-PS、四值证据图、候选生命周期、类型化 SIR、DSL AST/schema hash 绑定、RuleProtocol 状态机、后端能力匹配、ΠΩ 主/独立 checker 投影。另已新增 `sir_lowering.py` 的相邻层 transformation contract validator，要求 total structure/relation/constraint/operation/event maps、P_ID/P_TASK/P_EXEC 分类保持、anchor/evidence/readback contract 不漂移、source map、PASS proof obligations 和注入式独立 preservation verifier。仍缺少 schema registry、五层真实 lowering passes、可检查语义保持证明、完整语义候选前端、SIR 所有操作族的 lowering、数据库持久化状态机、真实 provider 执行/回读、分布式 fencing 和生产级安全验收。
