# NGM 工程单元统一注册表 V1

版本：1.0.0  
用途：中断恢复、工程进度事实管理、最终整合无遗漏控制。  
事实原则：每次恢复先查GitHub API pushed_at、研发分支HEAD、提交父链、变更文件和最新Actions；代码/测试优先于过期状态文档。此表不是远端事实替代品。

## A. 阶段边界

- **ODC阶段**：开放域应用闭合——任务实际依赖的局域结构、关系、运算、证据、结果和变化得到正确处理；不做未知全域穷尽还原。
- **SCO阶段**：完整结构运算组织算法——五要素、S_target、事态、瞬时/非瞬时、Nmind、ThinkGraph、路径规划、学习记忆库。
- SCO依赖ODC稳定接口，但不得与ODC收尾混成一个不可管理的大单元。

## B. 单元成熟度定义

`DEFINED -> FORMALIZED -> IMPLEMENTED -> TESTED -> INTEGRATED -> ACCEPTED`

状态不得跳级。BLOCKED、PARTIAL、NOT_STARTED、NOT_REQUIRED_FOR_TASK是并行标记。测试通过不等于形式证明；代码存在不等于集成；CI通过不等于生产验收。

## C. ODC工作单元

| ID | 单元 | 既有资产 | 必须完成的交付 | 依赖 | 初始判断 |
|---|---|---|---|---|---|
| ODC-00 | 理论和应用闭合规范 | ODC V1、局域还原、运行规范、SRC-001 Part V/VII | V2形式模型、理论映射、非目标和验收口径 | — | V1已有；V2本次新增 |
| ODC-01 | 局域计算契约/义务manifest/闭合判定 | application_closure.py、locality.py、open_domain_scope.py | manifest完整绑定、依赖图、越界策略执行、完整presentation摘要、资源安全 | ODC-00 | PARTIAL；现有测试通过但关键契约缺口待修 |
| ODC-02 | 结构信息类型注册和必要性检查 | structure_information_taxonomy.py、model.py | 四元类/24类正交组合、五要素必要性、触发/边界/证据/证明映射 | ODC-00 | 基础registry已实现；语义决策PARTIAL |
| ODC-03 | 标准七步结构还原执行器 | locality.py、EAG-PS、DSL | 阶段化执行、专项分支、候选/证明分离、轨迹、反例和checker | ODC-00/02 | PARTIAL |
| ODC-04 | P(S)/P_id局域证明契约 | eag_ps.py、ps_identity.py、SIR adapter | 任务语言边界、最小性声明、独立重放、身份变更策略 | ODC-03 | PARTIAL |
| ODC-05 | 局域关系语义/R(S_n)证明内核 | relation_semantics.py、ecological_relation_semantics.py | 关系注册、参与结构身份绑定、关系证明义务、状态和失效传播 | ODC-02/03/04 | PARTIAL；关系逐类实现 |
| ODC-06 | 结构运算运行时 | operations.py、runtime.py、ThinkGraph、RuleProtocol | P(S)/P_id/P_task/P_exec/R(S_n)分离执行、组合、演化、前后置条件 | ODC-03/04/05 | PARTIAL |
| ODC-07 | 唯一规范呈现和验证闭环 | locality.py、proof/certificate、readback | Presentation全字段、独立checker、真实readback、失败状态保留 | ODC-01/04/05/06 | PARTIAL |
| ODC-08 | 三轴增量闭合 | open_domain_scope.py、proof_revalidation.py、PG stores | 影响图、局部重算、证书重验、旧scope保留、撤销传播 | ODC-01/07 | PARTIAL |
| ODC-09 | 目标/任务生命周期 | Event、ThinkGraph、TargetStructureContract | S_target、目标变化delta、重规划、结果与readback绑定 | ODC-01/06/07 | PARTIAL |
| ODC-10 | 跨领域对抗验收 | tests/nextgen、examples | 多场景、边界、未知、冲突、变化、恶意输入、资源耗尽 | ODC-01..09 | NOT_ACCEPTED |
| ODC-11 | Alpha运行验收 | Compose、PostgreSQL、API | 可部署运行、健康检查、运维和恢复验收 | ODC-01..10 | NOT_ACCEPTED |

## D. SCO结构运算组织单元（ODC之后）

