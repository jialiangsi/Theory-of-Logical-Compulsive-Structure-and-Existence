# 开放域应用闭合：统一形式模型 V2

版本：2.0.0  
状态：规范性形式模型；作为 ODC 工程实现和验收的统一依据  
适用：NGM 新一代中间件  
依据：SRC-001《爱与存在——逻辑迫使性结构存在论》V1.0 第五、七部分；逻辑迫使性结构还原体系；算力思维架构；仓库既有 ODC V1、Locality、Scope、Relation、SIR 和 RuleProtocol 设计。

## 0. 唯一正确的目标定义

**开放域应用闭合（Open-Domain Application Closure）是：应用在开放、未知、持续变化的环境中，仅针对当前任务实际依赖的局域结构、关系、运算和证据，完成充分的结构还原、约束运算、验证及结果呈现；同时对局域边界之外的未知、未支持语义、证据不足、冲突和后续变化作出明确、可追踪、可恢复的处理。**

它不是对未知全域进行结构还原，不是全域穷尽，不要求所有对象、所有语义、所有关系或所有证据被预先发现和形式化。局域之外不属于当前任务依赖的内容，不得自动生成义务；当前任务真正依赖的内容不得被删去以制造“闭合”。

局域结构不是全域结构的残缺副本，而是由任务目标、指称、语义基底、必要依赖、证据、精度、适用边界和资源/观测限制共同确定的任务计算对象。

## 1. 开放环境与任务局域计算帧

开放环境：

`U=(U_O,U_S,U_E)`

- `U_O`：对象域，可增、删、变更身份或版本；
- `U_S`：语义域，可增加/撤销类型、谓词、关系、算子及其语义版本；
- `U_E`：证据域，可新增、更新、冲突、过期、撤销或改变可信状态。

一次任务的冻结局域帧：

`L_T=(I,G,S_L,R_L,O_L,C_L,E_L,V_L,B_L,A_L)`

- `I`：任务意图和请求指称；
- `G=S_target`：输出目标结构；
- `S_L`：本任务实际需要的局域结构及其身份/结构信息；
- `R_L`：本任务实际依赖的关系集合；
- `O_L`：本任务实际依赖的结构运算集合；
- `C_L`：局域边界、逻辑位阶、精度、适用范围、假设和限制；
- `E_L`：与任务声明、结构、关系和结论绑定的证据快照；
- `V_L`：语义、规则、类型、检查器、协议及运行时版本；
- `B_L`：观测、搜索、时间、内存、候选数、深度和终止预算；
- `A_L`：授权和执行策略（仅当任务涉及受控执行时适用）。

同一计算尝试中的局域帧不可静默变更。任何影响局域语义或证明有效性的变化必须产生新帧和显式增量变更记录。

## 2. 输出目标结构：任务闭合的锚点

`S_target=(S_intent,S_cond,S_path,S_result)`

四项分别是：
1. `S_intent`：意图及要求；
2. `S_cond`：必须满足的条件；
3. `S_path`：允许/要求的执行或推理路径；
4. `S_result`：结果类型、完成条件和验收标准。

四项必须分别表达，不得以一个自然语言 goal 字符串替代。只有四项在当前任务要求的精度上均稳定锁定，才标记全稳定锁定输出目标（SI-22）。未稳定的部分可以形成澄清、候选或局域假设状态，不得伪造为已锁定。

## 3. 统一底层元逻辑与结构还原

统一底层元逻辑不是入口预处理，而是贯穿结构、关系、运算、变化、结果和执行的规则系统。

`R_meta=(Reference,Scope,WellFormedness,Identity,CoreRequirements,CategoryBoundary,RelationValidity,OperationValidity,ChangeValidity,TargetRequirements,Correspondence,EvidenceStatus,Verification)`

### 3.1 身份、任务、执行三种约束分离

- `P(S)`：指定语义、层级、目标和候选语言中的结构核心身份要件；
- `P_id(S)`：结构身份约束及其证明；
- `P_task(S,G,C)`：任务目标对结构和结果的约束；
- `P_exec(S,O,C)`：具体操作、权限、执行环境和副作用约束；
- `R(S_n)`：参与结构之间关系成立的最小完备关系约束要件组。

参与结构必须先有独立身份绑定；关系证明不能反向循环定义参与结构身份。身份成立不推出操作获准，操作合法不推出目标已完成，执行回执不等于真实状态。

### 3.2 标准七步结构还原

机器可执行器必须逐步记录输入、候选、检查、证据、输出和未决原因：

