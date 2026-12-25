> **HISTORICAL RECOVERY AUDIT — SUPERSEDED 2026-12-26:** Use [NGM_CONTINUATION_CHECKPOINT_2026-12-26.md](NGM_CONTINUATION_CHECKPOINT_2026-12-26.md) for current recovery position. This document records an earlier recovery session only.

# 恢复审计与工程连续性检查（2026-12-21）

状态：RECOVERY CHECKPOINT / NOT A RELEASE  
工作分支：`research/m0-source-integration`  
唯一授权仓库：`jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence`

## 1. 范围与恢复原则

本次恢复仅使用上述仓库及用户资料库中的两份主文件：
- 《爱与存在——逻辑迫使性结构存在论》V1.0.pdf
- `LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0.zip`

用户明确排除的另外两个代码仓库未读取、未引用、未操作。游戏制作资料不属于本项目输入。

恢复的第一原则是区分“先前文档记录的进度”“当前可复核的仓库代码”“本次实际复跑证据”。路线图中的状态描述不能自动替代代码路径、测试输出或真实环境证据。

## 2. 统一理论位阶（本项目必须遵守）

### 2.1 逻辑迫使性结构存在论

它是总体系理论本体，包含存在论及不同研究分支。它不是中间件，也不能把全书所有哲学/存在论分支都转写成中间件模块。

### 2.2 逻辑结构运算体系

它是总体系中面向结构原生计算的完整计算体系，不等同于存在论本体，也不等同于 P(S) 求解器。它涉及：
- 结构信息对象、结构身份及 P(S)；
- 结构信息组织、结构关系及关系约束；
- 结构合取、析取、否定、蕴含、模态等运算；
- 结构变化、转换、演化和身份对应；
- Nmind、ThinkGraph、Event/事态、瞬时/非瞬时计算组织；
- 输出目标结构、证据、验证、SIR、编译、执行和反馈闭环。

### 2.3 逻辑迫使性结构还原体系

它是逻辑结构运算体系所依赖的统一底层元逻辑规则基础，不是输入端一次性预处理器。它贯穿结构指称与范围、良构性、身份、P(S)、范畴边界、关系成立、运算合法性、变化合法性、目标结构、输入输出对应、证据与结果验证。

结构还原、目标锚定、候选核心要件生成、必要性/否定检验、P(S) 收敛是其重要方法机制，但不穷尽其全部职责。具体领域规则仍负责定义领域运算语义；统一元逻辑负责给出跨领域的共同合法性条件。

### 2.4 计算应用与载体

- AI 算力思维架构：逻辑结构运算体系在 AI 场景中的上位应用/思维运算组织架构，涉及结构信息五要素、目标结构四核心要件、N mind、ThinkGraph、事态及瞬时/非瞬时调度。
- 虚拟拟合性自发独立意识体模式：上述算力思维架构上的高阶研究分支；不得与当前中间件、真实意识或已验证体验等同。
- 拓扑光子结构化计算芯片：物理执行载体研究。3.7 结构化计算运转机制及第五章创世编译器基础架构，是软件语义到物理后端的映射参考；器件指标、性能和物理可实现性须另有实验。
- LCSE 中间件：现阶段在通用计算硬件、LLM/Agent 和外部工具生态中承接结构运算原则的过渡性、现实落地切入点；不是完整逻辑结构运算体系已经全部实现的证明。

## 3. 《逻辑结构运算体系核心本质解构》七部分的正确编号

V1.0 中“逻辑结构运算体系的核心本质解构阶段整合版”将内容明确分为七部分（书内页码）：

1. 前 1—8 次核心本质解构：79—356 页；
2. 基于前 1—8 次解构的阶段总结及统一计算理论、语言与内核规范：357—376 页；
3. LCSE 逻辑迫使性结构存在论形式理论：377—427 页；
4. 以主体思维本质结构为原型的思维运算模型总结及阶段性研究总结：428—510 页；
5. 逻辑结构运算体系计算本质对开放域问题的初步论证：511—550 页；
6. 现阶段成果向统一底层元逻辑通用标准化结构计算体系发展的连续性论证：551—591 页；
7. 逻辑结构运算体系唯一性、完备性、确定性、最小性的进一步核心本质论证：592—623 页。

