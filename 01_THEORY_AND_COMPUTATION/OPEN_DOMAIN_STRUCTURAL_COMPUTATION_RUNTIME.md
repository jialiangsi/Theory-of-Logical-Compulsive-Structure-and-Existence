# NGM 开放域局域结构运算运行规范（设计基线）

规范性开放域应用闭合定义以 `OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md` 为准；本文作为运行架构和既有实现映射。

状态：设计基线 + NGM Research Kernel 部分实现并通过自动化验证；不是已完成的开放世界通用推理能力。当前实现状态见第 10 节。
理论依据：SRC-001 V1.0 第五部分（511–550）、第六部分（551–591）、第七部分（592–623）及逻辑迫使性结构还原体系。
代码基线：src/lcse_nextgen/open_domain.py、open_domain_scope.py、locality.py、proof_revalidation.py、eag_ps.py、evidence.py、candidates.py、sir_v2.py、protocol.py。

## 1. 核心定义

开放域处理不是预先穷举全部现实对象，也不是允许模型自由生成后直接认定为事实。它是在一个显式声明、可扩展、可追溯的局域结构边界内，对候选结构进行识别、证据评价、P(S) 还原、关系建立、结构运算、证明/验证和结果呈现；范围变化时，系统明确判断旧结论保留、仅旧范围有效、需要实例检查或失效。

目标是“局域可复核 + 边界可扩展 + 结论状态诚实”，而不是声称对任意开放世界全局完备。

## 2. 运行输入：前置参数闭合

一次开放域运算的冻结输入至少应包含：

- request_id、actor/tenant、task_id；
- target_ref、target intent、S_target 四核心要件（S_intent、S_cond、S_path、S_result）；
- semantic_base_ref、target_category、logic_layer、scope_id；
- object_domain_snapshot：当前对象集合、对象版本和纳入/排除规则；
- semantic_domain_snapshot：谓词/关系/运算语言、类型签名、语义版本、精度；
- evidence_domain_snapshot：证据集合、来源家族、有效时间、撤销状态、快照摘要；
- rule_snapshot：L0–L4 适用规则版本和冲突策略；
- assumptions、precision_ref、observation_limit、maximum_converged_boundary；
- computation budget：时间、候选数、搜索深度、资源、终止条件；
- requested output contract、允许的结果呈现种类。

任何会改变语义的参数不得在同一运算中静默修改。目标、范围、精度、语义版本、规则快照或证据快照变化时，必须形成新的 scope/version/delta，并执行影响评估。

## 3. 三轴开放域范围

必须把当前 LocalScope 中相对粗粒度的 universe/evidence 表达进一步拆成三个正交扩展轴：

### 3.1 对象域 Object Domain
描述“哪些对象/实例在本次论域内”。记录对象引用、类型、版本、纳入/排除条件、来源和快照摘要。新增对象只扩大对象域，不自动改变既有对象的结构身份。

### 3.2 语义域 Semantic Domain
描述“允许使用哪些概念、谓词、关系、类型和运算”。记录 DSL 版本、类型签名、谓词语言、关系语义、领域规则、精度和语义版本。扩展语义域可能改变旧证明的可表达性和最小性，必须触发语义兼容性审查。

### 3.3 证据域 Evidence Domain
描述“哪些证据可用于支持/反驳当前命题”。记录证据 ID、来源家族、载荷哈希、验证者、采集/有效时间、撤销状态和快照摘要。证据新增、撤销、过期、来源降级或冲突均须增量重算。

三轴不能合并为一个模糊 scope 字段。任何一轴改变都必须生成 ScopeExpansionDelta，并能说明对已有结论的影响。

除三轴快照摘要外，前置参数还必须绑定内容摘要，至少覆盖 anchor、target、target contract、rule snapshot、precision、observation limit、maximum converged boundary 和 resource budget。参数 digest 必须由可信的服务端快照解析器生成；只检查 64 位摘要格式不能证明来源真实性。相同引用背后的内容发生变化，也必须产生参数变化标记并触发 proof-impact。

scope 还必须绑定 claim_ref。EvidenceStore 的全局快照先整体验摘要，再按 claim_id + scope_id 构造局域证据投影；投影摘要只受本 claim、本 scope 的 claim 记录、证据记录和验证回执影响，避免其他租户/局域新增证据扰动本地 scope 身份。评估时间单独进入 evidence snapshot digest 与 ScopeExpansionDelta，因而证据过期仍会触发局域证明影响。

