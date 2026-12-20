# LCSE 下一代结构运算中间件架构（NGM）

版本：0.1.0-draft。定位：从 V5.0 DEV-0.17 候选工程演进，不直接宣称 Production GA。

## 1. 产品定义

NGM 是面向开放域输入和异构工具生态的结构原生 AI 控制、运算编排与执行验证中间件。它把语义候选、统一元逻辑、完整结构运算、标准中间表示、规则协议、独立验证、授权执行和真实回读组成可审计闭环。

它不是单一规则引擎、提示词代理、知识图谱、P(S) 求解器或 LLM 包装器。P(S) 是核心身份要件的一类形式对象；结构运算还包含关系成立、具体运算语义、结构变换、结构演化、目标结构形成和结果对应。

## 2. 端到端架构

A. Ingress & Goal Anchoring
-> B. Semantic Candidate Plane (LLM / multimodal / domain adapters)
-> C. Evidence & Provenance Plane
-> D. Unified Meta-Logic Plane
   Reference / Scope / WellFormedness
   Identity / P(S) / Category Boundary
   Relation Validity / Operation Validity
   Change Validity / Target / Correspondence
   Evidence Status / Verification Obligations
-> E. Structural Computation Plane
   Structure Information / Nmind / ThinkGraph / Event
   Domain Rules / Constraints / Transformations / Evolution
-> F. SIR Compiler & Capability Planner
-> G. RuleProtocol & Governance Plane
-> H. Independent Checker / Proof Bundle
-> I. Authorization & Capability Issuer
-> J. Durable Execution Runtime / Backend Adapters
-> K. Readback / Postcondition / Structure Revalidation
-> L. Evidence Update / Event Evolution / Audit

D 层不是仅在 B/C 后运行一次。D 层语义规则以 contract 和 proof obligations 形式附着在 E/F/G/H/J/K 的每个关键边界；执行后的结构状态也必须重新受其约束。

## 3. 平面与信任边界

### 3.1 Semantic Candidate Plane
LLM、视觉/语音模型、检索和领域适配器只提供候选结构、候选关系、解释、查询建议、领域规则候选和操作计划候选。每项候选带模型/提示/来源版本、证据定位和未决项。模型输出永远是不可信输入，不能直接成为身份事实、规则、授权或执行结果。

### 3.2 Evidence & Provenance Plane
证据图保存 claim、evidence、source family、来源定位、时间、有效期、哈希、签名状态、派生关系、支持/反驳关系和冲突。哈希证明载荷一致性，不证明来源真实性。来源家族去重、证据撤销、过期和冲突重算是核心功能。

### 3.3 Unified Meta-Logic Plane
提供可版本化元逻辑契约、范围锚定、结构身份与 P(S)、范畴边界、关系成立、运算合法、变化合法、目标结构成立、输入输出对应、四值证据和验证义务。它约束完整结构运算，不替代具体领域算法。

### 3.4 Structural Computation Plane
定义 Structure、Relation、Operation、Transformation、Evolution、Nmind、ThinkGraph、Event。支持单结构与多结构运算、组合/分解、关系推演、路径分支、迭代、结果合并和反馈重算。每种操作均有类型、语义版本、前置条件、效果、后置条件、身份策略、证据要求、资源成本和失败语义。

### 3.5 Compiler Plane
SIR 是标准化结构运算 IR。编译器执行解析、规范化、类型检查、操作 DAG 构建、证明义务生成、后端能力匹配、优化和语义保持验证。任何优化必须有可验证的语义保持证明/检查结果或明确标注为启发式且不允许进入高保证等级执行。

### 3.6 RuleProtocol / Governance Plane
RuleProtocol 承载对一次操作/计划的规则引用、元逻辑上下文、结构身份、关系与操作契约、目标契约、SIR hash、证据快照、证明义务、授权请求、资源/环境边界、幂等、版本栅栏和审计关联。它不取代 SIR：SIR 是结构运算表示，RuleProtocol 是规则治理与执行协议。

### 3.7 Independent Verification Plane
checker 与生成器/求解器分离。必须能独立复算：类型与范围、证据图闭包、P(S) 有限证书、操作前后条件、SIR DAG、语义映射义务、协议绑定、授权范围、执行回读和目标结构契约。checker 失败、超时、未知或冲突均 fail-closed。

### 3.8 Execution & Readback Plane
执行服务只接受已验证计划和独立签发的 capability。使用持久化状态机、幂等键、租约、fencing epoch、乐观版本、Outbox/Saga、重试和崩溃恢复。执行回执不是事实；必须从目标系统独立回读并重新验证结构状态与后置条件。

## 4. 核心对象族