1. 指称、语义基底、精度、逻辑位阶、目标锚定及无关范畴排除；
2. 生成候选核心要件；
3. 对候选执行双重否定/归谬、范畴异化、不可替代性和排他边界检查；
4. 正向与反向完备性检查，形成候选 P(S)；
5. 冗余和最小性检查，声明候选语言/论域/成本边界；
6. 语义命名及相对定义；
7. 锁定位阶、局域范围、适用条件、假设、可证伪条件和失效/更新规则。

候选生成（包括LLM）不是证明。证明必须由可复核的证明义务和独立 checker 支持；无法完成时保留 UNKNOWN/INCONCLUSIVE 等状态。

关系生态推演是后续可选阶段：只在任务依赖时触发，且参与结构必须先独立锁定。多结构同步还原、串行生态推演不得无条件混作同一分支。

### 3.3 五维预判与专项分支

五维预判彼此独立：
- 范畴逻辑；
- 静态/动态；
- 非时态/时态绑定；
- 常规标准/内嵌局限标尺/悖论冲突；
- 单结构/多结构串行/多结构同步。

静态/动态与非时态/时态绑定是正交维度。

专项分支必须包括暂时性局域本体、非判定性还原、悖论冲突、多结构同步。分支触发条件、允许步骤、附加证据、更新/失效条件必须登记；不得把所有场景强行压成常规七步的同一解释。

### 3.4 五维预判的机器契约与分支计划

五维预判必须作为独立于四元类/24细类分类注册表的任务前置契约，不得把两张分类表合并或互相替代：

`Preclassification=(TaskRef,ScopeId,ClaimRef,StructureRefs,Assessments,ProtocolMode,BranchContracts,VerifierRefs,Version)`

`Assessments` 必须按固定顺序覆盖五个正交维度：范畴逻辑、静态/动态、非时态/时态绑定、常规标准/内嵌局限标尺/悖论冲突、单结构/多结构串行/多结构同步。每项记录 CLASSIFIED/UNKNOWN/CONFLICT、候选值、理由和证据引用；UNKNOWN/CONFLICT 不得被默认值覆盖，也不得生成可执行的确定分支计划。

分支计划 `StructureReductionPlan` 是对既有标准七步还原和专项流程的确定性路由选择，至少绑定五维结果、参与结构、所需步骤、分支集合、关系约束引用和触发器引用。它不是 P(S) 证明，不是关系证明，也不等于还原执行成功。每个 assessment、证据、专项分支契约/触发器和参与结构还原证明必须由职责分离的 verifier 验证：preclassification verifier、evidence verifier、branch-contract verifier、participant-proof verifier。参与结构 P(S) 证明不得交给分支契约 verifier 代验；分支执行器/同步契约不得交给 assessment verifier 代验。失败/未知时不签发确定计划。

计划和五维预判摘要必须绑定任务、claim、局域 scope、对象/语义/证据快照及签名目标契约。结构引用必须属于局域对象域和任务身份目标；证据引用必须属于冻结证据快照；关系引用必须对应局域关系约束；临时本体、时态和内嵌标尺分支必须绑定相应边界契约。该机制只决定当前任务所需分支，不扩展全域义务。分支计划必须显式保留 opposition/temporary-local/protocol/paradox/relation/synchronization/shared-base/reducer 等契约引用，以及参与结构 P(S) 证明绑定；不能把这些不同语义的引用压成同一种 trigger。验证职责严格分离：assessment、evidence、branch contract、participant P(S) proof 分别由各自 verifier 负责。悖论冲突分支在专用形式协议未实现前返回 UNSUPPORTED（应用闭合映射为 UNDECIDABLE），不得因为触发器引用可验证就生成可执行计划。

`StructureInformationTaxonomyRegistry` 的四元类/24细类和五要素必要性评估继续独立运行：五维预判负责“选择哪一种还原/约束分支”，四元类/24细类负责“当前结构信息属于哪些类型”，五要素负责“当前目标需要哪些结构要件”。三者必须通过 task/scope/structure/evidence digest 绑定，不得互相替代。



非判定性分支必须区分 M3 的两个职责：仍保留核心身份检查（`m3_identity_checks_enabled=true`），只关闭 M3 补集穷尽性（`m3_complement_exhaustiveness_enabled=false`）。不得把“非判定性”解释成完全取消 M3 身份核验。该语义与既有 `locality.bind_reduction_branch_meta_logic` 保持一致。
## 4. 结构信息分类和五要素

四个元类、24种细分类是正交结构信息维度，不是互斥单枚举，也不是五维预判的替代品。分类结果应绑定结构、任务、局域 scope、来源版本和证据。

四元类：
1. 位阶维度；
2. 逻辑层级维度；
3. 时态/动态维度；
4. 计算适配维度。

