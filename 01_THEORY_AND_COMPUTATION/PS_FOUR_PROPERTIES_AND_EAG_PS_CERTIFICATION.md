# P(S) 存在性、完备性、最小性与唯一性：理论—算法—证书统一规范

版本：0.2.0-draft；适用：NGM / 下一代 LCSE 中间件。

依据：
- 用户提供的 DEV-0.17 工程归档内 `vendor/v4_1_0/reference_sources/“逻辑结构运算体系”的核心本质解构——修订整合版.pdf`，SHA-256：`30f9802ae46b87e30abb5a1cc9af0831c512a129725016802af6ac262ac76e9f`；
- 同一归档内 `docs/LCSE_前八次解构与计算理论_V0.9.txt`；
- 《LCSE 逻辑迫使性 AI 中间件流程机制与工程实现设计 V2.0》PDF，位于归档 `vendor/v4_1_0/reference_sources/`，SHA-256：`7abadc458f0aaac7e8dd72006e972fed6aa7faeac9cda601d62b9e94aeb47b73`；
- 当前仓库 `eag_ps.py`、`locality.py` 及对应测试。

本文是工程语义规范，不把数学对象存在性、候选提取算法正确性和现实对象事实真实性混为一谈。

## 1. 理论对象与评价框架

固定评价框架：

`F = (W, L, P, M, ≡, A)`

其中 W 是当前评价范围内的候选对象全集，L 是允许的形式语言，P 是允许使用的结构谓词/公式集合，M 是谓词解释与赋值模型，≡ 是目标结构同一性关系，A 是适用范围、类型、上下文、精度及可接受性条件。

对固定目标结构 S：

`I_S = {x ∈ W | x ≡ S}`

任一谓词 p 的扩展为 `Ext(p)={x∈W | M(p,x)=TRUE}`；谓词集合 Γ 的合取扩展为 `Ext(Γ)=⋂{Ext(p)|p∈Γ}`。

P(S) 表示问题不是“收集尽可能多的属性”，而是在明确 F 下寻找允许的谓词集合 Γ，使 `Ext(Γ)=I_S`，再分别判断冗余性、基数最优性和表达等价关系。F 未固定、目标同一性标准未固定或谓词解释未固定时，不得给出脱离范围的完备性、最小性或唯一性结论。

## 2. 第4部分：存在性

### 2.1 数学含义

P(S) 的存在性询问：对固定 S 和评价框架 F，是否存在允许谓词子集 Γ⊆P，使：

`I_S = ⋂ {Ext(p) | p ∈ Γ}`

即目标结构的同一性集合能否由当前允许谓词语言中的谓词扩展之交表示。

这与自动提取算法是否找到该集合是两个不同问题：
- 数学存在性：是否存在这样的 Γ；
- 算法发现性：给定数据、候选生成器和预算，算法是否找到 Γ̂；
- 算法正确性：Γ̂ 是否确实满足定义。

算法失败不能反向否定数学对象存在；算法输出候选也不能自动证明候选正确。

### 2.2 平凡表示与工程可解释性

若语言允许直接使用目标同一性谓词 I_S(x)，则 Γ={I_S} 构成平凡完备表示。这只说明可定义性，不说明核心结构已被解释。工程候选语言必须排除或明确标记黑箱谓词、无意义恒真谓词、无独立判定依据的谓词，以及适用范围/粒度/语义版本不明确的谓词。

EAG-PS 当前冻结的 EQ/NE/EXISTS 有限原子语法，是一个明确受限的工程语言，不等于所有可能的结构谓词语言。

### 2.3 有限表示结论

若存在有限完备表示 Γ₀，反复删除不影响 Ext(Γ)=I_S 的冗余谓词，因集合有限，删除过程必然终止，得到有限不可约完备表示。该证明不能推出任意无限完备表示都包含有限完备子集。工程系统必须对具体结构实例验证是否存在当前语言下的有限可执行表示。

## 3. 第5部分：最小性

最小性至少分为两种，不得混用。