**第 7 部分不是第七次解构。** 前 1—8 次解构都在第 1 部分。后续引用必须按以上七部分编号。

## 4. 开放域与局域结构的工程解释

开放域不能被解释为“没有边界、无需证据、系统可以无条件判定一切”。应将开放性落实为：
- 当前对象域、语义域、证据域和时间/版本条件可显式声明；
- 允许登记未知结构、未知关系、候选结构和未决依赖；
- 当前局域范围内可闭合的结论，只对该范围和该版本有效；
- 不得把局域闭合升级成全域完备；
- 新证据或范围扩展必须产生可追溯的增量、影响分析和证明重验证；
- 缺失、未知、冲突、过期、不可判定和超出范围是不同状态，不可折叠成 FALSE；
- 需要区分局域结构、暂时性局域本体结构与已收敛的全域本体结构，不能混淆位阶。

工程上建议将“局域结构证明”绑定不可变的三轴范围快照（对象域、语义域、证据域），并绑定目标、claim、规则/语义版本、前置参数和证据快照。扩展范围后必须生成新的 scope/version 与 proof lineage，不得静默覆盖旧证明。

## 5. V2.0 中间件设计与最新理论的衔接

资料库 DEV-0.17 ZIP 内嵌：
- `docs/LCSE_Middleware_V0.2.txt`
- `docs/LCSE_前八次解构与计算理论_V0.9.txt`
- `vendor/v4_1_0/reference_sources/LCSE 逻辑迫使性 AI 中间件流程机制与工程实现设计V2.0.pdf`
- `vendor/v4_1_0/reference_sources/“逻辑结构运算体系”的核心本质解构——修订整合版.pdf`
- `vendor/v4_1_0/reference_sources/逻辑迫使性中间件及位阶分离通用范式架构.pdf`
- `vendor/v4_1_0/reference_sources/爱与存在——逻辑迫使性结构存在论V0.1.pdf`

V2.0 中间件设计的关键分工：
- P_id(S)：目标结构身份核心约束；
- P_exec(S,O,C)：具体操作在环境中的执行条件；
- 语义执行层负责开放域语义理解和候选生成；
- 形式化规则层负责已形式化条件、规则位阶、类型、证据和流程约束验证；
- 授权层独立签发能力；
- 执行层实施受控副作用；
- 回读层独立观察真实后态并验证后置条件。

RuleProtocol 是规则、目标、结构约束、运算类型、流程、证据、位阶、权限、风险、失败策略和输出契约的协议载体。它可为未来 SIR 的规则引用、约束、证明义务、操作范围和执行边界提供重要参考，但 RuleProtocol 与 SIR 不得先验视为同一对象或一一等价；必须定义版本化映射、类型/语义检查和转换前后可观察语义保持义务。

## 6. DEV-0.17 原件与本次实际测试

原始 ZIP：
- 277 个归档条目；
- SHA-256：`ed9a3dee59c8cb40c2f24c74d8f6786f1def3b236af067ea0deac9e0b436c60a`；
- `unzip -t` 完整性检查通过；
- 包内分类为 `V5.0-GA-BASELINE-CANDIDATE`，明确 `simulated_ga=false`、`production_ga=false`。

V1.0 PDF 本次取得文件 SHA-256：`4af04ff6765d027ee069b873b492168e10f767622ee96a07190c36817c42a5a4`。

本次环境（Python 3.13.5）实际复跑：
- V5 主测试：186 passed，1 skipped；
- V4.1.0 frozen source regression：59 passed；
- Adapter Golden：6 passed。

本次尝试运行 `python scripts/verify_dev17_release.py` 时，整个脚本未在当前执行时限内完成；因此本记录**不把本次完整 14 项验收标记为复跑通过**。之前仓库中的 14/14 记录是既有记录，不等于本次重跑成功。

