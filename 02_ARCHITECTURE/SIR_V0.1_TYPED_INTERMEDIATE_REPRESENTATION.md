
> **Superseded:** This V0.1 note is retained as historical design history. The current typed SIR model is V0.2 in [SIR_V0.2_TYPED_STRUCTURAL_IR.md](SIR_V0.2_TYPED_STRUCTURAL_IR.md), which expands the representation to complete structural computation, explicit anchors, precision, abstraction layers, atom ASTs and source maps.

# LCSE-SIR/0.1 — 类型化结构运算中间表示规范草案

## 1. 定位

SIR 是结构语义和完整结构运算计划的类型化、版本化、可验证中间表示。它不是自由文本计划，不是 RuleProtocol JSON 的别名，也不是可直接执行的脚本。

SIR 必须能表达完整运算，而不只是输入结构还原：
- 结构对象、指称、scope、版本和五要素信息；
- P_id、P_task、P_exec 及领域约束；
- 关系类型、端点、方向、成立条件和证据；
- Nmind 运算节点、领域规则、前后置条件、效果和错误模型；
- ThinkGraph 依赖 DAG、分支、合并、迭代和终止；
- Event 目标、状态、证据快照和结果结构；
- 证明义务、独立 checker、后端能力和资源预算；
- 每个形式约束绑定 DSL 规范化 AST、AST hash、schema ref/hash、语义版本和源表达式引用；操作前后置条件及领域规则必须引用 SIR 约束表。
- 输出目标结构契约、真实回读契约、输入输出对应和来源谱系。

## 2. 顶层结构

SIRModule:
- sir_id / sir_version / semantic_version；
- module_scope；
- structure_table；
- relation_table；
- constraint_table（分别标注 P_ID/P_TASK/P_EXEC/DOMAIN/RELATION/RESOURCE）；
- think_graph；
- event_contracts；
- evidence_snapshot_ref；
- proof_obligations；
- backend_requirements；
- readback_contracts；
- source_provenance；
- canonical_hash。

所有引用必须解析到同一模块或明确的外部版本化引用；不允许裸文本路径作为结构身份。DSL 约束通过 normalize/typecheck 后才能 lowering；SIR validator 重算 AST hash，后端/独立 checker 还须按 schema hash 解析对应 schema 快照重新 typecheck。

## 3. 核心语义

### 3.1 Structure
结构必须具有稳定指称、类型、scope、版本、identity_contract_ref 和 StructuralInformation 五要素。未知字段应保留 UNKNOWN，不得填充模型猜测值。

### 3.2 Constraint
P_ID、P_TASK、P_EXEC 是不同约束空间：
- P_ID：对象身份不变量及允许的身份变化；
- P_TASK：目标结构与任务必须条件；
- P_EXEC：当前操作和执行环境约束。
SIR 中必须保留各自的引用、语义版本和证明义务，不能压平为一个 constraints 数组。

### 3.3 Operation
每个操作必须定义输入/输出类型、范围、领域规则、前置条件、效果、后置条件、身份策略、错误模型、资源成本、副作用类别和代数性质声明。未证明的交换性、结合性、幂等性、可逆性、并行安全性不作假设。

### 3.4 ThinkGraph
依赖边、控制边和数据流边应区分。DAG 必须无环；每个节点必须有资源预算、终止条件和失败恢复策略。并行调度须通过读写集、副作用和代数性质检查。

### 3.5 Evidence / Proof
证据引用必须绑定不可变快照、来源、哈希、验证状态和时间有效性。证明义务必须声明检查器、适用范围和结果状态。UNKNOWN/CONFLICT 必须原样保留。

### 3.6 Backend / Readback
后端能力必须声明支持的结构类型、操作原语、资源限制、确定性/副作用、回读能力和语义差异。ReadbackContract 必须说明从真实系统观察什么、如何映射到结构状态、版本如何对齐。

## 4. 编译流程

自然语言/领域 DSL（候选）
→ Parse / Normalize
→ Type Check
→ Unified Meta-Logic Validation
→ SIR Lowering
→ SIR Structural Validation
→ Optimization（仅允许已证明语义保持的重写）
→ Backend Capability Match
→ RuleProtocol Request Generation
→ Protocol/SIR Alignment Check
→ Formal Certificate Check
→ 独立授权服务
→ 受控执行
→ Readback / Postcondition / Identity / Target Revalidation。

编译器不能把模型候选直接降级成可执行指令。任何 lowering/optimization 都应保留 source map、规则版本、证明义务和语义保持证书。

## 5. 与 RuleProtocol 的关系

SIR 表达“是什么结构、执行什么结构运算、为何合法、预期形成什么结构”。RuleProtocol 表达“这次请求如何治理、谁请求、何时有效、允许申请哪些动作、如何幂等和审计”。

RuleProtocol 必须引用 SIR hash、scope、target structure/version、identity contract、P_id certificate、pre/postconditions、evidence snapshot。协议不能覆盖或降低 SIR 的约束和证明义务。SIR 本身不包含可执行 capability。

## 6. 当前状态

这是规范草案。当前 NGM 已有类型化 SIR、DSL 约束 lowering、AST/schema hash 绑定、canonical hash、RuleProtocol 编译、后端能力匹配及字段级语义保持证书；仍缺少 schema 快照注册/解析、独立 conformance checker、完整 DSL→SIR 操作 lowering、数学语义保持证明和生产级验证。不可把当前 Nmind dataclass 直接宣称为完整 SIR。