**包含意义的不可约性**：Γ* 不可约完备，当且仅当 `Ext(Γ*)=I_S`，且对任意 p∈Γ*，`Ext(Γ*\{p})≠I_S`。它表达不能删除当前集合中的任何谓词而仍保持完备；该性质相对于固定 F、谓词粒度和允许表达成立，不表示该谓词在所有可能语言中都不可替代。

**基数意义的最小性**：令 `N={Γ|Γ⊆P 且 Ext(Γ)=I_S}`。若 N 非空，则在标准集合论框架下，允许完备表示的基数集合具有最小基数。最小基数表示满足 `|Γ_min|=min{|Γ||Γ∈N}`。最小基数表示不一定只有一个。

不可约不等于最小基数。例如 {A,B} 与 {C} 可能都不可约且完备，但若 C↔A∧B，则后者基数更小。

工程必须分别报告：
- `INCLUSION_MINIMAL`：当前集合中任一谓词均不可删除；
- `MINIMUM_CARDINALITY_WITHIN_FROZEN_FINITE_LANGUAGE`：在完整枚举的冻结有限语言中达到最小基数；
- `MINIMUM_CARDINALITY_WITHIN_GENERATED_CANDIDATES`：只在不完整候选子集中达到最小基数；
- `SEARCH_BUDGET_EXCEEDED`：未完成搜索，不得宣称最小；
- UNKNOWN/CONFLICT：证据状态不支持二值求解，不得强行转成 FALSE。

有限语言最小不等于开放域、未来扩展语言或全部现实表达中的全局绝对最小。

## 4. 第6部分：唯一性

必须分开三个层次。

1. **语义同一性集合唯一**：固定 W 和 ≡ 后，I_S={x∈W|x≡S} 由集合外延性唯一。该结论针对固定评价框架，不代表现实语义边界可脱离锚定自动确定。
2. **完备表示的语义等价类唯一**：若 Ext(Γ₁)=I_S 且 Ext(Γ₂)=I_S，则 Ext(Γ₁)=Ext(Γ₂)，两组表示在当前框架下语义等价。唯一的是同一性扩展及其语义等价类，不必然是具体谓词列表。
3. **语法表达不必唯一**：不同谓词组合可能具有相同扩展；不同最小表示也可能并存。工程可通过固定谓词命名、排序、规范化、等价替换和确定性 tie-break 产生可重复编码，但这属于工程规范化唯一性，不是数学上证明所有可能最小表示只有一个。

当前 EAG-PS 证书保留 all_minima，并区分语义扩展在固定框架下唯一、最小语法表示是唯一还是多个、全部被发现的最小表示数量。若候选生成不完整，只能对已生成候选集谈语法最优解数量。

## 5. 第7部分：四项性质的逻辑依赖

1. 存在性：允许语言中是否有完备表示；
2. 完备性：具体 Γ 是否满足 Ext(Γ)=I_S；
3. 最小性：在完备表示基础上消除冗余或最小化基数；
4. 唯一性：固定框架下语义扩展是否唯一，以及不同表达是否等价。

依赖顺序是研究顺序，不意味着四个命题等价：存在性提供完备表示的可能；完备性判定具体表示是否正确；最小性只能在完备表示上讨论；唯一性不能替代最小性；最小性不能替代完备性；算法提取成功不能自动证明四项性质全部成立。

## 6. EAG-PS 工程映射与证书边界

| 数学/理论对象 | 工程对象 | 当前可声明范围 |
|---|---|---|
| F 中的有限 W | universe | 调用方明确给定的有限对象集 |
| 目标同一性扩展 I_S | target | 当前任务中被锚定的目标对象集合 |
| 允许谓词语言 | GRAMMAR_VERSION + schema/constants | 当前冻结的 EQ/NE/EXISTS 原子子集 |
| 候选生成完整性 | CandidateManifest | 只对冻结 grammar/schema/constants/budget |
| 谓词解释 | truth_table | 对声明 universe 全定义；UNKNOWN/CONFLICT 阻断二值证明 |
| 存在性 | PSStatus + 搜索结果 | 完整枚举与不完整生成严格区分 |
| 完备性 | negative_witnesses + target 全满足 | 双向扩展相等，范围限于声明 universe |
| 最小性 | minimum_cardinality + all_minima | 仅在冻结有限语言或已生成候选集 |
| 唯一性 | property_semantics | 语义扩展唯一；语法最小表示可唯一或多个 |
| 独立验证 | check_ps_certificate | 独立重算候选资格、位掩码覆盖、最小基数、全部最小解和性质摘要 |