DEV-0.17 明确保留的限制：
- G2：PostgreSQL RLS、readonly 角色和负向写入尚无真实 PostgreSQL 引擎验收；
- G3：13 张表、102 个字段仅作无损传输，全部 `OPAQUE_UNMAPPED`，无领域语义和 Owner 签署；
- G4：DSL/P(S)/SIR/Proof Bundle 仅在声明的有限冻结域内；
- G5：生产 KMS/PKI、人类身份保证不在合成治理证据范围内；
- G6：Fake Provider 与本地模拟工作流不等于真实 Provider/多主机分布式验收；
- G7：Offline Replay 通过不等于 Shadow/Canary 获准；
- 不得称其为 Production GA。

## 7. 已发现的进度记录与代码证据不一致

当前 `ROADMAP.md` 记录了更后续的 M1/M2 研究内核增量，包括 PostgreSQL migration 001—022、OpenDomainPipeline、LocalScopeStore、ScopeExpansionDelta、EAG-PS 0.2、P(S) frame identity binding 和 435 passed 等。

但本次取得的 DEV-0.17 ZIP 中：
- migrations/versions 仅见 0001—0003；
- 源码中未检索到 `OpenDomainPipeline`、`LocalScopeStore`、`ScopeExpansionDelta`、`PSEvidenceBinding`；
- ZIP 仍是 DEV-0.17 候选基线。

因此，路线图中的后续增量可能对应另一份尚未定位/登记的研究代码快照，不能错误归入 DEV-0.17，也不能仅凭路线图视为已复核实现。本项目下一步必须先在**同一允许仓库的研究分支**定位这些实现的确切路径、提交 SHA、依赖和测试，再决定继承、修复或重建；不得重新实现已经存在且可复核的代码。

## 8. 下一步执行顺序

1. 完成 V1.0 七部分（尤其第 4—7 部分）与还原体系、算力思维架构、芯片 3.7/创世编译器第五章、中间件第六部分的交叉阅读和逐项追溯表。
2. 在研究分支定位 ROADMAP 所称 M1/M2 研究代码快照，登记 commit SHA 与代码路径；若不存在，明确撤销“已实现”状态。
3. 对开放域局域结构建立规范：Scope、Claim、Evidence Snapshot、Structure Version、Proof Obligation、Expansion Delta、Revalidation、Presentation State。
4. 先完成 M1 形式语义和反例集，再完成 M2 开放域增量处理；禁止在统一元逻辑/状态语义未闭合前堆叠接口。
5. 将 RuleProtocol 与 SIR 分层定义，完成转换映射、语义保持和 checker 契约。
6. 在生产化阶段重新审计租户隔离、RLS、Permit、fencing、Outbox、Saga、Readback、恢复、密钥和可观测性；通过真实部署与故障/安全/压力验收后才谈 Production GA。

## 9. 阶段判断

- 资料取得与原件完整性：已完成本次取得/哈希核验。
- 理论统一理解：已有明确层级框架和整合资料，但七部分逐项交叉追溯仍需完成；不得宣称本次已完成全书通读。
- DEV-0.17 基线测试：本次主套件、V4 回归和 Adapter Golden 通过；完整验收脚本本次超时。
- 最新 M1/M2 代码恢复：BLOCKED，等待定位路线图所指代码快照。
- 开放域新架构实现：尚未开始本轮新代码修改。
- Production GA：NOT ESTABLISHED。

时间估算采用“模型有效执行时间”，不是人工日历工期：若后续研究代码可定位且依赖可运行，恢复并审计其实现、确定下一阶段技术方案约需 1—2 个有效工作小时；完成首个可验收的开放域局域结构增量闭环约需 4—8 个有效工作小时；完整生产化不能负责任地压缩为单一短时承诺，须按真实数据库、身份/KMS、Provider、部署、故障、安全和性能验收结果逐阶段估算。当前会话无法在消息结束后后台持续运行；后续会话应以本文件、仓库最新 commit 和实际测试结果为恢复检查点。


---

## 10. 研究内核代码恢复的后续校正（同日追加）

在前述初审后，继续通过研究分支 Git Contents/Tree API 核对，已成功定位此前误判为未找到的研究内核源码。此前的“CODE_PROVENANCE_BLOCKED”判断作废，原因是当时只检查 DEV-0.17 ZIP，未继续枚举研究分支的独立 `src/lcse_nextgen` 目录。