24个类型沿用 `structure_information_taxonomy.py` 的 SI-01…SI-24 稳定标识。类型 registry 还必须逐步补足适用条件、允许组合、分支触发、必要性检查、排除规则、证明义务和失效条件。

结构五要素：
1. 主体完整逻辑边界/P(S)；
2. 内在规则构成；
3. 本身特质呈现；
4. 位格；
5. 事实/事态关系。

第1项是身份锚点；第2—5项按当前目标的必要性补全，不得机械地要求每个任务全部填充。每个要素应有 REQUIRED / OPTIONAL / IRRELEVANT / UNKNOWN / CONFLICT 等任务相对状态和选择理由。

## 5. 任务相关关系和 R(S_n)

只将当前任务实际依赖的关系纳入关系义务集。关系登记至少包括：关系类型、方向/基数、参与结构身份引用、逻辑位阶、局域范围、语义版本、R(S_n) 要件、证据、证明义务、checker、状态和失效传播规则。

关系的候选生成、前置条件 READY、语法类型正确，都不等于关系已证明。只有关系语义有正式验证器且其证明/证据检查通过，才允许标记 PROVEN/SATISFIED。必要但未形式化的关系应阻断依赖它的结论并呈现 UNKNOWN/INCONCLUSIVE；不依赖它的其他局域任务继续运行。

13种生态关系分别登记。第14项“逻辑绝对领域”保留为独立位阶项，不得未经独立形式化就作为普通同位阶关系边。

## 6. 任务义务清单和闭合判定

定义任务义务清单：

`M_T=(ManifestVersion,TaskRef,ScopeDigest,TargetDigest,RequiredObligations,GeneratorVersion,SourceBindings)`

每项义务至少含：
`(ref,dimension,kind,required,depends_on,evidence_refs,reason_code,applicability,semantic_version,proof_requirement)`

义务清单由受信任的任务规划/规则生成器产生，或由授权主体明确批准；执行器不能只根据调用方临时传入的 obligations 推断“全部任务义务”。Manifest 必须规范化、完整摘要并绑定任务、scope、target、规则版本。实际义务集合与 manifest 必须精确匹配；缺项、多项、变更、依赖或证据引用变化都必须改变摘要或导致拒绝。

每项必需义务状态：
`SATISFIED, UNKNOWN, CONFLICT, INVALID, OUT_OF_SCOPE, RESOURCE_LIMIT, UNDECIDABLE`

`NOT_REQUIRED` 只适用于经过任务相关性判定并记录理由的非必需义务，不能用来绕过必需义务。

分层闭合：
- Target closure：目标四要件已按任务精度处理；
- Boundary closure：局域边界/快照/预算已冻结；
- Structural closure：实际依赖结构的身份与还原义务有明确结果；
- Relation closure：实际依赖关系有明确结果；
- Operation closure：实际依赖运算的语义、前后置条件和副作用约束有明确结果；
- Evidence/proof closure：关键证据、依赖、证明和checker状态被绑定；
- Presentation closure：产生唯一规范化结果呈现；
- Change closure：变化策略和影响分析机制明确；
- Execution closure：仅在要求真实执行时，授权、执行、readback及后置验证完成。

`ApplicationClosed(L_T)` 当且仅当：
1. 局域帧及义务 manifest 有效且冻结；
2. manifest 所列所有必需义务均存在，实际义务集合与manifest一致；
3. 依赖引用完整、无环，必需依赖关系合法；
4. 每项必需义务都有明确终态；UNKNOWN/CONFLICT等可以是已正确处理的终态，但不能被伪装为成功；
5. 规范结果呈现、scope绑定和完整摘要可独立重算；
6. 越界策略、变化策略及适用范围均明确。

`DeterministicApplicationClosed(L_T)` 是更严格子集：所有必需义务均 SATISFIED，关键输入/规则/证据/版本/预算冻结，无关键冲突，且在声明的确定性策略下结果可重现。

因此：
`DeterministicApplicationClosed => ApplicationClosed`
反向不成立。

应用闭合表示当前任务被正确、完整地处理，不等于必然得到成功答案；UNKNOWN、CONFLICT、OUT_OF_SCOPE、RESOURCE_LIMIT、UNDECIDABLE 可构成诚实的已处理结果。缺少必需义务则不闭合。

## 7. 越界策略的可执行语义

当任务依赖被识别为局域帧之外时，必须产生结构化越界事件，不得静默扩展 scope：

- `REPORT_OUT_OF_SCOPE`：保留当前帧，输出 OUT_OF_SCOPE 结果；
- `REQUEST_SCOPE_EXPANSION`：产生扩展请求（新增对象/语义/证据/预算及原因），当前执行不擅自扩展；经批准形成新帧后重算；
- `REJECT_OUT_OF_SCOPE`：拒绝当前请求，结果标记拒绝/不适用，且不得宣称确定性成功。