## 4. 完整处理管线

### Stage A — 目标与范围锚定
固定目标结构、对象指称、语义基底、逻辑层级、scope、精度、规则版本、证据快照和资源边界。若目标身份本身未稳定，只能输出 UNRESOLVED/INCOMPLETE，不得强行进入确定性求解。

### Stage B — 语义候选发现（不可信候选层）
LLM/Agent/搜索器可提出：
- 结构对象与类型候选；
- 主体完整逻辑边界候选；
- 内在规则构成、本身特质呈现、位格、事实/事态关系候选；
- 关系类型、约束、前置条件、反例和待补充信息。

每个候选必须携带 generator/version、source_refs、scope、时间和原始输入溯源。候选初始状态只能是 PROPOSED_UNVERIFIED。生成器不能自行把候选提升为 CONFIRMED，也不能自行发布规则或签发授权。

### Stage C — 标准化、类型与反循环检查
将候选转成冻结版本的 DSL AST / typed records：
- 类型检查、引用解析、规范化和确定性哈希；
- 目标泄漏防护：候选谓词不能循环定义目标本身；
- 证据图无环/来源关系验证；
- 语义范围、精度和 scope 一致性检查；
- 未知字段保持 UNKNOWN/UNRESOLVED，不得由模型补造。

### Stage D — 证据闭包与四值评估
证据图独立聚合 TRUE/FALSE/UNKNOWN/CONFLICT。来源家族折叠、时间有效性、撤销传播和派生关系必须参与闭包。候选结论只有在声明的证据策略满足后，才能进入形式确证；UNKNOWN 不等于 FALSE，CONFLICT 不等于 TRUE。

### Stage E — P(S) 有限域还原与证书
在冻结的对象域、目标外延、谓词语言、解释模型、语义版本、证据快照和资源预算下执行：
- 生成有限候选谓词表；
- 检查候选生成完整性或明确标记 INCOMPLETE；
- 计算满足目标外延的候选集合；
- 求声明域内最小/最优解；
- 生成完整真值表、负例排除见证、最优性证书和输入摘要；
- 独立 checker 从原始冻结输入重算，不信任生成器自报结果。

结果必须明确标记 MINIMUM_WITHIN_DECLARED_DOMAIN / SEARCH_INCOMPLETE / RESOURCE_LIMIT 等范围标签。禁止把有限候选集最小冒充开放世界全局最小。

### Stage F — 五要素组织与多结构关系
在 P(S) 身份锚点上，按运算目标选择性组织 V1.0 的结构信息五要素：
1. 主体完整逻辑边界（P(S) 身份锚点）；
2. 内在规则构成；
3. 本身特质呈现；
4. 位格；
5. 事实/事态关系。

五要素不是每次都要填满的固定数据库列；缺失要素按需标记 UNKNOWN/NOT_REQUIRED/TO_BE_SUPPLIED。关系 R 必须对象化，记录关系类型、源/目标、成立条件、scope、证据、有效期、版本及失效影响。多结构组合必须重新检查子结构身份、关系、组合边界、约束兼容性和组合后整体身份。

### Stage G — 完整结构运算
运算输入至少包含：
Structure + P(S)/P_id + R(S_n) + P_task + P_exec + operation semantics + target contract + evidence/proof + resource/termination context。

运算必须通过统一元逻辑约束，覆盖结构成立、关系、具体运算、结构变化、输出目标、输入/过程/输出对应和验证。不得把结构还原降格成输入端一次性过滤。每个 Nmind、ThinkGraph 节点、合并/变换/演化和结果生成都要记录其适用的元逻辑检查及证明义务。

### Stage H — 局域证明与范围标签
证明至少分为：
- INSTANCE：仅针对固定实例和冻结快照；
- PARAMETERIZED：针对显式参数域/模板，实例仍须检查；
- LOCAL：仅在声明 LocalScope 内成立。

Proof Bundle 至少绑定 scope digest、对象/语义/证据三轴快照、规则/语义版本、假设、依赖闭包、证书摘要、checker 版本和有效期。局域证明不得自动升级为全局定理。