当前研究分支 HEAD（本次文档追加前）：
`dfbdf07beed0aa56e98727a87c934c632cbe82cef2751b4771a64dfd9ec4ae9e`

已核实目录：
- `src/lcse_nextgen/`：58 个条目，包含结构模型、DSL、EAG-PS/P(S)、EvidenceGraph、Candidate Registry、Locality、OpenDomainPipeline、SIR/0.1、SIR/0.2、RuleProtocol、编译/后端、规则/操作/PlanContext 注册表、SQLite stores、PostgreSQL stores、proof revalidation worker、V5 bridge 等。
- `tests/nextgen/`：38 个测试文件。
- `migrations/postgres/`：001—022 共 22 个 SQL 迁移。
- `pyproject.toml`：独立包 `lcse-nextgen-middleware-research-kernel 0.1.0a1`，Python >=3.11，PostgreSQL 驱动为可选依赖。
- `migrations/postgres/README.md`：包含 PostgreSQL 16+、迁移 owner/runtime role 分离、RLS/FORCE RLS、最小权限、只读启动 schema check 和运维缺口说明。

已核对的关键代码：
- `open_domain.py`：OpenDomainPipeline；生成候选、证据采集、统一冻结 EvidenceGraph 快照、形式候选检查、证据重评；`run_scoped` 将三轴范围快照与局域 proof lineage、scope expansion、proof-impact planner 连接。
- `open_domain_scope.py`：Object/Semantic/Evidence 三轴快照、不可变 digest、ScopeExpansionDelta、前后快照可复算校验、向 locality proof-impact delta 适配。
- `locality.py`：UNKNOWN/CONFLICT/OUT_OF_SCOPE/RESOURCE_LIMIT/UNDECIDABLE 等独立呈现状态；LocalScope；实例/参数化 proof；proof impact 分类；结构还原分支选择。
- `locality_store.py` / `postgres_locality_store.py`：scope 版本、CAS 扩展、不可变 proof 记录、proof impact 和哈希链事件；PostgreSQL 版本含 tenant context、事务锁和版本比较。
- `proof_revalidation.py` / `postgres_proof_revalidation_store.py` / `proof_revalidation_worker.py`：确定性任务计划、签名 receipt、worker lease/fencing、幂等回执和持久化任务。
- `sir_v2.py`、`sir_v2_protocol.py`、`sir_v2_backend.py`、`dsl_to_sir_v2.py`：SIR/0.2 证据绑定、RuleProtocol 投影、后端编译和语义保持证书候选。
- `ps_evidence.py` / `ps_trust.py`：EvidenceGraph 到 P(S) 四值 truth table 投影、frame identity binding 与 trust admission。

CI 证据：
- 研究分支最新文档提交 `dfbdf07...` 对应 GitHub Actions run `50762279803`，workflow `NGM research-kernel CI`，结论 SUCCESS。
- Python 3.11、3.12、3.13 三个 job 均成功完成 pytest、compileall 和 JSON schema syntax checks。
- Workflow 文件没有配置 PostgreSQL service，也没有设置 `LCSE_TEST_POSTGRES_DSN`；`tests/nextgen/test_postgres_migrations.py` 的 fixture 在该变量缺失时显式 skip。因此本次 CI 成功不能解释为 PostgreSQL 16 集成测试实际执行通过。
- 本地 DEV-0.17 ZIP 测试与研究分支 NGM 测试是两个不同项目包/测试集，不能混报。

## 11. 校正后的阶段判断

- M0：PARTIAL；资料整合和审计文件已建立，逐项理论—代码追溯仍需完成。
- M1：PARTIAL；已有相当规模的研究内核原型，仍需审计结构运算代数闭包、证明义务和语义覆盖。
- M2：PARTIAL；开放域三轴 scope、局域呈现、ScopeExpansionDelta、proof impact、OpenDomainPipeline 和持久化适配器均有源码；仍需确认真实 checker 执行、并发一致性和生产级边界。
- M3：PARTIAL；SIR/0.1、SIR/0.2、RuleProtocol 投影、DSL lowering 和 backend artifacts 已有代码；规范冻结与全链路语义保持尚未完成。
- M4：PARTIAL；研究内核有 SQLite/PostgreSQL stores 和 proof worker，但不等于完整服务/API/生产部署。
- M5：PARTIAL / NOT_EMPIRICALLY_VALIDATED；有 PostgreSQL 集成测试代码，但当前 CI 因无 `LCSE_TEST_POSTGRES_DSN` 而跳过真实 PostgreSQL 测试；真实生产环境仍未验收。
- M6：NOT_STARTED。