三种策略必须影响执行状态和呈现，不仅写入 digest。

## 8. 规范结果呈现

`Presentation=(Kind,Payload,Scope,Preconditions,Evidence,Status,Trace,Certificate,ChangePolicy)`

每条路径唯一规范化呈现。唯一性针对冻结输入的规范结果，而不是强制单一事实答案。Payload 可为答案、局域结构、范畴集合、候选、UNKNOWN、CONFLICT、INCOMPLETE、OUT_OF_SCOPE、INVALID、RESOURCE_LIMIT、UNDECIDABLE或执行状态未知。

完整摘要必须覆盖：
- contract与manifest完整规范化内容；
- 每项义务的全部字段（含 depends_on、evidence_refs、reason_code、适用条件和版本）；
- scope/target/rule/evidence快照；
- 状态、未决项、越界策略、资源消耗、trace和certificate/checker标识。

Digest 只能证明内容绑定和完整性，不能单独证明事实真实性或语义正确性。证据可信性、proof validity和checker correctness必须分别验证。

## 9. 三轴增量闭合

对象域、语义域、证据域任一变化都生成不可变 delta：
`Delta=(BaseFrameDigest,NewFrameDigest,Axis,Added,Changed,Removed,Revoked,Reason,Actor,Time)`

处理：
1. 验证 delta 来源、基帧和新帧；
2. 根据依赖图计算受影响义务的传递闭包；
3. 只重算受影响的任务局域依赖；
4. 重验对应 P(S)/P_id、R(S_n)、操作和证据证明；
5. 保留旧帧、旧结果和旧证书，并限制其适用范围；
6. 输出新呈现及与旧结果的差异。

新对象不自动推翻旧对象身份；语义变化可能改变表达能力和最小性边界；证据撤销必须沿依赖图传播。任何变化都不得让旧证书无声地适用于新scope。

## 10. 执行闭合与安全边界

执行闭合只在任务要求副作用或真实执行时纳入。至少区分 P_exec、授权决策、执行器能力、幂等键、执行前条件、执行后真实 readback、后置条件、补偿/恢复和审计。命令返回成功不等于现实状态已达成。

SIR 承载结构/运算语义和证明义务；RuleProtocol治理请求规则、权限和执行生命周期。二者分离但通过受信任绑定交互。LLM候选生成不拥有签发证明、提升证据等级、授权或直接执行的权限。

## 11. 资源和终止

所有搜索/还原/关系推导/组合运算都受任务预算约束。必须显式处理超时、深度、候选数、内存、循环、checker预算和外部依赖不可用。资源不足是结果状态，不得伪装成UNKNOWN事实或成功。

依赖图遍历必须采用可控迭代算法或明确深度限制，避免递归栈耗尽。每次计算保留终止原因和已消耗预算。

## 12. 形式化和验收边界

必须分别验证：
- 结构身份与分类的语义可靠性；
- 关系证明与R(S_n)可靠性；
- 操作语义及结构变换的语义保持；
- 规范呈现全定义性与唯一规范化；
- 依赖/证明图完整性和独立checker；
- 终止性/资源边界；
- 增量更新可靠性与旧scope隔离；
- 最小性证书在声明语言/论域/成本范围内有效。

有限候选语言下的最小性不得冒充开放域全局最小性。未完成的证明必须明确标为设计义务或未验证，不得由测试通过替代数学证明。

## 13. 本模型的非目标

- 不穷尽未知全域；
- 不要求所有关系类型全部形式化；
- 不要求所有24种结构信息类型同时出现在每个任务；
- 不把四值证据状态当作对象本体范畴；
- 不将SIR与RuleProtocol合并；
- 不把当前Alpha验收等同生产GA；
- 不把“输出一个状态”与“成功确定答案”混同。


## 3.5. Verified reduction-plan to kernel binding

The verified five-axis plan is translated through the existing `locality.select_reduction_branch` and `bind_reduction_branch_meta_logic` gates into a typed `MetaLogicContext`. The adapter preserves each applicable branch decision; temporary-local and multi-structure branches are independently checked and may compose under the classical protocol. NON_DECISIONAL combined with temporary-local, multi-structure, or binary-opposition branches remains UNSUPPORTED until a formal composition proof exists. PARADOX_CONFLICT remains UNSUPPORTED. The resulting binding is applied to Nmind only when target and scope match, and its plan/binding digests are appended to the Nmind trace. This adapter does not reimplement the seven-step reducer or the Nmind kernel.