### Stage I — 结构呈现与结果状态
每次完整运算都必须返回带语义的结构呈现，结果种类至少支持：
- DETERMINATE；
- LOCAL_STRUCTURE；
- CATEGORY_SET；
- CANDIDATES；
- INCOMPLETE/UNKNOWN；
- CONFLICT；
- UNDECIDABLE；
- OUT_OF_SCOPE；
- INVALID/PRECONDITION_FAILED；
- RESOURCE_LIMIT。

结构呈现必然性不等于确定答案必然性，也不等于现实事实必然已知。呈现必须携带 scope digest、依赖/证据摘要、未决项、冲突项、证明引用和适用范围。

### Stage J — 增量扩展与证明影响
当对象域、语义域或证据域变化时：
1. 生成不可变的 ScopeExpansionDelta；
2. 对比 anchor、target contract、precision、assumptions、rule/semantic version、object/evidence snapshots；
3. 识别直接和传递依赖；
4. 将旧证明分类为失效、仅旧范围保留、参数化证明需实例检查；
5. 触发增量重算和独立 checker；
6. 保留历史证明和旧范围结果，不覆盖历史事实。

证据撤销/过期必须传播到依赖该证据的派生结论。不能只检查 proof.dependency_refs 的直接字符串交集；生产实现需要可验证的依赖闭包/DAG 和反向索引。

### Stage K — SIR、RuleProtocol、授权与执行
只有通过 Stage A–J 的形式确证结果才能进入 SIR。SIR 描述结构语义、运算图、变化、目标、资源和证明义务；RuleProtocol 只治理本次请求使用的规则快照、约束、授权请求和执行生命周期。授权由独立服务签发；执行后由独立 Readback 重新读取真实状态。模型输出、编译成功、执行回执均不能替代后置条件验证。

## 5. 统一元逻辑的贯穿检查点

统一元逻辑不能只作为输入端 P(S) 过滤器。检查点至少包括：

1. 指称/锚定和目标身份；
2. 候选结构及其范畴边界；
3. 证据与关系成立；
4. P(S) 最小完备性及搜索完整性；
5. 结构信息五要素适配；
6. 每个结构运算原语及其前置/后置条件；
7. 组合、分支、迭代、合并、演化和终止；
8. SIR lowering/优化及语义保持；
9. RuleProtocol 与 SIR 对齐；
10. 授权前、执行前和执行后；
11. Readback、结果呈现和反馈更新；
12. scope 扩展、证据撤销及证明重验证。

任一检查点失败时，必须定位到相应结构节点/证明义务，不得只返回模糊的“验证失败”。

## 6. 四项性质在开放域中的严格口径

- 唯一性：固定全部前置参数和快照后，规范化结果呈现唯一；呈现内容可为候选集合、UNKNOWN 或 CONFLICT。
- 完备性：仅指声明域和形式系统中所有合法结果/未决状态都有定义处理，不代表整个现实世界闭合。
- 确定性：相同规范输入、版本、证据快照和预算/tie-break 得到相同规范呈现。
- 最小性：必须标明是 P(S)、表示、操作原语还是机制集合的最小，并绑定论域、语言、解释、成本和搜索完备性。

开放域扩展会改变范围和证据，不应把范围变化误认为同一快照下的不确定性。

## 7. 当前代码映射与实际缺口