StructureRecord：结构对象及 scope/owner/tenant 元数据。IdentityContract：P_id、类型身份和实例连续性政策。TaskContract：P_task 与目标结构契约。ExecutionContract：P_exec、环境/权限/资源/风险约束。RelationRecord：有类型、有方向、有范围、有时间、有证据的关系。OperationDefinition：输入/输出类型、前置条件、效果、后置条件、身份变化策略、证据规则、资源模型和版本。EvidenceGraph：证据/主张/来源谱系与四值状态。Nmind：基本结构思维运算单元。ThinkGraph：Nmind 组合、依赖、分支、并行、合并、迭代和终止。Event：目标驱动的全过程动态状态管理。SIR：结构和运算语义 IR。RuleProtocol：治理/执行请求协议。ProofBundle：版本、输入快照、证明义务、证据、求解/检查器结果、SIR 和映射轨迹的可复核集合。Capability：独立授权签发，绑定主体、租户、动作、资源、范围、结构版本、SIR hash、协议 hash、幂等键、过期、nonce 和撤销状态。ExecutionReceipt / ReadbackSnapshot：区分执行回执与外部状态事实。

## 5. RuleProtocol → SIR 演进关系

RuleProtocol 当前是未来 SIR 的重要来源之一，但不是 SIR 的替代物。
- SIR：描述“计算什么、结构是什么、运算如何组合、语义与状态如何变化”。
- RuleProtocol：描述“本次操作受哪些规则约束、证据/证明是否满足、谁申请执行、执行边界与治理流程是什么”。
- ProofBundle：描述“为什么该候选在声明范围内通过检查，以及检查器如何复核”。
- Capability：描述“哪个主体被授权在何范围内执行哪项动作”。

协议只引用 SIR、结构契约、规则快照、证据快照和 proof bundle 的不可变摘要，不把所有语义重复塞进协议字段。转换必须有版本映射与一致性 checker。

## 6. 开放域处理策略

开放域不等于无边界本体全知。系统必须支持：未知类型/关系登记为候选扩展，不直接进入已验证类型系统；语义锚定和 scope 显式化；EAG-PS 候选生成与冻结 DSL 原子语言分离；证据来源和来源家族追踪；未知/冲突状态保留；反例驱动候选修订；局部、参数化和实例化证明；有界搜索、资源预算和超时状态；增量结构更新和依赖影响分析；未知语义可由插件/领域包扩展，但扩展需版本、类型、规则权限和兼容性验证。

开放域系统的正确性目标是“在明确范围内给出可复核结论；范围外明确报告未知/未支持”，而不是“对所有现实对象总能给出唯一答案”。

## 7. 生产化非功能要求

身份认证、租户隔离、RBAC/ABAC、最小权限和密钥轮换；Postgres RLS 与只读角色真实数据库测试；durable queue、outbox、幂等、租约、fencing 和多节点故障演练；外部副作用 Saga/补偿与无法补偿时的人工恢复；独立 readback、漂移检测和结果重新验证；追加式审计、签名/可信时间和来源验证；API/Schema/DSL/SIR/RuleProtocol 版本兼容；OpenTelemetry、指标、日志、追踪和 SLO；威胁建模、提示注入隔离、供应链与依赖扫描；压测、混沌测试、备份恢复、灾备、部署/回滚手册。

## 8. 研发门槛

NGM 不以“模块已创建”作为完成标准。每一层都要有：规范、实现、单元/属性/差分/契约/集成/安全测试、独立 checker、部署环境、真实后端测试、观测与运维证据。任何生产就绪声明必须在目标部署环境上完成 G0—G7 及安全、性能、灾备和业务验收。当前 DEV-0.17 仅作为候选基线，保留其已实现资产并补齐缺口。

## 6.1 局域结构、证明扩展与还原分支治理

NGM 将开放域局域计算建模为带有 universe、anchor、target contract、semantic/rule version、evidence snapshot、precision 和 assumptions 的 LocalScope。所有结果显式绑定 scope digest；未知、冲突、不可判定、不适用、非法和资源不足分别呈现，不允许压缩成 FALSE 或成功。

局域证明通过 dependency/evidence/assumption refs 绑定其适用条件。新对象只扩大论域，不自动扩大旧证明覆盖范围；规则/语义改变、关键依赖改变、假设改变或依赖证据撤销时，证明失效。参数化证明也必须进行新实例检查。

还原分支选择是一个显式 fail-closed guard：暂时性局域本体、非判定性、悖论冲突、多结构同步四个专项分支各自具备独立触发条件和失效边界。非判定性分支只限制 M3 的全集补集穷尽效力，不关闭 M3 的核心要件/范畴异化检查；M1、M2 全程生效。静态/动态与时态/非时态由两个正交枚举表示。

具体参考契约见 `01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_LOCALITY_AND_REDUCTION_BRANCHES.md` 和 `src/lcse_nextgen/locality.py`。这些守卫不等于自动完成七步还原或证明现实本体论命题。
