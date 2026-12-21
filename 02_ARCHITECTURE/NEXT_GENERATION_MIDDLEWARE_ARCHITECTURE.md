# LCSE 下一代结构运算中间件架构（NGM）

版本：0.2.0-research。定位：从 V5.0 DEV-0.17 候选工程演进，不直接宣称 Production GA。

## 1. 产品定义

NGM 是面向开放域输入和异构工具生态的结构原生 AI 控制、运算编排与执行验证中间件。它把语义候选、统一元逻辑、完整结构运算、标准中间表示、规则治理、独立验证、授权执行和真实回读组成可审计闭环。

它不是单一规则引擎、提示词代理、知识图谱、P(S) 求解器或 LLM 包装器。P(S) 是核心身份/结构要件的一类形式对象；结构运算还包含关系成立、具体运算语义、结构变换、结构演化、目标结构形成和结果对应。

## 2. 端到端架构

A. Ingress & Goal Anchoring
→ B. Semantic Candidate Plane (LLM / multimodal / domain adapters)
→ C. Evidence & Provenance Plane
→ D. Unified Meta-Logic Plane
→ E. Structural Computation Plane
→ F. SIR Compiler & Capability Planner
→ G. Rule Registry / RuleProtocol Governance
→ H. Independent Checker / Proof Bundle
→ I. Authorization & Capability Issuer
→ J. Durable Execution Runtime / Backend Adapters
→ K. Readback / Postcondition / Structure Revalidation
→ L. Evidence Update / Event Evolution / Audit

D 层不是仅在 B/C 后运行一次。统一元逻辑以 contract/proof obligations 约束完整结构运算，并在编译、规则解析、授权、执行和回读边界再次校验。

## 3. 信任平面

### 3.1 Semantic Candidate Plane
LLM、视觉/语音模型、检索和领域适配器只提供候选结构、候选关系、解释、查询建议、领域规则候选和操作计划候选。每项候选带模型/提示/来源版本、证据定位和未决项。模型输出永远是不可信输入，不能直接成为身份事实、规则、授权或执行结果。

### 3.2 Evidence & Provenance Plane
证据图保存 claim、evidence、source family、来源定位、时间、有效期、哈希、签名状态、派生关系、支持/反驳关系和冲突。哈希证明载荷一致性，不证明来源真实性。来源家族去重、证据撤销、过期和冲突重算是核心功能。

### 3.3 Unified Meta-Logic Plane
提供可版本化元逻辑契约、范围锚定、结构身份与 P(S)、范畴边界、关系成立、运算合法、变化合法、目标结构成立、输入输出对应、四值证据和验证义务。它约束完整结构运算，不替代具体领域算法。

### 3.4 Structural Computation Plane
定义 Structure、Relation、Operation、Transformation、Evolution、Nmind、ThinkGraph、Event。支持单结构与多结构运算、组合/分解、关系推演、路径分支、迭代、结果合并和反馈重算。每种操作均有类型、语义版本、前置条件、效果、后置条件、身份策略、证据要求、资源成本和失败语义。StructuralRuntime 在候选提案前要求签名 OperationRegistry 精确解析操作版本并进行双 checker；ThinkGraphPlanner 对 DAG 生成 proof-gated 执行计划，检查并行 footprint、资源预算、成本、merge refs 和终止契约。当前两者均不执行外部副作用。

### 3.5 Compiler Plane
SIR 是标准化结构运算 IR。编译器目标为解析、规范化、类型检查、操作 DAG 构建、证明义务生成、后端能力匹配、优化和语义保持验证。当前 SIR/0.1 与 SIR/0.2 仍分版本治理；完整 DSL→SIR/0.2→backend IR 五层 pass 尚未完成。

### 3.6 Rule Registry / Governance Plane
RuleRegistry 管理 L0–L4 规则记录、authority receipt、scope、版本、有效期、修改权限、证据要求和冲突策略。低层级规则不能覆盖高层级规则；任何低层级收紧都必须由独立 refinement checker 证明。FiniteDomainRuleLogicChecker 可对 `finite-rule/1` 显式有限域穷举蕴含与冲突，SQLiteRuleExpressionStore 提供不可变表达式持久化；该证明不外推到开放域。RuleProtocol 编译器必须从可信 RuleRegistry/SQLiteRuleStore resolver 取得 ACCEPTED RuleResolution，校验 RuleSnapshot digest/scope/selected IDs 后派生 rule_refs 与 snapshot hash。RuleProtocol 负责一次请求的治理和生命周期，不替代规则注册表或 SIR。

### 3.7 Plan Context / Resource Governance
PlanContextRegistry 管理签名的 ResourceBudget、TerminationSnapshot、merge policy refs 与 operation cost catalog；SQLitePlanContextStore 提供单机持久化和审计 hash chain。Planner 将预算/终止快照和逐节点成本绑定到 plan digest。当前 max_runtime_ms 尚待执行器落实，merge/termination 形式语义证明器未完成。

