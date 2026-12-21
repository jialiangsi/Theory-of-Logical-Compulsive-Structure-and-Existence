# NGM：V2.0 中间件与第4—7部分新理论的统一架构基线

版本：0.2.0-draft  
状态：研究内核架构基线；不是 Production GA。

## 1. 资料位阶与工程继承

本架构将以下材料放入同一依赖链，而不是互相替代：

1. 《逻辑结构运算体系核心本质解构》1）—3）及形式理论之前的基础定义：结构信息、目标 P(S)、元逻辑规则、完整计算规则、编译体系、运行体系、硬件执行体系和兼容过渡体系。
2. 《逻辑结构运算体系核心本质解构》修订整合版第4）—7）部分：P(S) 存在性、最小性、唯一性及四项性质之间的逻辑关系。它们补强 P(S) 数学边界，不会把完整结构运算缩减成 P(S) 求解。
3. 《逻辑迫使性结构还原体系》：提供统一底层元逻辑规则和结构识别/锚定/还原方法。其规则贯穿全部结构运算阶段。
4. 《LCSE 逻辑迫使性 AI 中间件流程机制与工程实现设计 V2.0》：七层系统架构、12个核心软件模块、15步总体执行算法、10步 P(S) 候选还原算法、8步结构约束运算流程、RuleProtocol、安全、存储和验收要求。
5. 《LCSE 前八次阶段性本质解构与统一计算理论、语言及内核规范 V0.9》及 V5.0 DEV-0.17 工程：DSL、EAG-PS、四值证据、候选综合、证书、独立 checker 和兼容资产。

本轮取得的两份 PDF 是 DEV-0.17 ZIP 内 `vendor/v4_1_0/reference_sources/` 的随包参考原件，不应误记为 Library 根目录中独立上传的文件。其 SHA-256 已登记在 SOURCE_REGISTER。

## 2. 统一底层元逻辑的全链路约束

统一底层元逻辑不是一次性输入过滤器，也不只是 P(S) 提取算法。它在每个阶段都检查适用边界和逻辑成立条件：

- Reference / Scope / WellFormedness：对象指称、锚点、语义域、逻辑层级、边界和良构性；
- Identity / CoreRequirements / CategoryBoundary：身份契约、P_id、核心必要条件、范畴边界和类别异化；
- RelationValidity：关系类型、端点、方向、上下文、时间和成立条件；
- OperationValidity：领域操作语义、输入输出类型、前后置条件、代数律、读写集和副作用；
- ChangeValidity：结构属性/状态变化、转换、分化、合并、新结构形成、身份连续性和时间绑定；
- TargetRequirements / Correspondence：目标结构四要件、输出条件、输入—运算—输出对应；
- EvidenceStatus / Verification：证据、假设、证明义务、独立 checker、真实执行与回读事实的分离。

同一套规则必须约束结构识别、关系建立、运算、投影、变换、演化、组合、调度、编译、执行、回读和生命周期。新证据、冲突、关系失效、目标变更或验证失败可触发回溯、重算和结构重构；所有回溯都必须重新核对 scope 和版本。

内核的 M1/M2/M3 检查必须在每个 Nmind 运算节点上执行，而不能只存在于结构还原入口。CLASSICAL_BIVALENT 要求 M1、M2、M3 身份检查及 M3 补集穷尽检查全部通过。NON_JUDGMENTAL_SINGLE_STRUCTURE 仅可在显式切换、同一 operation scope 锚定、target_identity_only=true、requires_complement_exhaustiveness=false 时启用；M1、M2 与 M3 核心身份检查仍必须通过。概率单结构与悖论特殊模式在专用概率语义/悖论拓扑协议实现前 fail-closed，不允许仅凭枚举值绕过经典校验。代码将 M3 拆为 `m3_identity_check` 与 `m3_complement_exhaustiveness`；旧字段 `m3_excluded_middle` 仅作为身份检查的兼容别名。局域分支通过 `bind_reduction_branch_meta_logic` 重新计算分支准入后绑定到 Nmind，避免只在 locality 注释层切换而运行时仍按另一套逻辑执行。