下一步不是从头实现开放域，而是对已存在的 NGM 研究内核开展逐模块代码审计和测试证据分级，先找出安全/语义/一致性缺陷，再针对缺陷修复。


## 12. 当前检查点与下一阶段时间估算（2026-12-21 后续校正）

当前研究分支最新已提交检查点（本次恢复协议提交）：
`ce31b40d6253b284a9a545b45c9b4ddf60e7da3032b9f1971cef6bbe5917989c`。

NGM CI 的 PostgreSQL job 已从“未执行”推进到真实 PostgreSQL 16.16 容器集成：
- 16 PostgreSQL integration tests passed；
- Python 3.11 / 3.12 / 3.13 各 401 passed、3 skipped；
- compileall、SIR/RuleProtocol JSON schema validation 均通过。
- 独立 PostgreSQL job 首次因 SHA-256 Git object format 未初始化而 checkout 失败；补齐配置后通过。该失败原因及修复已记录于 NGM audit。

**阶段校正：** M5 不再是“PostgreSQL 测试完全未实证”，而是“PostgreSQL 16.16 参考内核 CI 集成已通过；生产环境验收未完成”。RLS、runtime role、migration、store adapter 和负向权限用例已有真实数据库证据，但仍不覆盖生产网络、KMS/HSM/PKI、备份灾备、真实 Provider、多主机故障、压力/混沌和运营验收。

### 下一阶段交付与模型有效执行时间

- NGM 58 个源码条目/38 个测试文件/22 个迁移的逐模块语义、安全、并发及错误路径审计，并建立理论条款—源码—测试矩阵：约 **2—4 个模型有效工作小时**。
- 第一轮生产化代码增量（独立 checker executor 契约/参考实现、generator 资源隔离边界、跨 store 恢复/幂等、API/tenant auth 边界及相应测试）：约 **8—16 个模型有效工作小时**，视审计发现和接口兼容性调整。
- 完整成熟生产版：不能仅凭当前仓库给出可信固定工时。它还取决于真实身份提供方、KMS/PKI、Provider、部署环境、SLO、容量、灾备、安全和业务验收；这些不能由纯代码测试代替。

上述是模型有效执行时间估算，不是日历承诺。会话结束后不会在后台自动持续执行；下一次恢复必须从本文件和仓库最新 HEAD 自查，不重复已完成工作。


## 13. NGM production-hardening increment checkpoint (2026-12-21)

Latest verified code checkpoint before this documentation update:
`4ac60ce307531a2a83a7402938394e74507bfa1a9de41e6e3d496392d459dffa`.

### New implementation increments

1. `src/lcse_nextgen/checker_executor.py`: strict `ProofRevalidationCheckerExecutor` adapter between worker, independently operated checker port and separate receipt signer port. It pins checker ref/version, verifies plan/task/proof/scope/idempotency binding, refreshes lease before execution, validates canonical dependency/evidence/assumption refs, requires evidence refs for PASS, bounds receipt TTL, and rejects signer mutation of any decision field.
2. `src/lcse_nextgen/subprocess_candidate_generator.py`: bounded subprocess CandidateGenerator adapter. It uses no-shell argv, explicit environment, bounded input/output files, wall-clock timeout, POSIX CPU/address-space/file-size/open-fd/core limits, strict JSON (duplicate-key and non-finite-number rejection), request/candidate scope binding, and process-group termination on timeout **and after normal leader exit** to prevent orphan descendants.
3. New tests:
   - `tests/nextgen/test_checker_executor.py`
   - `tests/nextgen/test_subprocess_candidate_generator.py`
   - PostgreSQL worker integration now exercises the strict checker executor through the fenced worker.