求解预算 max_search_combinations 是独立于候选生成预算的第二道预算。预算耗尽时返回 SEARCH_BUDGET_EXCEEDED，不得用部分枚举结果声称最小性。

若候选生成不完整且当前候选中没有解，状态必须是 `NO_REPRESENTATION_FOUND_IN_GENERATED_CANDIDATES`，不得误报 `NOT_FINITE_DEFINABLE_IN_LANGUAGE`。只有冻结语言确已完整枚举且穷尽搜索无解，才允许报告当前冻结语言内未找到完备表示；此时生成 `LCSE-EAG-PS-NONEXISTENCE/0.1.0` 负证书，由 `check_ps_nonexistence_certificate` 使用独立位掩码可达性检查器验证全子集不可覆盖。

证书中的 evidence_refs 是证据谱系绑定，不代表 EAG-PS 求解器自行验证了外部来源真实性。证据真实性仍由 EvidenceGraph、EvidenceVerifier 和撤销机制负责。

## 7. 与完整结构运算体系的关系

P(S) 属于结构身份/核心要件机制，不等于完整结构运算体系。运行时必须继续分别处理：
- P_id：本次运算必须保持或按显式身份策略改变的身份条件；
- P_task：目标结构和本次任务必须满足的条件；
- P_exec：当前环境、权限、参数、资源和执行前提；
- R(S_n)：结构之间的关系及关系成立条件；
- 领域操作语义、前置/后置条件、读写集、副作用和资源预算；
- 结构变化、身份连续性、类别异化、目标对应和结果回读。

统一底层元逻辑必须贯穿 IDENTIFY、REDUCE、RELATE、CONSTRAIN、INFER、PROJECT、TRANSFORM、EVOLVE、COMPOSE、VERIFY、LIFECYCLE、EXECUTE 全链路，而不是仅在 P(S) 提取时运行一次。

身份已识别不等于执行条件齐全；候选结构合规不等于授权；授权不等于执行成功；Provider 回执不等于目标真实状态，必须由独立 readback 和结构复核闭环。

## 8. 局域证明和开放域适用范围

开放域至少有对象域、语义域、证据域三个独立变化轴。每一项 P(S) 结论和证书都必须绑定局域 scope：目标、锚点、论域快照、目标契约、语义版本、规则版本、证据快照、精度、假设及其 digest。

新增对象不自动扩大旧证明覆盖范围；规则/语义、关键依赖、假设或证据撤销变化会使相关证明对新 scope 失效。旧证明可以保留为旧 scope 的历史结论，但不能迁移冒充新 scope 证明。参数化证明复用仍需新实例验证。

局域结果可为确定呈现、局域结构、范畴集合/候选集合、信息不全、冲突、不可判定、越界、非法或资源不足。UNKNOWN 不等于 FALSE；CONFLICT 不等于 TRUE；资源不足不等于 UNSAT。

结构还原专项分支必须显式触发：
- 暂时性局域本体：要求可观测边界、最大收敛边界、可证伪条件、更新策略和失效条件；
- 非判定性：仅限锁定单一目标身份，不要求补集穷尽；M1/M2 和 M3 核心身份检查仍生效；
- 悖论冲突：保留原命题和冲突拓扑，不做任意真值修补；
- 多结构同步：参与结构先独立锁定，再验证必要关系及关系约束；
- 静态/动态与非时态/时态绑定是正交轴。

locality.py 当前实现的是 scope 绑定、结果分类、证明影响保守分类和分支触发守卫；它不是自动完成七步还原的通用推理器，也不是开放域全知证明器。

