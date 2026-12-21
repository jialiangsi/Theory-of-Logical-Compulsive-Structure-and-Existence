# 统一结构计算元模型与开放域局域结构规范草案

版本：0.1.0-draft  
状态：M1 设计草案；未冻结、未宣称完整公理化  
依据：V1.0 核心本质解构第 1—7 部分、结构还原体系章节、Middleware V2.0、RuleProtocol/位阶分离范式、DEV-0.17 工程基线。

## 0. 规范边界

本文件把作者资料中的原理、解释性重构与建议工程模型分开。除非标记为 FORMAL_RESULT 并附完整假设/证明，否则本文件中的模型属于 DESIGN_PROPOSAL。本文不宣称整个逻辑结构运算体系已完成形式化，也不宣称开放域普遍可判定。

## 1. 统一计算对象

建议以有类型、带范围、版本和证据的结构对象为统一对象：

`Structure = (ref, type, identity_contract, scope, attributes, relations, temporal_state, environment, evidence_ref, version, status)`

其中：
- `ref`：稳定指称；
- `type`：结构类型/范畴；
- `identity_contract`：P_id(S) 及其逻辑层级、精度和语义版本；
- `scope`：对象域、语义域、证据域、时间窗口及适用环境；
- `attributes`：非身份属性；
- `relations`：有类型关系及其独立约束；
- `temporal_state`：时态绑定/非时态与静态/动态两个正交维度；
- `environment`：当前操作环境；
- `evidence_ref`：证据图与不可变快照；
- `version/status`：演化版本及当前呈现状态。

不可把属性字段、P(S) 身份约束、操作约束、任务约束和资源约束混为一体。

## 2. 统一元逻辑约束维度

结构还原体系作为统一底层元逻辑规则基础，建议至少对以下维度提供可版本化约束：
1. Reference：对象指称与锚定；
2. Scope：对象域、语义域、证据域、时间与环境范围；
3. WellFormedness：结构表示良构性；
4. Identity：身份契约与结构精度；
5. CoreRequirements：P(S) 候选、确证状态、必要性与冗余；
6. CategoryBoundary：目标范畴及相对否定边界；
7. RelationValidity：关系类型、方向、语义及 R(Sn)；
8. OperationValidity：运算对象、算子、前置条件、后置条件；
9. ChangeValidity：身份保持、身份改变、范畴异化、新结构创建；
10. TargetRequirements：输出目标结构四要件；
11. Correspondence：输入、过程、输出和实际后态之间的对应；
12. EvidenceStatus：支持、反驳、未知、冲突、过期、撤销；
13. Verification：证明义务、checker、证书、验证状态和复核来源。

该清单是跨领域标准化的研究框架，不能未经证明称为完备公理集。

## 3. 结构身份与操作合法性分离

必须分开：
- `P_id(S)`：定义“目标结构是什么、什么条件维持其身份”；
- `P_exec(S,O,C)`：定义操作 O 在环境 C 中是否具备执行条件；
- `P_task`：定义本次任务目标和约束；
- `P_resource`：定义资源、预算、时限、配额等限制；
- `R(Sn)`：定义多个结构之间关系成立所需的关系约束。

身份已知不代表操作可执行；操作缺少参数或权限不能反向证明结构身份未知。属性改变也不能在未经身份契约判断时自动认定为范畴异化。

## 4. 运算模型

一次运算至少包含：
- 输入结构和目标锚定；
- 适用范围及证据快照；
- 运算类型和领域语义；
- 前置条件与允许变化集合；
- 元逻辑与领域规则的适用性验证；
- 结构状态变化/新结构候选；
- 后置条件与身份对应；
- 证据和独立复核；
- 确定、条件、未知、冲突、拒绝或超范围等结果呈现。

资料中的基础运算包括结构合取、析取、否定、蕴含、模态运算；复合组织包括 Nmind、ThinkGraph、Event/事态、瞬时/非瞬时计算。具体代数闭包、算子公理、组合规则、终止性和复杂度仍须形式化与反例验证。

## 5. 开放域局域结构

### 5.1 三轴范围快照

定义不可变 `ScopeSnapshot`：
- `object_domain_ref`：当前被纳入对象集合/对象边界；
- `semantic_domain_ref`：谓词语言、解释、语义版本和适用规则；
- `evidence_domain_ref`：证据来源、证据集合、有效时间和验证状态；
并绑定目标结构、claim、时间窗口、环境、身份契约版本、前置参数摘要和快照 digest。

局域结论只在该快照范围内成立。范围扩展必须创建新快照，不能改变旧快照的语义。

### 5.2 局域结构状态

建议状态：
- `CLOSED_LOCAL`：在已声明局域范围内依赖闭合并可验证；
- `OPEN_LOCAL`：仍有已知未闭合依赖；
- `UNKNOWN`：关键事实/关系不可判定；
- `CONFLICT`：存在未解决的支持/反对证据；
- `OUT_OF_SCOPE`：请求不属于当前范围；
- `REJECTED`：输入/类型/规则/授权不合法；
- `SUPERSEDED`：被后续版本取代，历史保留；
- `REVOKED`：关键证据或信任被撤销。

这些状态不得压缩为 TRUE/FALSE。局域闭合不等于全域闭合。

### 5.3 增量扩展

`ScopeExpansionDelta` 应声明：
- old_scope_ref / new_scope_ref；
- 新增/移除/改变的对象域、语义域、证据域元素；
- 触发原因与来源；
- 影响的 claim、relation、P(S) 要件、运算和输出目标；
- proof-impact 分类；
- 需要重新生成或重验证的证明义务。