### Latest actual CI evidence

- NGM reference kernel workflow run `50768590688`: SUCCESS, **451 passed** (Python 3.12 with PostgreSQL 16 service).
- NGM research-kernel CI run `50768590333`: SUCCESS:
  - Python 3.11: **416 passed, 3 skipped**;
  - Python 3.12: **416 passed, 3 skipped**;
  - Python 3.13: **416 passed, 3 skipped**;
  - PostgreSQL 16 integration: **30 passed**.
- Compileall and JSON schema checks passed in the research-kernel CI jobs.

The PostgreSQL job now explicitly runs both `test_postgres_migrations.py` and `test_postgres_proof_revalidation_store.py`; the separate NGM reference workflow runs all `tests/nextgen` with a real PostgreSQL 16 DSN. Negative SQL permission/trigger/RLS errors in logs are deliberate rejection assertions; pytest passed.

### Evidence boundary and remaining P0

- Checker executor is a protocol adapter, **not** a concrete independent proof algorithm or isolated checker service. Production still needs checker implementation with trusted scope/evidence resolution, independent release/build provenance and sandbox/cgroup/egress enforcement.
- Receipt signer is an injected port. Production KMS/HSM/PKI, issuer registry, key rotation/revocation and signer authorization remain outstanding.
- Candidate generator adapter is a process/resource boundary, **not** a full container/microVM sandbox. Network egress, filesystem confinement, seccomp/AppArmor, no-new-privileges, cgroups, tenant quotas and image supply-chain policy remain deployment responsibilities.
- Cross-store OpenDomainPipeline saga recovery and durable run orchestration still require a dedicated design/implementation pass.
- No production environment, real Provider, KMS/PKI, backup/restore, disaster recovery, load/chaos or operational acceptance has been performed. Production GA remains NOT ESTABLISHED.

Next work must resume from this code checkpoint, not reimplement the existing adapters. Immediate priority: bind checker identity explicitly into signed receipt trust semantics, then implement durable OpenDomain run recovery/idempotency and deployment-level sandbox/service boundaries.


## 14. Checker identity binding and verified follow-up (2026-12-21)

Latest code checkpoint before this update:
`148909fbc6a3c3304a392949aef2c30f485a631ab140df62d568f3d1ecf5b699`.

Proof revalidation receipts now include optional `checker_ref` in the signed canonical body. `HMACProofRevalidationVerifier` can pin the expected checker reference at construction and rejects receipts signed for a different checker. `ProofRevalidationCheckerExecutor` passes its pinned checker ref to the signer and verifies that the returned receipt preserves it. The additive field is omitted from the canonical body for legacy receipts when empty, preserving their historical signatures; however, a verifier configured with a checker pin intentionally rejects legacy receipts that lack that identity binding. This is a fail-closed trust upgrade, not silent grandfathering.

Tests:
- explicit checker-ref pin and wrong-checker rejection;
- existing legacy no-checker-ref receipt tests continue passing;
- PostgreSQL worker integration uses a pinned checker identity.

CI:
- NGM reference run `50769022266`: **452 passed**;
- NGM research-kernel CI run `50769022449`: Python 3.11/3.12/3.13 each **417 passed, 3 skipped**; PostgreSQL 16 **30 passed**; compileall and JSON schemas passed.

Next: durable OpenDomainPipeline saga/run recovery. Existing evidence append and candidate registration are idempotent individually, but run-scoped scope expansion and proof-plan handoff are not yet one durable resumable unit.


## 15. Durable OpenDomain run journal storage primitive (2026-12-21)

Verified code checkpoint before the documentation-only commits:
`7bcfa10d4ab52eba8d8d6d0325f8d53e5a7aff793029dd829efe6ef607893e88`.