| ID | 单元 | 交付 | 依赖 |
|---|---|---|---|
| SCO-01 | 五要素必要性引擎 | 任务相关五要素状态、理由和证据映射 | ODC-02/03 |
| SCO-02 | S_target稳定器 | 意图/条件/路径/结果四项独立状态、全稳定锁定和澄清 | ODC-01/09 |
| SCO-03 | 事态结构模型 | Event类型、状态变化、事实/描述区分、时间维度 | SCO-01/02 |
| SCO-04 | 瞬时/非瞬时生命周期 | 状态机、checkpoint、恢复、幂等、readback和补偿 | ODC-08/09 |
| SCO-05 | Nmind执行内核 | 类型化输入/算子/输出、约束和证明 | ODC-06, SCO-01 |
| SCO-06 | ThinkGraph组织和路径规划 | 依赖图、候选路径、资源估算、选择、重规划 | SCO-03/04/05 |
| SCO-07 | 学习与知识/算法记忆库 | 领域算法归纳、验证、审批、隔离、版本、自完善 | ODC-01/02/07, SCO-05/06 |
| SCO-08 | 完整结构运算集成验收 | ODC+SCO+SIR+RuleProtocol+执行回读集成版本 | ODC全部、SCO-01..07 |

## E. 最终版本整合清单

最终集成不得仅按目录合并，必须按依赖图组装并逐项给出代码/测试证据：
1. 元逻辑和结构还原；
2. 结构信息分类和五要素；
3. 目标四要件及目标生命周期；
4. P(S)/P_id；
5. 关系/R(S_n)；
6. P_task/P_exec；
7. 结构运算及结构变化；
8. Nmind；
9. ThinkGraph/路径规划；
10. Event/瞬时非瞬时；
11. 证据、proof、checker、certificate；
12. 三轴增量和版本化；
13. SIR/语义保持；
14. RuleProtocol/授权；
15. 执行、readback、补偿；
16. 知识和算法记忆库；
17. Presentation/审计/可观测性；
18. 部署、安全、性能、备份恢复和生产验收。

## F. 中断恢复协议

1. 先查远端repo metadata的pushed_at和default branch。
2. 搜索并确认唯一研发分支；查分支HEAD及最近提交列表。
3. 查询该HEAD对应Actions和jobs。
4. 对比最近工程checkpoint文档、work-unit ledger和实际变更文件。
5. 以真实代码和测试为事实，更新文档滞后项。
6. 只推进第一个未完成且依赖满足的工程单元；不得重新实现已验收单元。
7. 每次提交更新本注册表、ODC/SCO单元状态、测试证据、当前HEAD和下一项。
8. 只操作唯一授权仓库；禁止触及其他两个仓库。


## G. Live checkpoint 2026-12-26

- Branch: `research/open-domain-application-closure-2026-12-26`
- Last fully green code checkpoint: `d8b5632...`; documentation-only synchronization commits followed it.
- Current branch HEAD and repository API `pushed_at` must be re-queried live on every resume.
- Latest green CI for unchanged code checkpoint: run `51870489234`.
- ODC-00: FORMALIZED by Formal Model V2.
- ODC-01: evaluator/manifest slice IMPLEMENTED + TESTED; NOT INTEGRATED / NOT ACCEPTED.
- ODC-02: base four-meta-class / 24-ID registry exists; full orthogonal compatibility, five-element mapping and task necessity remain PARTIAL.
- ODC-03..09: PARTIAL; ODC-10: NOT_ACCEPTED; ODC-11: NOT_STARTED.
- SCO-01..08: defined in the separate orchestration-algorithm plan; do not start these as a substitute for ODC integration.
- Recovery order and exact next task are in `OPEN_DOMAIN_APPLICATION_CLOSURE_CHECKPOINT_2026-12-26.md`.


## H. Five-axis preclassification subunit

| Unit | Code and contract | Current evidence | Boundary |
|---|---|---|---|
| ODC-02A | `structure_preclassification.py`; five orthogonal dimensions; canonical `StructureReductionPlan`; verifier-gated assessment/evidence/trigger refs; scope and target-contract digest binding | Planner CI run 51885307793 green; scope evidence-axis binding added in commit 471c59f and test fixture correction in 1bc2107; latest run must be checked live | Not the seven-step executor, not P(S)/P_id proof, not R(S_n) proof, not yet closure-adapter/pipeline-integrated; do not mark ODC complete |

CI run 51887273137 confirms the adapter's explicit UNKNOWN-result preservation and canonical unresolved-presentation test pass across the full matrix.

## J. ODC-02A semantic hardening