## 9. 当前实现与未完成边界

已实现并由测试覆盖：冻结有限语言下 EAG-PS 候选生成、四值真值表、最小基数搜索与独立证书重算；不完整候选生成与完整冻结语言的结论范围区分；独立最小搜索组合预算；证书对四项性质摘要、全部最小表示和搜索预算的绑定；完整冻结语言无解时的独立负证书；硬资源边界（256 schema 字段、4096 常量、10000 候选、4096 universe、200 万 truth-table cells、100000 搜索组合、100000 DP 状态、200 万 DP transitions、1000 万覆盖运算、100 万最小见证引用、32 MB 证书 payload）；详细 checker 状态 PASS/FAIL/INCONCLUSIVE_EVIDENCE/INCONCLUSIVE_RESOURCE_LIMIT；LocalScope、证明影响分类、还原专项分支守卫。

尚未实现为普遍能力：任意谓词语言中的 P(S) 可定义性判定；无限/开放对象域上的全局完备性与全局最小性算法；通用等价证明器和任意表达式规范化；由自然语言自动得到可信目标同一性关系；自动证明现实对象的客观本体属性；超出当前 DSL/证据/后端能力的完整结构运算。

任何输出都必须携带范围和版本，不得将当前有限域证书外推为开放域全域定理。


## 10. P_id 与 OpenDomain 运行时集成状态（2026-12-23）

EAG-PS 不再只是独立的有限求解器/证书模块。当前 NGM 研究分支已把有限域 P_id 身份锁接入 identity-required 的 `OpenDomainPipeline.run_scoped` 路径：

- `EvidenceBackedPSReductionSourceResolver` 从已验证的证据快照和签名身份目标契约建立结构投影；
- `SnapshotPSReductionProjector` 生成冻结候选语言、对象域和真值表；
- `PSIdentityReductionService` 调用 EAG-PS 生成与独立检查证书，并签发签名 P_id receipt；
- `OpenDomainRunResult` 返回 `LOCKED_WITHIN_SCOPE` 及 typed `PIdIdentityProofBinding`，绑定目标、proof、receipt、EAG-PS certificate、identity contract、scope 和 checker；
- durable run journal 持久化同一绑定；恢复时重建并核对 proof record、receipt、certificate、contract、scope 和 checker 字段；
- `ProofTargetContract.required_identity_target_refs` 将必须执行 P_id 锁定的目标集合纳入签名；PostgreSQL scope resolver 检查锁定开关、精确目标覆盖和生态关系参与者身份覆盖。

当前自动化基线：NGM CI run `51343789574`，Python 3.11/3.12/3.13 各 713 passed / 3 skipped，PostgreSQL 16 tenant-RLS/store integration 50 passed。测试覆盖三谓词微服务部署有限域最小核心、真实 evidence-backed P_id reducer 接入 OpenDomainPipeline、typed result binding/journal recovery、签名 identity-target authority 和 PostgreSQL target-contract round-trip。

**仍然明确未完成：**

1. P_id EAG-PS certificate 尚未成为 generic `ProofCertificateV2` DAG 内的 typed identity node；当前以独立 EAG-PS certificate + signed receipt + typed OpenDomain binding 组合。
2. P_id/OpenDomain 的真实集成测试目前使用 in-memory stores；PostgreSQL P_id/contract stores 和运行时 composition 已分别测试，但尚未在一个完整端到端 PostgreSQL run 中贯通。
3. 三谓词 deployment P(S) 最小核心测试尚未与完整 OpenDomain demo 合并。
4. 当前结论仍只对冻结有限候选语言、对象域、语义解释、证据快照、scope 和预算成立；不表示任意谓词语言可定义性、开放对象域全局最小性或现实世界全局完备性。

P_id 通过不推出 P_task、P_exec、R(S_n) 或执行后置条件成立。它只回答声明范围内的结构身份锁定义务。Alpha 验收边界见 `02_ARCHITECTURE/NGM_ALPHA_ACCEPTANCE_CRITERIA_V1.md`。