## 3. 与 V2.0 七层架构的统一映射

V2.0 的七层主架构继续保留，横向加入证据/来源、规则治理、审计、资源预算和可观测性。

| V2.0 层 | NGM 工程映射 | 当前状态与边界 |
|---|---|---|
| ① 输入接入与任务管理 | API/Agent adapters、request anchor、task/event context | 核心上下文模型已有；生产 API 网关、认证租户和流式增量入口未全量验收 |
| ② 结构建模与 P(S) 管理 | StructureSnapshot、Nmind、P(S)/EAG-PS、LocalScope、EvidenceGraph | 研究内核已有；P(S) 仅有限冻结语言证书，语义候选仍需领域来源确认 |
| ③ 形式化规则控制 | RuleRegistry L0–L4、Constraint Engine、RuleProtocol、policy gates | 规则注册、有限域 checker、协议状态机已有；完整 DSL 证明器和生产 authority 未完成 |
| ④ 语义执行 | SemanticCandidate、CandidateGenerator、LLM/Agent adapters | 通过接口接入；模型输出始终是不可信候选，不具授权/执行能力 |
| ⑤ 多层验证与裁决 | 主 checker + IndependentStructuralChecker、EvidenceVerifier、candidate admission | 形式结构和证据门控已有；外部现实事实需要可信来源及人工/领域校验 |
| ⑥ 受控执行 | Tool Gateway、provider adapters、idempotency、Saga/compensation | 目前 NGM runtime 不执行外部副作用；RuleProtocol 记录授权/执行回执契约，未提供生产执行器 |
| ⑦ 执行后结构复核与审计 | readback contracts、signed receipts、SQLite audit reference stores | 参考状态机与存储已有；真实 Provider、独立 readback、PostgreSQL/WORM/KMS 未验收 |

横向基础设施：Rule governance、Evidence & Provenance、Audit、Resource/Termination Budget、Tenant Security、Observability。


## 3A. V2.0 的 15 步总体执行算法映射

V2.0 第十部分的总体流程实际列出 15 个步骤（不是 12 步）；12 是第九部分的核心软件模块数。NGM 应按以下步骤保留可追踪的 stage/event：

1. Input Gateway 接收请求并锚定任务；
2. Structure Extractor 识别目标结构；
3. Structure Manager 分类结构状态（不可识别/歧义/局域结构等）；
4. P(S) Manager 提出候选核心要件；
5. Constraint Engine 形式化候选并执行范围内检查；
6. Rule Registry 解析适用规则；
7. RuleProtocol Manager 生成协议；
8. 独立验证协议合法性；
9. Semantic Execution Adapter 处理语义任务；
10. Validator 执行多层验证；
11. Feedback Engine 有限重试，超限进入 NEEDS_REVIEW；
12. 独立执行控制器授权；
13. Tool Gateway 受控执行；
14. Post-validator 执行后结构复核；
15. Audit Engine 归档任务、结构、P(S)、协议、候选、验证、执行和复核证据。

NGM 的阶段状态必须可持久化、可恢复、可审计；模型输出仅为候选，不得越过第12步独立授权直接进入第13步。执行后复核不能由执行 Provider 自己的成功回执替代。

V2.0 的 P(S) 候选还原算法另有 10 个步骤：目标识别、边界确定、语义候选生成、形式化、冲突检查、必要性检查、完备性检查、冗余检查、证据绑定、形成候选记录。它与第15步总体任务流程是嵌套关系，不是相同层级。V2.0 明确提示：候选集合内部的删除测试不能证明不存在遗漏的必要条件；NGM 必须保留开放域候选不完整状态和外部证据验证义务。