增量接纳顺序：
1. 校验 delta 与新快照；
2. 对受影响 claim 做候选级证据重评；
3. 传播撤销、过期和冲突影响；
4. 运行确定性 proof-impact planner；
5. 生成新的 proof lineage；
6. 由独立 checker 重验证；
7. 只有验证通过且治理授权成立，才允许结果升级；
8. 保留旧快照、旧证明和差异审计。

不得静默更新旧证据或覆盖旧证明。重验证失败时，旧结论是否仍可用于旧快照，须按证据有效期和撤销规则分别判断。

### 5.4 证明与证据绑定

证明/证书必须绑定：
- target_structure_ref；
- identity_contract_ref；
- scope_ref 与 scope_digest；
- semantic_version；
- rule_snapshot_ref；
- evidence_graph_ref 与 evidence_snapshot_digest；
- claim_ref；
- 前置参数 canonical digest；
- checker_ref/version；
- proof obligation set；
- 结果状态、生成时间、有效期及撤销状态。

“记录字段写着 VERIFIED”不是可信验证。Checker 必须重建 canonical bindings，验证签名/收据、范围和摘要匹配，并独立复算声明的有限证明义务。HMAC 适用于受控测试/参考实现，不自动构成生产 PKI/KMS 或独立信任根。

## 6. RuleProtocol 与 SIR 的分层契约

RuleProtocol 主要表达规则与执行协议：目标、运算、约束、流程、证据策略、规则位阶、权限、风险、失败处理和输出契约。

SIR 主要表达机器可检查的结构/语义中间表示：类型化结构、身份锚定、关系、运算图、证明义务、证据快照、抽象层级、后端要求和可观察语义。

建议分层引用：
- SIR 不复制/重写权威规则正文，而以稳定 rule_ref + version + digest 引用；
- RuleProtocol 不取代 SIR 的结构类型、运算 DAG 和语义保持契约；
- 映射器必须显式报告丢失字段、语义弱化、未映射节点和需要人工处理的项目；
- 转换前后均执行 canonicalization、类型检查、规则适用性和 proof-obligation 检查；
- 编译/后端 lowering 需满足 `Observe(ObservedSIR) ≈ Observe(ExpectedSIR)`，若近似则必须声明误差模型和容差；
- 不可证明语义保持时拒绝执行或降级为仅建议输出。

## 7. 安全与可信边界

- LLM、外部文档、检索结果和工具输出均为不可信候选数据；
- 语义层不能签发身份、规则、权限或执行授权；
- 规则层不能把自然语言主张直接提升为机器事实；
- checker 与 solver 的关键逻辑应独立实现/复核，避免同源错误；
- capability 绑定主体、动作、资源、scope、结构版本、有效期、nonce 和请求 digest；
- 执行器必须检查 fencing token，且外部副作用系统需要具备幂等/条件写入或明确的不可原子化补偿边界；
- Readback 必须从真实目标系统独立读取；
- 超时、证据冲突、签名无效、checker 异常、授权不明和状态不确定均 fail-closed。

## 8. 当前基线映射

DEV-0.17 仅提供有限 DSL/P(S)/SIR/Proof Bundle、合成证据/治理/Permit、本地 Fake Provider、模拟 lease/fencing/readback/Saga/Outbox。其 13 表/102 字段传输仍为 OPAQUE_UNMAPPED。不能把它称为开放域中间件或生产版本。

研究分支路线图中提及的 PostgreSQL migration 001—022、OpenDomainPipeline、LocalScopeStore、ScopeExpansionDelta、EAG-PS 0.2、P(S) frame identity binding 等实现，必须逐个定位到源码路径、提交 SHA、依赖与测试后才能认定为可继承代码。

## 9. M1/M2 验收门

M1：
- 术语、对象模型、身份/任务/执行/资源约束无混淆；
- 结构关系、运算语义、变化和结果状态具有版本化形式定义；
- 至少覆盖反例：属性变化与身份变化、未知与否定、局域闭合与全域完备、不同最小表达等价、时态与动态正交；
- 对有限域结果明确声明边界。

M2：
- 新结构可登记而不污染已确证结构；
- scope 快照不可变；
- 新证据扩展触发影响分析和 proof revalidation；
- 未知/冲突/过期/撤销正确传播；
- 证明绑定范围、证据和规则快照；
- 独立 checker 拒绝伪造索引、错误签名和摘要错配；
- 不完整候选语言、超预算和无法判定时不伪造 PASS；
- 对局域结论严格禁止全域外推。

## 10. 明确未决研究问题

1. 七部分中关于四项性质的不同层级定义，如何与 P(S) 性质、结果呈现性质和全系统性质严格对齐？
2. “完备性”应分别定义为当前谓词语言中的定义完备、候选搜索完备、证据闭包完备、局域呈现空间完备还是运算覆盖完备？
3. 语义外延唯一与 P(S) 表达多样之间，如何定义规范化等价类？
4. 结构运算代数的最小公理集、组合封闭性和语义保持条件是什么？
5. 局域结构从同位阶应用锚定层到抽象本体层的继承、偏离和映射如何机械检查？
6. 对动态/时态绑定结构，核心条件缺失后的范畴异化是否可逆，如何表示历史身份连续性？
7. 关系约束 R(Sn) 如何进入多结构组合证明与增量影响分析？
8. Nmind/ThinkGraph/Event 的语义与传统 DAG/workflow 的差异，哪些属于本体语义，哪些属于调度实现？

这些问题未解决前，不应把系统宣称为完整通用结构计算器。