## 11. EAG-PS persistence replay and OpenDomain proof composition (2026-12-23)

The current implementation now verifies EAG-PS certificates after durable JSON persistence:

- JSON arrays/lists are normalized into the immutable tuple representation used by the EAG-PS certificate grammar before independent checking. Certificate hashes, candidate manifest, universe/target, truth table, minimum sets and negative witnesses are still independently recomputed and checked.
- Positive and non-existence certificates both have JSON round-trip replay tests.
- P_id identity records are compared by canonical serialized content after durable readback, avoiding false mismatch between tuple and list representations while preserving content-address/digest validation.
- The three-predicate deployment test traverses the evidence-backed projector and EAG-PS solver/checker inside the PostgreSQL-backed OpenDomain runtime. It confirms minimum cardinality 3 only within the frozen candidate language, finite witness universe, scope, precision, rule snapshot, evidence snapshot and declared budgets.
- The resulting P_id certificate is wrapped in a typed `P_ID_IDENTITY` `ProofCertificateV2` node and independently replayed before the OpenDomain result is returned and again during recovery.

Verified CI SHA `a105417f100ac72d76caa132b604f050279cc6e6d7751df989922bb7a3f56141`, run `51358034017`: Python matrices each 719 passed / 3 skipped; PostgreSQL 16 integration 51 passed.

The proof remains local and finite. It does not establish universal predicate-language completeness, global open-world ontology discovery, or automatic truth of P_task, P_exec or ecological relations.


## 12. Deterministic three-predicate OpenDomain demo (2026-12-23)

The bounded P_id demonstration is now operator-runnable at `examples/nextgen/deployment_identity_open_domain_demo.py`. It freezes the evaluation timestamp and uses fixed demo-only Ed25519/HMAC keys, then emits a JSON trace for the four-object witness universe, three necessary predicates, twelve evidence-backed claims, minimum cardinality 3, three negative witnesses, signed receipt, typed P_id compositional proof node, OpenDomain candidate admission and idempotent recovery.

The demo's local stores are ephemeral SQLite/in-memory. PostgreSQL tenant-RLS durability is validated separately by the PostgreSQL 16 E2E test, which executes the same three-predicate deployment witness case.

Evidence snapshot APIs now accept explicit aware timestamps, and OpenDomain scoped execution propagates the caller's evaluation time through snapshot creation and replay. This keeps evidence expiry/status evaluation consistent with the frozen proof scope; an actual later replay beyond expiry still changes evidence status and fails closed.

Latest green CI: SHA `31aaafbb7b884d8ce254bb128a28bc7937774117537fde9ef49be288b5727e0f`, run `51361862154`: Python matrices each 721 passed / 3 skipped; PostgreSQL 16 integration 51 passed.

This is finite local P(S), not universal predicate-language completeness or arbitrary open-world ontology discovery. Next: P_task/P_exec operation admission and scope/evidence change revalidation.


## 13. P_id proof reuse as an identity constraint for operation admission

The bounded deployment demo now passes the signed P_id receipt and `P_ID_IDENTITY` compositional certificate into `StructuralRuntime`. An evidence adapter independently replays the node and returns TRUE only when the receipt, identity contract, frozen evidence projection and EAG-PS certificate verify.

This P_id identity result is consumed as an identity constraint; it does not collapse P_task or P_exec into P_id. The operation demo separately evaluates task preconditions and execution-environment constraints:
- identity-preserving proposal accepted as candidate;
- task failure rejected;
- execution-environment failure rejected;
- identity-breaking output rejected under PRESERVE;
- accepted candidate remains non-executable and unauthorized.

Latest green SHA `8b4c0e9f1bc77e08149181628a8da494a5e739bc5aac030bd77613dbe8320d45`, CI run `51362994453`: Python matrices each 721 passed / 3 skipped; PostgreSQL 16 51 passed.

The next boundary is scope/evidence change and revalidation; the P_id certificate remains valid only for its frozen finite scope.