Added:
- `src/lcse_nextgen/postgres_open_domain_run_store.py`
- `OpenDomainRunStorePort` in `store_ports.py`
- `migrations/postgres/023_open_domain_run_ledger.sql`
- `migrations/postgres/024_open_domain_run_runtime_grants.sql`
- `tests/nextgen/test_postgres_migrations.py` coverage for tenant isolation, concurrent idempotent begin, request conflict, monotonic/CAS state transitions, payload immutability, append-only event permissions and event-chain integrity.
- `00_PROJECT_CONTROL/OPEN_DOMAIN_RUN_LEDGER.md` documents state machine and recovery contract.

State machine:
`PREPARED -> GENERATED -> EVIDENCE_APPENDED -> ADMISSION_COMPLETE -> (COMPLETED | SCOPE_PLANNED -> SCOPE_COMMITTED -> COMPLETED)`.

The store uses RLS/FORCE RLS, server-derived tenant context, least-privilege runtime grants, SQL transition/payload guards, append-only per-tenant event hash chain, CAS versioning, idempotent begin/advance and repeatable-read integrity audit. Payload deltas are bounded to 16 MiB and top-level keys are immutable once written.

CI at code checkpoint `7bcfa10d...`:
- NGM reference: 454 passed;
- Python 3.11/3.12/3.13: 417 passed, 3 skipped each;
- PostgreSQL 16.16: 32 passed;
- compileall and JSON schema validation passed.

**Important boundary:** this is a durable storage primitive, not yet end-to-end pipeline recovery. `OpenDomainPipeline.run()` and `run_scoped()` still need to persist each phase and reconstruct/reconcile after crashes, especially the case where scope expansion commits but the process dies before journaling `SCOPE_COMMITTED`. Next work must integrate this ledger; do not claim complete saga recovery yet.


## 16. OpenDomain pipeline durable saga integration (2026-12-21)

Verified code checkpoint: `c393210d93b4ec24c954cbcd4cdf50e7c77a1481aa1d061573d29a75e487c7ae`.

The PostgreSQL run ledger is now integrated into `OpenDomainPipeline.run()` and `run_scoped()` when a run store is injected. The state machine now includes `EVIDENCE_PREPARED`, which persists exact evidence records and verification receipts before the first append. This closes the crash window where a provider could otherwise return a different signed receipt on retry.

Recovery guarantees exercised:
- After evidence append commit followed by simulated process death, the next attempt reuses the journaled candidate and exact signed evidence bundle; generator and provider are not called again.
- After scope expansion commits but the process dies before `SCOPE_COMMITTED`, recovery detects the new scope head and finalizes the journal without a duplicate scope version.
- Scoped replay validates baseline evidence entries and rejects unrelated evidence drift.
- Scope plan creation time, result-scope digest, delta digest and proof-plan digest are persisted/revalidated.

**PostgreSQL end-to-end scoped recovery test:** the run ledger, evidence store, candidate store and local-scope store all use PostgreSQL 16 in the CI fixture. The test simulates process death after the local-scope transaction commits, then resumes and reaches `COMPLETED` with the scope version unchanged.

CI at checkpoint `c393210d...`:
- NGM reference suite: 458 passed;
- Python 3.11/3.12/3.13: 420 passed, 3 skipped each;
- PostgreSQL 16: 33 passed;
- compileall and JSON Schema validation passed.

**Boundary:** this is verified reference-kernel behavior. The pipeline still permits `run_store=None` for compatibility; production composition must make durable journaling mandatory. KMS/HSM, external identity/provider trust, multi-host stress/chaos, backup/restore, deployment and operational SLO/security gates remain open.


## 17. Runtime composition and independent checker process adapter (2026-12-21)

Checkpoint: `e1e502e4` (branch `research/m0-source-integration`).

Added `create_postgres_open_domain_runtime()`, which composes PostgreSQL evidence, candidate, local-scope and run stores, injects the durable journal, and sets `require_durable_journal=True`. The pipeline enforces this requirement again at call time. The factory does not auto-run migrations and requires an externally supplied tenant-context callback and trust verifiers.

Added `SubprocessIndependentProofChecker`: absolute executable, no shell, minimal environment, strict JSON/idempotency envelope, duplicate-key rejection, bounded input/output, wall-clock timeout, POSIX rlimits (prefers `prlimit` to avoid threaded `preexec_fn`), lease heartbeat and process-group kill on timeout/lease loss. The protocol and isolation limitations are documented separately.