| 能力 | 当前实现 | 当前边界 |
|---|---|---|
| 语义候选生成与证据接入 | open_domain.py | 已实现 run-level 冻结证据图、逐候选证据重评、正式回执与证据准入分离；run_scoped 校验租户/claim/target/predicate/语义版本，可接收输入 scope 匹配的历史证明并返回 claim+scope 隔离的证据投影、ScopeExpansionDelta 与 ProofRevalidationPlan；仍非完整结构运算管线 |
| 四值证据与证据图 | evidence.py / evidence_store.py | 有四值与闭包参考实现；真实来源可信度和外部 PKI 未完成 |
| P(S) 有限域求解/证书 | eag_ps.py | 冻结有限域可计算；候选全集发现不等于全开放域完备 |
| 三轴 scope 与局域呈现 | open_domain_scope.py / locality.py | 已实现对象/语义/证据快照、claim/scope 绑定、局域证据投影、精确 ScopeExpansionDelta、到 LocalScope proof-impact 的适配；仍缺少传递依赖闭包与全管线编排 |
| proof revalidation 规划与回执 | proof_revalidation.py | 已生成确定性重验任务；有签名 receipt schema、HMAC reference verifier 和 PASS-only 新 proof 生成协调器；HMAC 仅为参考适配，尚无生产 PKI/KMS、真实 checker executor |
| proof revalidation 持久化 | proof_revalidation_store.py | SQLite 参考实现支持 plan/task/proof/receipt 持久化、CAS、同回执幂等、终态冲突拒绝、历史 proof 不可变、hash-chained audit 和可选签名回执复核；非分布式队列或生产数据库 |
| RuleProtocol/SIR | protocol.py / sir_v2.py / sir_v2_protocol.py | 已有规范原型；完整 SIR/0.2 schema 和多层语义保持 lowering 未完成 |
| ThinkGraph/运行时 | thinkgraph.py / runtime.py | 有图规划与单节点验证；完整结构运算代数/领域语义仍由 adapters 提供 |
| PostgreSQL RLS / stores | postgres_*_store.py + migrations 001–044 | 已有多类 tenant-isolated stores、RLS/FORCE RLS、least privilege 与 migration runner；CI PostgreSQL 16 集成 50 passed；尚非真实生产部署/灾备验收 |

### 7.1 proof revalidation plan 的执行边界

`proof_revalidation.py` 当前只负责确定性规划，不执行证明。

- `PRESERVED_OLD_SCOPE_ONLY`：保留历史 proof_ref，不生成新 scope 任务。
- `INVALIDATED_FOR_NEW_SCOPE`：生成 `REVALIDATE` 任务。
- `PARAMETERIZED_REUSE_REQUIRES_INSTANCE_CHECK`：生成 `INSTANCE_CHECK` 任务。
- task_id 由 proof_ref、旧/新 scope digest、impact、原因和动作内容寻址；同一输入可复现同一任务 ID。
- 历史证明必须保留；任务计划不会把旧证明自动升级为新 scope 的有效证明。
- run_scoped 可接收与输入 LocalScope digest 精确匹配的历史 LocalProofRecord，并把本轮 scope expansion 生成的局域 delta 转换为 proof-revalidation plan。

当前 receipt/coordinator 只消费外部 checker 已签名的结果，不执行结构证明本身。SQLite store 已提供单机事务、CAS、幂等重放和 hash-chained audit；它不是多节点任务队列，也不提供跨机锁。HMAC verifier 仅用于参考测试，不能替代生产 PKI/KMS。仍缺少真实 checker executor、生产密钥与 signer 授权、PostgreSQL/分布式持久化、proof registry 的多节点一致性和独立 readback。没有这些环节，plan/receipt 仍不能构成完整生产证明闭环。

## 8. 验收矩阵

开放域功能至少要覆盖以下正反例，且每项都要检查状态、证书、范围和独立复算：

- 对象域：新增、删除、替换、对象身份变化、重复对象、对象类型变化；
- 语义域：新增谓词、谓词撤销、类型变更、关系语义变更、循环定义、目标泄漏；
- 证据域：新增支持、反驳、冲突、UNKNOWN、来源复制、证据过期、撤销、来源家族变化；
- 局域证明：实例证明、参数化证明、新实例检查、范围扩张后旧证明保留/失效；
- 结构运算：单结构、多结构、关系闭包、组合、分化、合并、演化、身份保持/身份改变；
- 结果呈现：确定、局域、候选集合、未知、冲突、超范围、不可判定、资源不足、前置条件失败；
- 反馈：证据变化触发增量重算，依赖撤销传播，历史快照不可变；
- 编译/执行：SIR 语义保持失败、规则快照变化、授权撤销、超时、执行结果未知、Readback 不匹配。

验收不以模型输出“看起来正确”为标准，而以固定数据集、对照基线、形式证书、独立 checker、差分实现、失败关闭和可复现日志为准。

## 9. 分阶段落地