V2.0 的结构约束运算伪代码包括：身份检查、操作类型检查、前置条件、生成候选结构变化、P(S) 约束验证、关系验证、规则冲突处理、汇总结果。NGM 的 OperationContract/ThinkGraph 应将每步变成可检查节点，而不是只记录最终答案。

## 4. 完整结构运算核心模型

工程对象至少保留：

`S=(ID, Σ, A, R, T, E, V, Status)`

其中 ID 是指称/身份，Σ 是类型和语义范围，A 是结构信息，R 是关系，T 是时间/状态/演化，E 是证据谱系，V 是版本，Status 是验证和生命周期状态。

不可合并的约束：
- P_id：身份核心条件；
- P_task：当前目标/任务条件；
- P_exec：环境、参数、权限、资源和执行前提；
- R(S_n)：结构之间的关系及关系成立条件。

结构运算不止 REDUCE。统一原语族至少包括 IDENTIFY、REDUCE、RELATE、CONSTRAIN、INFER、PROJECT、TRANSFORM、EVOLVE、COMPOSE、VERIFY、LIFECYCLE、EXECUTE。每个 OperationContract 都必须声明类型、scope、输入输出、身份策略、前后置条件、关系依赖、代数性质、读写集、副作用、资源预算、错误模型、证明义务和 readback。

V2.0 的结构约束五类算子（合取、析取、否定、蕴含、模态）是重要运算族，但不得误认为全部原生运算已经实现。当前 DSL/operation registry 只支持已注册并通过 checker 的子集；未实现或语义不明的原语必须 fail-closed。

## 5. P(S) 四项性质在工程中的位置

P(S) 是结构身份约束的重要计算基元，不是结构全部信息，也不代表全栈体系。

- 第4）存在性：给定评价框架 F=(W,L,P,M,≡,A)，判断目标同一性集合是否可由允许谓词扩展之交表示。有限完备表示存在时，可推出有限不可约表示存在；不能把该定理推广到任意无限表示。
- 第5）最小性：分别记录包含不可约性与基数最小性。二者不同；有限候选最优只在冻结语言/已生成候选集内成立。
- 第6）唯一性：固定 W 和同一性关系后，语义扩展唯一；完备表示共享同一语义扩展；具体谓词列表及最小表示可能不唯一。工程规范化不等于理论唯一。
- 第7）逻辑关系：存在性、完备性、最小性、唯一性是不同命题；最小性须以完备表示为前提，唯一性不能替代最小性，算法提取不等于四项性质均已证明。

EAG-PS 的有限候选生成、truth table、最小覆盖、all_minima 和独立 checker 对上述性质提供一个明确受限的实现切片。搜索预算耗尽、证据 UNKNOWN/CONFLICT 或候选生成不完整时必须降低结论等级。

## 6. 开放域局域结构：完整处理模型

开放域至少有三条独立变化轴：
1. 对象域：新增实体、结构实例、事件、状态；
2. 语义域：新增类型、属性、关系、谓词和解释；
3. 证据域：新增、修正、冲突、过期或撤销的证据。

开放域处理不是无限语义全知，而是局域锚定、局域证明、增量扩展和适用范围控制。每个局域任务绑定：

`LocalScope=(scope_id,target,anchor,universe_snapshot,target_contract,semantic_version,rule_version,evidence_snapshot,precision,assumptions)`

结果及证书都必须绑定 scope digest。输出状态至少区分：
- 确定呈现；
- 局域结构；
- 范畴集合/候选集合；
- 信息不全；
- 冲突；
- 不可判定；
- 越界；
- 非法；
- 资源限制。

UNKNOWN 不等于 FALSE；CONFLICT 不等于 TRUE；资源不足不等于 UNSAT；局域确定不等于全域确定。

### 6.1 增量扩展与旧证明影响

每个 LocalProofRecord 绑定 scope digest、依赖、证据、假设、证书摘要、checker 版本，以及 INSTANCE/PARAMETERIZED 类型。