The five-axis plan now carries explicit branch-specific contracts and participant P(S) proof bindings. Four verifier roles are distinct (assessment/evidence/branch-contract/participant-proof). NON_DECISIONAL preserves M3 identity checks and suppresses only complement exhaustiveness. PARADOX_CONFLICT is explicitly UNSUPPORTED until its typed protocol exists. CI 51888997705 green. Remaining: composite branch-plan → existing `ReductionAnchor` / `MetaLogicContext` / Nmind kernel handoff; this must reuse existing locality/kernel code.



## K. ODC-02B — branch-plan/meta-logic binding

Implemented and tested in `structure_reduction_branch_adapter.py`. It composes existing locality branch decisions and emits a digest-bound MetaLogicContext. It is not a new reducer. Classical temporary-local + multi-structure branches are checked independently; non-decisional compositions that conflict with complement-exhaustiveness requirements remain unsupported.

## L. ODC-02C — Nmind application

Implemented and tested. Applies the verified MetaLogicContext to a target/scope-matching Nmind, adds replay-safe branch-binding trace, and passes the existing `validate_nmind` acceptance test.

## M. ODC-02D — pipeline preflight/runtime handoff

Not started. The service currently evaluates the preclassification closure artifact after pipeline execution; ODC-02D must establish a preflight plan handoff before structural execution and connect the post-P(S)/P_id proof results to the Nmind branch binding. This must reuse the existing OpenDomainPipeline, EAG-PS, P_id, relation semantics, locality gate and Nmind kernel.



## N. Live engineering continuation — 2026-12-26 14:24 UTC

- Live branch HEAD: c2271d159f6256799fe2d43b164c862db4602fd82aa7f70c157861a2f25e4bdb; repository API pushed_at=2026-12-26T14:22:41Z.
- ODC-02B/C: branch-plan/locality/MetaLogicContext binding and target/scope/replay-safe Nmind application are implemented/tested; StructuralRuntime now applies the binding before primary and independent kernel checking.
- ODC-02D.1: application preflight blocks non-DETERMINATE preclassification before pipeline execution; CI 51960266029 green.
- ODC-02D.2: PostgreSQL application factory now accepts and forwards the preflight evaluator; CI 51960591754 pending at this checkpoint.
- ODC-02D.3: cross-runtime composition into the actual Nmind/operation path and readback remains.
- ODC-02 taxonomy/evaluator are implemented/tested (four meta-classes, 24 type definitions, orthogonal axis assessment, task-relative five-element accounting). They are not the same as the five-axis preclassification planner.
- No duplicate engines: generic closure evaluator -> manifest binder -> OpenDomain runtime adapter; taxonomy/evaluator -> five-axis preclassification planner -> existing locality branch adapter -> Nmind kernel. Preserve these boundaries.
- Alpha Compose is still a PostgreSQL acceptance harness, not an API deployment. Production GA gates remain open.


## O. Source/test audit correction — 2026-12-26 14:27 UTC

A direct source/test review confirms the earlier ODC-03..09 PARTIAL labels must not be interpreted as missing implementation. Existing functionality is distributed across: locality.py (scope-bound presentation and reduction-branch gates); eag_ps.py (finite P(S), minimum proof and independent certificate checkers); ps_identity.py (P_id source projection, receipt, contract, durable replay/renewal); relation_semantics.py and ecological_relation_semantics.py (typed relation preconditions and executable semantics); operations.py/runtime.py/thinkgraph.py (signed operation laws, Nmind checking and graph scheduling); proof_revalidation.py and PostgreSQL workers (incremental impact); SIR V2 and protocol coordinator (canonical lowering/readback lifecycle). The work-unit ledger records focused test counts and remaining integration boundaries. Do not rebuild these modules or relabel them as absent.

Latest CI run 51960769320 SUCCESS on branch HEAD 88258cb... across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose. ODC-02D.1/.2 is verified. ODC-02D.3 and full application-level acceptance remain.


## P. PostgreSQL application composition and preflight hardening — 2026-12-26 14:37 UTC

- PostgreSQL application factory forwards the four-meta-class/24-type/five-element structure-information evaluation resolver, five-axis preflight evaluator, and manifest verifier/verifier identity.
- The obsolete post-run preclassification resolver was removed; preflight is the sole evaluation boundary. DETERMINATE requires the exact canonical derived plan, one valid classification digest per participant, and complete verified assessment/evidence/trigger/participant-proof bindings. Forged or incomplete plans block before OpenDomainPipeline.
- Latest full CI run 51961987193 SUCCESS on branch HEAD ffbc307... across Python 3.11/3.12/3.13, PostgreSQL 16 and Alpha Compose.
- ODC-02D.1/.2 complete and CI-verified. ODC-02D.3 cross-runtime branch execution/readback composition remains.
- No Alpha API deployment is claimed; current Compose is PostgreSQL acceptance only.