- OD-0：三轴 scope snapshot、参数内容 digest、ScopeExpansionDelta、LocalScope proof-impact 和确定性 proof-revalidation plan 已形成代码原型；结果呈现与 proof bundle schema 仍需统一冻结；
- OD-1：run_scoped 已把 OpenDomainPipeline 与三轴 scope 及证据扩张 delta 接通；LocalScope / present_local_result 与 proof-impact 已有原型；下一步接入可信 revalidation executor/receipt、持久化任务队列和 proof registry；
- OD-2：建立三轴 ScopeExpansionDelta、传递依赖闭包、proof-impact/revalidation executor 与 proof registry；
- OD-3：把 P(S) 证书、EvidenceGraph、结构关系与 Nmind/ThinkGraph 组合成端到端结构运算；
- OD-4：建立 SIR/0.2 lowering 和语义保持检查；
- OD-5：跨领域基准、反事实/替代测试、独立实现和故障注入；
- OD-6：真实 Provider、授权、PostgreSQL 多租户、Readback、Shadow/Canary 和生产门禁。

每阶段单独记录 DEFINED / FORMALIZED / IMPLEMENTED / TESTED / EMPIRICALLY_VALIDATED / PRODUCTION_ACCEPTED，禁止跨级宣称。


## 2026-12-21：三轴 Scope Digest 向候选形式确证闭环传播

新增约束：`SemanticCandidate.scope_digest` 与 `CandidateFormalReceipt.scope_digest`。

- `run_scoped` 在冻结 `OpenDomainScopeSnapshot` 后计算唯一 `scope_digest`；生成器返回空 scope digest 的候选由运行时绑定到该快照，已绑定但不一致的候选直接拒绝。
- 绑定发生在 claim/evidence 存储写入前的生成候选预检阶段；错误 scope 不得产生 candidate admission 或 evidence 副作用。
- `HMACCandidateFormalVerifier` 将 scope digest 纳入签名正文；候选内容摘要与完整三轴 scope 共同构成形式回执的绑定对象。
- 因此，同一 `scope_id` 在对象域、语义域、证据域或参数快照变化后，旧候选形式回执不能跨快照复用。
- 未启用三轴 `run_scoped` 的旧调用仍保留空 digest 兼容模式；生产开放域入口必须使用非空 scope digest。
- 该绑定仅证明 checker 回执针对该候选及声明 scope，不证明候选的现实语义为真；语义候选生成完整性、真实 checker 身份与生产 PKI/KMS 仍是独立缺口。


## 10. 当前代码状态与 P(S)–OpenDomain 连接（2026-12-23）

本节为当前状态权威，优先于本文件早期的“待实现”措辞和 OD-0–OD-6 计划描述。

### 10.1 已实现并通过自动化测试的研究内核

- `OpenDomainPipeline.run_scoped` 接入对象域/语义域/证据域三轴 scope 快照、claim/scope 局域证据投影、冻结证据图、ScopeExpansionDelta、ProofImpact 与 proof-revalidation plan。
- identity-required scope 在候选生成前调用 `PSIdentityReductionService`；后者经 `EvidenceBackedPSReductionSourceResolver` 和 `SnapshotPSReductionProjector` 执行有限域 P_id 投影、EAG-PS 求解与独立 checker，并签发签名 receipt。
- `ProofTargetContract.required_identity_target_refs` 纳入签名正文；`PostgresOpenDomainScopeResolver` 拒绝未获签名授权的 identity lock、目标集合不匹配，以及未被签名身份目标覆盖的生态关系参与者。
- `OpenDomainRunResult` 返回 `identity_lock_status` 和 typed `PIdIdentityProofBinding`；run journal 持久化同一绑定，恢复时重新读取并核对 proof record/receipt/certificate/contract/scope/checker。
- P_id proof record 与普通 LocalScope proof 分开存储，不会被塞入无关 LocalScope digest，也不被通用 local-proof revalidation plan 当成普通局域 proof。
- PostgreSQL 16 stores/migrations 包含 P_id identity/contract 存储；tenant RLS/store integration lane 已通过。

### 10.2 当前已验证基线