CI at `e1e502e4`:
- NGM reference: 462 passed;
- Python 3.11/3.12/3.13: 424 passed, 3 skipped each;
- PostgreSQL 16: 33 passed;
- compileall and JSON syntax validation passed.

**Remaining:** checker algorithm/certificate semantics are still external; the subprocess adapter is not a complete sandbox. Production requires container/network/seccomp/cgroup isolation, KMS/HSM signing, production auth/tenant context, real provider trust, multi-host stress/chaos, backup/restore, SLO/observability and security review.


## 18. Proof-certificate implementation gap identified (2026-12-21)

Repository audit confirmed that `LocalProofRecord` currently carries certificate digest and checker metadata but no content-addressed certificate body/reference store. The new subprocess adapter therefore transports proof metadata only. It must not be described as a complete independent proof verifier.

Added architecture proposal `02_ARCHITECTURE/PROOF_CERTIFICATE_V1_DESIGN.md` defining a P(S)/RuleProtocol/SIR-aligned derivation DAG, scope/evidence/assumption binding, content addressing, PostgreSQL certificate-store requirements and a staged implementation plan. This remains design-only; next engineering phase is the certificate model/store and checker artifact handoff, followed by a deterministic RuleProtocol evaluator subset.


## 19. Proof certificate model/store and checker artifact handoff (2026-12-21)

Verified checkpoint: `3d1712e068bde25eaee4c09e492772a6d7cfc9b0217011be17346ff1318dd972`.

Implemented:
- canonical `ProofCertificate` / `ProofCertificateNode` model with proof/scope binding, RuleProtocol digest, per-node rule-body digest, DAG topology/reachability, output digests and exact dependency/evidence/assumption sets;
- immutable in-memory reference store;
- PostgreSQL tenant-scoped immutable certificate store, 16 MiB payload cap, RLS, append-only event hash chain and runtime least-privilege grants (migrations 025/026);
- executor fetch and binding validation using existing LocalProofRecord.certificate_digest;
- certificate-aware checker interface and subprocess artifact handoff;
- runtime composition bundle now includes the certificate store.

CI:
- NGM reference: 469 passed;
- Python 3.11/3.12/3.13: 430 passed, 3 skipped each;
- PostgreSQL 16: 34 passed;
- compileall and JSON validation passed.

**Remaining proof-system gap:** no deterministic RuleProtocol evaluator or full certificate-authoring/compiler pipeline exists yet. The model/store/transport are not equivalent to independent proof replay. Production PASS must remain unavailable for unsupported rule semantics.


## 20. Bounded finite-rule certificate checker and scoped evidence retrieval (2026-12-21)

Checkpoint: `ecbb10766a6d5d7d5b7a19beb023039f84bc1992edaf6f405867b0d35dbe121d`.

Implemented `FiniteRuleCertificateChecker` for a deliberately narrow subset:
- ProofKind.INSTANCE only;
- one node, no premise-node edges and no external proof dependencies;
- exact active signed RuleRecord ref/version/body digest;
- RuleProtocol aggregate digest and semantic-version binding;
- finite-rule expression digest and one assignment inside the declared finite domain;
- all cited evidence records active, verified, payload-digest-valid and explicitly attesting the exact `lcse_fact`;
- active contradictory evidence fails; unresolved contradictory evidence returns INCONCLUSIVE;
- assumptions must remain present in the new local scope.

Added `FiniteDomainRuleLogicChecker.evaluate_instance()`, `PostgresRuleStore.get_rule()` and `PostgresEvidenceStore.snapshot_for_scope()`. The latter verifies tenant evidence-store integrity and returns only the requested claim/scope slice; a PostgreSQL test verifies projection equivalence against the full snapshot.

CI:
- NGM reference: 475 passed;
- Python 3.11/3.12/3.13: 436 passed, 3 skipped each;
- PostgreSQL 16: 34 passed;
- compileall and JSON syntax validation passed.

**Boundary:** multi-node derivations, external dependencies and unsupported rule forms are INCONCLUSIVE. This is not full P(S) derivation replay or open-domain theorem proof.