### 3.8 Independent Verification Plane
checker 与生成器/求解器分离。必须能独立复算：类型与范围、证据图闭包、P(S) 有限证书、操作前后条件、SIR DAG、规则蕴含/冲突、协议绑定、授权范围、执行回读和目标结构契约。checker 失败、超时、未知或冲突均 fail-closed。

### 3.9 Execution & Readback Plane
执行服务只接受已验证计划和独立签发的 capability。使用持久化状态机、幂等键、租约、fencing epoch、乐观版本、Outbox/Saga、重试和崩溃恢复。执行回执不是事实；必须从目标系统独立回读并重新验证结构状态与后置条件。

## 4. 核心对象族

StructureRecord、IdentityContract、TaskContract、ExecutionContract、RelationRecord、OperationDefinition、EvidenceGraph、Nmind、ThinkGraph、Event、SIR、RuleRecord/RuleSnapshot、RuleProtocol、ProofBundle、Capability、ExecutionReceipt、ReadbackSnapshot。

## 5. 信任和执行分层

- SIR 描述“计算什么、结构是什么、运算如何组合、语义与状态如何变化”。
- RuleRegistry 管理长期规则定义、版本和适用层级。
- RuleProtocol 描述“一次请求受哪些规则约束、证据/证明是否满足、谁申请执行以及执行生命周期”。
- ProofBundle 描述“为什么该候选在声明范围内通过检查，以及独立 checker 如何复核”。
- Capability 描述“哪个主体被授权在何范围内执行哪项动作”。

协议只引用 SIR、结构契约、规则快照、证据快照和 proof bundle 的不可变摘要，不把所有语义重复塞进协议字段。

## 6. 开放域处理策略

开放域不等于无边界本体全知。系统必须支持未知类型/关系候选登记、scope 显式化、EAG-PS 候选生成与冻结 DSL 原子语言分离、来源家族追踪、UNKNOWN/CONFLICT 保留、反例驱动候选修订、局部/参数化证明、有界搜索与资源预算、增量结构更新和依赖影响分析。扩展需版本、类型、规则权限和兼容性验证。

开放域正确性目标是“在明确范围内给出可复核结论；范围外明确报告未知/未支持”，而不是对所有现实对象总能给出唯一答案。

## 7. 生产化非功能要求

身份认证、租户隔离、RBAC/ABAC、最小权限和密钥轮换；Postgres RLS 与只读角色真实数据库测试；durable queue、outbox、幂等、租约、fencing 和多节点故障演练；外部副作用 Saga/补偿与无法补偿时的人工恢复；独立 readback、漂移检测和结果重新验证；追加式审计、签名/可信时间和来源验证；API/Schema/DSL/SIR/RuleProtocol 版本兼容；OpenTelemetry、指标、日志、追踪和 SLO；威胁建模、提示注入隔离、供应链与依赖扫描；压测、混沌测试、备份恢复、灾备、部署/回滚手册。

## 8. 研发门槛

NGM 不以“模块已创建”作为完成标准。每一层都要有规范、实现、单元/属性/差分/契约/集成/安全测试、独立 checker、部署环境、真实后端测试、观测与运维证据。任何生产就绪声明必须在目标部署环境上完成 G0—G7 及安全、性能、灾备和业务验收。

## 9. 局域结构、证明扩展与还原分支治理

NGM 将开放域局域计算建模为带有 universe、anchor、target contract、semantic/rule version、evidence snapshot、precision 和 assumptions 的 LocalScope。所有结果显式绑定 scope digest；未知、冲突、不可判定、不适用、非法和资源不足分别呈现，不允许压缩成 FALSE 或成功。

局域证明通过 dependency/evidence/assumption refs 绑定其适用条件。新对象只扩大论域，不自动扩大旧证明覆盖范围；规则/语义改变、关键依赖改变、假设改变或依赖证据撤销时，证明失效。参数化证明也必须进行新实例检查。

还原分支选择是显式 fail-closed guard：暂时性局域本体、非判定性、悖论冲突、多结构同步四个专项分支各自具备独立触发条件和失效边界。非判定性分支只限制 M3 的全集补集穷尽效力，不关闭 M3 的核心要件/范畴异化检查；M1、M2 全程生效。静态/动态与时态/非时态由两个正交枚举表示。

具体参考契约见 `01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_LOCALITY_AND_REDUCTION_BRANCHES.md`、`src/lcse_nextgen/locality.py` 和 `src/lcse_nextgen/locality_store.py`。`SQLiteLocalScopeStore` 提供局域 scope 的版本化/CAS 扩展、proof lineage 和 proof-impact 审计；proof metadata 默认未验证。它是单机参考持久化，不等于生产分布式证明注册表。闭合状态显式区分 CLOSED_DETERMINATE、CLOSED_WITH_UNKNOWN、CLOSED_WITH_CONFLICT、CLOSED_RESOURCE_LIMIT、CLOSED_UNDECIDABLE、NOT_CLOSED_INVALID 和 NOT_APPLICABLE。证据快照改变时，新 scope 下依赖旧快照的 proof 必须重新验证；对象域扩展必须有对应 universe snapshot delta；任何无法分类的 scope 改变 fail-closed。这些守卫不等于自动完成七步还原或证明现实本体论命题。