- 最新已验证代码 SHA：`6cfeee53258b33408d54126f68c79a9944cc410fe41b51ef8ebbd1489322a96c`。
- CI run `51343789574`：Python 3.11/3.12/3.13 各 713 passed / 3 skipped；PostgreSQL 16 tenant-RLS/store integration 50 passed。
- 新增 P(S) 测试以微服务部署身份为例，验证三个有限域必要谓词：必需服务覆盖、无未批准服务、服务身份唯一；分别用 missing-api、unapproved-metrics、duplicate-auth 作为反例。结论仅在冻结有限语言/论域/证据/预算内成立。
- 真实 evidence-backed P_id/OpenDomain 运行时集成测试已使用 in-memory stores 验证 reducer、receipt、typed result binding 和 journal recovery；PostgreSQL store integration 与 OpenDomain runtime composition 仍未在同一个 P_id end-to-end test 中贯通。

### 10.3 仍未完成的关键缺口

1. P_id EAG-PS certificate 尚未成为 generic `ProofCertificateV2` DAG 内的 typed identity node，也没有通用 compositional checker 对该节点执行专用独立 replay。当前使用独立 EAG-PS certificate、signed receipt 和 OpenDomain typed binding。
2. PostgreSQL P_id identity/contract stores 已分别测试；还需一条真实组合测试，将 PostgreSQL evidence store、identity/contract stores、scope resolver、OpenDomain runtime、durable journal 和 recovery 串成单一端到端路径。
3. 三谓词 deployment P(S) 案例尚未和完整 OpenDomain runtime demo 合并。
4. 运行时尚未成为完整结构操作/执行内核：P_task、P_exec、关系语义、SIR lowering、真实 provider、副作用执行、独立 readback 和 postcondition closure 仍有独立门槛。
5. 十三类生态关系仍为 `DECLARED_NOT_FORMALIZED`；本文件中关系运行阶段的设计流程不表示这些关系已经可准入。
6. Production KMS/HSM/PKI、真实密钥托管/轮换/撤销、WORM audit、分布式 outbox、sandbox/egress、SLO、威胁建模、混沌/灾备和部署验收仍未完成。

### 10.4 Alpha 的明确范围

首个 Alpha 应以 `02_ARCHITECTURE/NGM_ALPHA_ACCEPTANCE_CRITERIA_V1.md` 为验收合同：在明确有限的微服务部署局域论域中，展示 P(S) 三谓词最小核心、签名 P_id 锁、三轴 scope、证据闭包、OpenDomain 运行结果、journal/recovery、反例和 P_task/P_exec 分离。它不得宣称全域开放世界完备、所有关系语义形式化或 Production GA。

当前阶段判断：M0 维护中；M1–M4 PARTIAL；M5 PARTIAL；M6 NOT_STARTED。P(S) 已接入 signed identity-required OpenDomain 路径，但 Alpha 尚未交付。


## 11. Current P_id proof-closure and PostgreSQL integration status (2026-12-23)

The earlier section 10 gap list is historical. The following is the current implementation state:

- P_id now has a typed `P_ID_IDENTITY` leaf in `ProofCertificateV2`, with fixed rule identity/version/digest and strict assignment bindings.
- `OpenDomainPipeline` builds and stores this certificate for each signed identity-required target, returns the compositional proof/certificate refs in `PIdIdentityProofBinding`, and journals the same fields.
- `PIdIdentityProofNodeVerifier` independently verifies the signed receipt, identity record, identity contract, scope-local evidence projection, finite candidate language and EAG-PS certificate. The compositional checker dispatches this typed node to that verifier and does not treat it as an ordinary finite-rule node.
- PostgreSQL OpenDomain runtime requires PostgreSQL P_id identity and target-contract stores and the compositional proof-certificate store.
- A single PostgreSQL 16 E2E test now exercises the valid deployment and three independent counterexamples using the three necessary identity predicates; it checks minimum cardinality 3, typed P_id proof persistence, tenant-isolated receipt/contract/certificate/journal stores and idempotent recovery.
- JSONB tuple/list normalization in EAG-PS replay is covered by positive and non-existence certificate JSON round-trip tests.

Verified CI: SHA `a105417f100ac72d76caa132b604f050279cc6e6d7751df989922bb7a3f56141`, run `51358034017`: Python 3.11/3.12/3.13 each 719 passed / 3 skipped; PostgreSQL 16 integration 51 passed.

This closes the P_id → OpenDomain integration slice for the explicitly frozen deployment witness universe. It does not establish arbitrary open-world completeness, all ecological relation semantics, P_task/P_exec execution, production external provider/readback, or Production GA.