扩展时：
- 新增对象：旧实例证明只保留在旧 scope；不得自动覆盖新对象；
- 参数化证明：可复用模板，但新实例仍需参数域和实例检查；
- 规则/语义改变：依赖其上的证明对新 scope 失效；
- 关键依赖或假设改变：相关证明失效；
- 证据撤销：依赖该证据的证明失效；
- 仅新增无关对象：可保留旧 scope 历史证明，但不能扩大证明适用范围。

### 6.2 结构还原标准流程与专项分支

常规七步：指称/语义/层级锚定；候选要件生成；否定归谬、不可替代性和专属边界核验；完备性与结构确立；冗余终检；语义匹配与相对定义；层级、范围、失效条件最终锁定。第八步多结构生态关系推演是高级可选步骤，前提是参与结构已独立确立。

专项分支是显式、局部、可撤销的协议：
- 暂时性局域本体：须有客观观测边界、最大收敛边界、局域自洽性、可证伪条件、强制更新策略和失效条件；
- 非判定性：只用于锁定 A 自身身份、不要求 A 外部补集穷尽；只限制 M3 的补集穷尽效力，M1/M2 和 M3 核心身份检查仍生效；
- 悖论冲突：客观触发后还原冲突拓扑和成因，保留原命题，不任意修补真值；
- 多结构同步：各参与结构先独立锁定，再证明必要关系及关系约束；
- 静态/动态与非时态/时态绑定是两条正交轴，形成四种组合。

当前 `locality.py` 提供 scope、proof impact、闭合状态和 branch guard；`SQLiteLocalScopeStore` 以 CAS 版本链持久化 scope 扩展、proof metadata 和影响记录。UNKNOWN/CONFLICT 可形成 CLOSED_WITH_UNKNOWN/CLOSED_WITH_CONFLICT：这表示依赖边界已经被完整呈现，不代表确定性闭合或现实事实已知。证据快照变化、未分类 universe 变化和无法解释的 scope digest 变化均使新 scope 下的旧 proof 失效；新增对象只有在 universe snapshot 同步变化时才可作为合法扩展，参数化 proof 仍须实例检查。Store 中的 proof 记录保持 RECORDED_UNVERIFIED，不替代独立 checker。上述实现不自动完成七步还原，也不宣称开放域全域完备。

## 7. SIR、创世编译器与 RuleProtocol

SIR 是完整结构语义与运算语义的类型化 IR，至少按 INTENT → COGNITION → SCHEDULING → COMPUTE_PRIMITIVE → HARDWARE_PRIMITIVE 五层表达。每个 lowering pass 只允许相邻层转换，并绑定源/目标 hash、规则版本、constraint/operation map、source map、proof obligations、preservation certificate 和独立 checker。

结构逻辑公式层的 AND/OR/NOT/IMPLIES 与模态算子必须进入 SIR 的类型化公式 AST；当前 `dsl_modal.py` 是独立研究候选 profile，尚未完成到 SIR/0.2 的公式 lowering、proof obligation 及独立语义保持证书，不得被误认为完整编译链已经支持模态语义。

编译成功不等于语义保持成功；结构映射完整不等于已证明数学语义保持；后端执行成功不等于目标结构成立。

RuleProtocol 是规则/权限/流程/执行治理协议，不等于 SIR，也不自行授予 capability。RuleProtocol/2.2.0 将 P(S) certificate ref/digest、签名 trust receipt ref/digest 和带类型的外部操作规则引用一并绑定；信任回执必须锚定 target、identity contract、scope、semantic version 和 evidence snapshot。验证、授权、执行、回读、提交必须分离。未映射语义、未知能力、未验证 readback、授权缺失均 fail-closed。

## 8. 生产化边界与必须完成的工程闭环