## Q. Alpha deployment host — 2026-12-26 14:42 UTC

- ALPHA-00 PostgreSQL acceptance harness: CI-verified.
- ALPHA-01 API-serving host, typed provider bundle, fail-closed provider factory, hardened container and Compose config: implemented/tested/image-build-verified by CI run 51962578166.
- ALPHA-02 real OIDC/JWKS, evidence/formal providers, KMS/HSM, and protocol execution/readback/compensation providers: not supplied; deployment blocked until operator-reviewed real bundle exists.
- ALPHA-03 TLS, secrets, network isolation, backup/restore, observability, SLO/load/soak/failure-injection: not started.
- ALPHA-04 Production GA: not started. The API image build is not a live deployment or Production GA.


## R. Alpha provider audit correction — 2026-12-26 14:44 UTC

The Alpha provider layer is not wholly absent. Existing reusable implementations include PyJWTPrincipalVerifier (5 focused tests), SafeJwksHttpFetcher (7 tests), CachingJwksKeyResolver (5 tests), PostgresTokenRevocationChecker, PostgresEvidenceStore, PostgresCandidateStore, SubprocessCandidateGenerator (8 tests), SubprocessIndependentProofChecker (10 tests), and IndependentStructuralChecker. The remaining Alpha work is to configure/compose these with real issuer/audience/JWKS/revocation and credential-binding dependencies, provide domain-specific generator/evidence/formal providers, and supply container/network/seccomp isolation. POSIX subprocess resource limits alone are explicitly not a complete sandbox. KMS/HSM and external protocol execution/readback/compensation providers remain open.


## S. ODC-02D SIR branch-binding closure — 2026-12-26 15:03 UTC

- OpenDomainSIRBuildInput carries the task-scope preclassification, evaluation and canonical StructureReductionPlan to the trusted assembly provider.
- OpenDomainSIRBuilder verifies the scope before using it, requires the deterministic evaluation to match the canonical derived plan, then validates target Nmind branch-binding trace, exact plan/preclassification/scope digests, branch decision mapping, binding digest format, and the branch-specific MetaLogicContext state.
- Five-axis plan branches map explicitly to existing locality branches. Paradox and unsupported non-decisional compositions are rejected; temporary-local plus multi-structure remains orthogonal and requires both decisions.
- Focused tests cover standard, non-decisional, orthogonal temporary+multi, missing/mismatched trace and unsupported paradox. CI run 51964880566 SUCCESS.
- ODC-02D is COMPLETE for OpenDomain -> closure -> SIR/ThinkGraph assembly. No duplicate reduction/runtime engine was introduced.


## T. ODC-10 three-domain application closure acceptance — 2026-12-26 15:12 UTC

- Three distinct task structures (finance/account, logistics/inventory-item, workflow/work-item) pass the same local closure adapter with distinct semantic predicates and frozen task scopes.
- Each result is deterministic and application-closed while its object domain remains not globally closed, directly enforcing the open-domain non-goal.
- Existing tests cover required unknown relations, out-of-scope dispositions, conflict/resource states, scope expansion and proof replay.
- CI run 51965938651 SUCCESS across Python versions, PostgreSQL 16 and Alpha Compose/API image build. ODC-00..10 code-level acceptance complete for supported task-required interfaces; unsupported required relations remain explicit UNKNOWN/INCONCLUSIVE.


## U. Structural-computation orchestration units — 2026-12-26 15:15 UTC

SCO-01..SCO-08 are tracked in 00_PROJECT_CONTROL/STRUCTURAL_COMPUTATION_WORK_UNITS.md. Current audit: SCO-01 five-element evaluator exists; SCO-02 four-element S_target stabilizer is missing; SCO-03/04 are partial; SCO-05 Nmind runtime exists; SCO-06 ThinkGraph DAG planner exists but alternative path selection is partial; SCO-07 learning/algorithm memory is not implemented; SCO-08 final integration is partial. SCO-02 is the next new implementation unit. No duplicate Nmind/ThinkGraph/element evaluator is to be created.