Next: package the passing test as an operator-runnable deterministic Alpha demo, then demonstrate P_task/P_exec separation and three-axis scope/evidence change revalidation.


## 12. Deterministic bounded Alpha demonstration and time-consistent replay (2026-12-23)

- The runnable local demonstration is `examples/nextgen/deployment_identity_open_domain_demo.py`; usage and limits are documented in `examples/nextgen/README.md`.
- It executes the full finite three-predicate P_id path, typed compositional proof creation/replay, OpenDomain candidate admission and journal recovery.
- It uses fixed demo-only keys and a frozen evaluation timestamp; local evidence/candidate persistence is ephemeral SQLite, while identity/contract/proof/run-journal stores are in-memory. The local demo is not a production persistence claim.
- The separate PostgreSQL 16 E2E test verifies the same three-predicate witness case with PostgreSQL evidence, identity record, identity contract, proof certificate and run journal stores under tenant RLS.
- SQLite and PostgreSQL evidence snapshot APIs accept an explicit timezone-aware `now`; the scoped pipeline propagates the caller's evaluation time to evidence snapshots and replay checks. Baseline evidence is compared at the same declared evaluation time, so replay does not accidentally reinterpret an old proof at wall-clock time unrelated to the run's frozen snapshot. When the actual replay time advances past expiry, evidence status changes and the baseline check fails closed.

Latest green CI: SHA `31aaafbb7b884d8ce254bb128a28bc7937774117537fde9ef49be288b5727e0f`, run `51361862154`: Python 3.11/3.12/3.13 each 721 passed / 3 skipped; PostgreSQL 16 51 passed.

Next: link the verified P_id proof into P_task/P_exec operation admission, then add scope/evidence expansion and explicit uncertain/conflict result presentations.


## 13. P_id-linked P_task/P_exec operation admission (2026-12-23)

The deterministic demo now connects the P_id compositional proof to `StructuralRuntime`:

- The operation evidence adapter requires the P_id receipt and typed compositional certificate refs and independently replays the P_id node with `PIdIdentityProofNodeVerifier`.
- A signed operation definition is resolved by `OperationRegistry`.
- The structural runtime accepts the identity-preserving operation proposal only when P_id evidence, P_task preconditions, P_exec environment constraints, meta-logic, domain proposal and independent checker agree.
- P_task failure, P_exec failure and an identity-breaking output under `PRESERVE` are rejected.
- Accepted candidate is explicitly non-executable and unauthorized. This is not external execution or provider readback.

Latest green SHA `8b4c0e9f1bc77e08149181628a8da494a5e739bc5aac030bd77613dbe8320d45`, CI run `51362994453`: Python matrices each 721 passed / 3 skipped; PostgreSQL 16 51 passed.

Next: three-axis scope/evidence expansion and revalidation, typed uncertainty/conflict outcomes and adversarial cases.


## 14. Normative correction: application closure and live work-unit ledger (2026-12-26)

This section supersedes any older wording in this document that could be read as requiring exhaustive global reconstruction or treating all relation kinds as a prerequisite for all tasks.

Open-domain closure is **application closure within a sufficient local task boundary**. It is not exhaustive reconstruction of the unknown global universe. A task closes when its required local structures, task-required relations and operations, evidence/proof obligations, canonical result presentation and change policy are explicitly handled. UNKNOWN, CONFLICT, OUT_OF_SCOPE, RESOURCE_LIMIT and UNDECIDABLE are valid closed presentations when they truthfully resolve the current task attempt; missing obligations are not closed. Deterministic factual closure is stricter than application closure.

Only relations in the current task's dependency closure are required. An unformalized relation outside that dependency closure does not block the application. An unformalized relation required by the task remains UNKNOWN/INCONCLUSIVE and blocks only the dependent operation.

The normative definition, four meta-classes / 24 structure-information types, reduction branches, S_target contract, relation distinctions, closure formula and acceptance suite are maintained in:
- `01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_APPLICATION_CLOSURE_SPEC_V1.md`
- `00_PROJECT_CONTROL/OPEN_DOMAIN_APPLICATION_CLOSURE_WORK_UNITS.md`

The older implementation roadmap above is historical design context. Resume work from the work-unit ledger's first unmet acceptance criterion; do not restart U12/U21/U22/U23.