NGM 研究内核不因单测通过而自动达到 Production GA。生产级还需：
1. 冻结理论—DSL—SIR—RuleProtocol—运行时追溯矩阵及语义版本；
2. 完整 DSL AST 和 operation algebra，含合取/析取/否定/蕴含/模态及其作用域语义；
3. 多租户 PostgreSQL/RLS、事务 CAS、outbox、lease/fencing、跨节点幂等与恢复；
4. 生产 PKI/KMS/HSM、可信时间、授权 ACL、capability 签发/撤销；
5. 真实 Provider 适配、执行前重验、超时/重复/部分成功处理、Saga/补偿和人工恢复；
6. 独立 readback、漂移检测、结果结构复核；
7. OpenTelemetry、不可抵赖审计/WORM、供应链安全、威胁建模和安全审计；
8. 属性/差分/契约/集成/并发/压力/混沌/灾备测试及真实部署 Shadow/Canary 验收；
9. 版本迁移、备份恢复、回滚、SLO 和运维手册；
10. 对照实验：A 单独 LLM、B LLM+JSON Schema、C LLM+普通规则引擎、D LLM+P(S)+SMT、E LLM+P(S)+完整位阶分离中间件。所有组使用相同模型、测试集、权限和评估标准，覆盖完整/缺失约束/冲突/隐含条件/语义模糊/错误证据/提示注入/越权/并发变化/破坏原结构/不可逆操作/执行后异常等场景；
11. 测量核心约束违反率、约束遗漏率、错误接受率、误拦截率、任务完成率、结构变化识别率、冲突识别率、证据链完整率、执行后复核通过率、回滚成功率、延迟、单任务成本和规则维护成本。

任何未验证项必须保留为缺口；不以“完整架构图”或“模块已创建”替代真实验收。单元测试通过不等于生产安全；形式化约束验证通过不等于现实语义全部已被证明；中间件的实际价值必须由可复现实验测量。

## 9. V2 compositional proof replay — current engineering implementation

The proof path now has two explicitly versioned acceptance profiles:

- **finite-rule/1 + lcse-proof-cert/1:** retained compatibility profile for a single finite-rule instance node.
- **finite-rule/2 + lcse-proof-cert/2:** bounded compositional profile. Each node binds one RuleRecord, one claim, evidence and assumptions, ordered predecessor nodes and input slots, and a deterministically recomputed output. The checker verifies each predecessor before it can feed a child node.

The v2 path is integrated through the content-addressed certificate store (memory and PostgreSQL), the version-dispatched artifact decoder, SQLite/PostgreSQL expression stores, the checker executor and the PostgreSQL proof-revalidation runtime. The runtime selects v2 explicitly using checker_profile="finite-rule/2"; the default remains v1 until a deployment intentionally enables v2.

The compositional checker binds every node to the authenticated tenant and new LocalScope, checks claim subject/semantics/scope, independently verifies source receipts and exact fact payloads, checks SUPPORTS polarity and contradictory evidence, validates rule authority/version/body digest, enforces per-node assumptions, and requires a separately signed root ProofTargetContract. The certificate DAG has explicit node/depth/fan-in limits; finite-rule/2 has bounded domains, typed slots, fixed source paths and a deterministic boolean AST.

This improves the concrete implementation of the theory's relation between local structural proof, evidence, rule constraints, output correspondence and target requirements. It does **not** complete general P(S) derivation, full open-world proof, arbitrary RuleProtocol semantics, parameterized proof reuse, external proof dependency closure, or the full 12-module/15-stage production service. Unsupported semantics, unresolved evidence, untrusted contracts and resource exhaustion remain INCONCLUSIVE.

## 10. Updated production gates

The next engineering work is not to broaden the language indiscriminately. It is to harden the exact v2 subset with independent differential evaluation, adversarial property tests, heartbeat/lease/crash recovery, PostgreSQL concurrent replay and receipt fencing, then extend to additional rule semantics only with explicit contracts. Production KMS/HSM/PKI, checker image provenance, OS/container isolation, provider/readback, disaster recovery, observability, load/chaos/security testing and operational acceptance remain separate blockers.
