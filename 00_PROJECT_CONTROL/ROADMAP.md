# 研发路线图

> **Current-state authority (2026-12-23):** This document contains a historical planning/status snapshot and some metrics that predate the current NGM branch. For the authoritative current branch, code/test state, theory-to-runtime gaps and next actions, use section 29 of `00_PROJECT_CONTROL/NGM_CONTINUATION_CHECKPOINT_2026-12-23.md` and `00_PROJECT_CONTROL/NGM_P_ID_OPEN_DOMAIN_CLOSURE_AUDIT_2026-12-23.md`, together with `00_PROJECT_CONTROL/DEV017_BASELINE_CODE_AUDIT.md` and `02_ARCHITECTURE/NGM_PS_REDUCTION_INTEGRATION_V1.md`. Do not treat older branch names, test counts or milestone labels below as the current repository state.

状态口径：COMPLETE / PARTIAL / NOT_STARTED 仅表示本仓库当前工作状态，不表示理论已被证明或产品已通过生产验收。

## M0 — 资料整合与基线审计（PARTIAL，持续维护）

交付：
- 原始资料清单、版本/来源/哈希登记；
- 理论位阶和术语字典；
- 作者立场及文本性质说明的工程化解释规则；
- 统一底层元逻辑研究提纲；
- DEV-0.17 全量源码、测试和依赖审计；
- 未解决问题、冲突和缺失资料清单。

当前已完成：V1.0 七部分核心本质解构（印刷页79–623）整合映射、理论层级边界、开放域运行规范、V5 DEV-0.17 基线审计和工程来源登记；仍需随理论原文/工程发现持续校正。
退出条件：核心资料可追溯；理论层级无混淆；工程基线可复现审计；未知项明确登记。

## M1 — 统一结构计算元模型（PARTIAL：研究内核原型已形成，完整运算代数未闭合）

研究对象：
- 结构对象、类型、指称锚定、身份契约；
- P(S) 与必要条件的语义；
- 结构关系与关系约束；
- 身份约束、任务约束、资源约束的分离；
- 结构操作、组合、变换、演化及状态语义；
- 局部、参数化、实例化证明及独立验证；
- 失败、不确定、冲突、开放世界增量接纳。

交付：可审查的形式化规范、语义规则、证明义务和反例集。

## M2 — 开放域结构处理能力（PARTIAL：三轴 scope 与 claim-bound 证据投影已有代码原型）

不得把开放域定义为“无须输入边界即可自动知道一切”。研究和实现：
- 结构候选生成与类型识别；
- 未知/新结构登记；
- 语义范围与证据来源显式化；
- P(S) 候选与最小性/完备性证据；
- 不确定性、冲突和不可判定状态；
- 结构版本、演化和增量重算；
- 局域 scope 闭合/结果呈现状态、scope CAS 扩展和 proof lineage 持久化；
- 对象域、语义域、证据域三轴不可变快照，claim_ref/scope_ref 绑定与局域证据投影；
- ScopeExpansionDelta、前置参数内容 digest 和到 LocalScope proof-impact 的适配；
- 确定性 proof-revalidation planner、签名 receipt schema、SQLite/PostgreSQL 持久化、PASS-only 新 proof 协调器；PostgreSQL 已有 fenced worker lease、heartbeat、过期重领、幂等回执重放验签与 ambiguous-commit readback recovery；checker executor 仍为外部接口，HMAC 不作为生产 PKI/KMS；
- 单次运行冻结证据图、候选级证据重评和撤销/过期影响传播；
- PostgreSQL RuleProtocol、ProofRevalidationStore、EvidenceStore、CandidateStore、RuleStore、OperationStore、PlanContextStore、LocalScopeStore 已有 tenant RLS、CAS/幂等、不可变数据与 audit chain；迁移 001–022 提供 checksum runner、migration-owner/runtime-role 分离、列级 grants、DB trigger guard 与 lease 时间形态约束。OpenDomainPipeline 已使用通用 EvidenceStorePort/CandidateStorePort，可组合 PostgreSQL evidence/candidate adapter。尚待完成生产任务调度器/队列、真实 checker executor、生产 PKI/KMS 与 signer 授权、跨服务 proof registry/readback、跨域组合证明和结构呈现完整状态机；worker 级 crash retry/fencing 与提交确认丢失恢复已有参考实现和 PostgreSQL 测试。
- OpenDomainRequest 对候选数设置 1–256 的显式上限；生成器超额返回在任何证据/候选持久化前拒绝，不静默截断。该限制是 admission bound，不是对不可信生成器的执行资源沙箱；
- 结构关系图及影响分析；
- 独立 checker 与可复核证书。

## M3 — 标准表示与协议层（PARTIAL：SIR/0.1、SIR/0.2 候选与 RuleProtocol 已有实现，规范未冻结）

审查并定义 DSL、SIR、RuleProtocol、Proof Bundle、Evidence Snapshot 之间的规范边界、版本兼容和转换语义。每次转换都要有语义保持/可观察行为的验证义务。

## M4 — 生产级中间件运行时（PARTIAL：Research Kernel；非 Production GA）

建立清晰层次：
语义候选层 → 形式化/规则层 → 独立验证层 → 治理授权层 → 执行层 → 回读/证据层。

要求：可靠 API、租户隔离、权限最小化、持久化、幂等、并发控制、分布式 fencing、Outbox、Saga、回放、故障恢复、可观测性、审计与版本迁移。

## M5 — 真实适配与验证（PARTIAL：PostgreSQL 16 reference-kernel 最新 435 passed；仍属集成测试环境，非生产环境验收）

先选择边界明确、风险可控的真实场景；完成真实数据库、身份权限、外部 Provider、故障注入、性能和安全测试。合成测试仅作为一类证据。

## M6 — 生产准入与持续演进（NOT_STARTED）

在真实环境通过验收后，才进入 Shadow/Canary/Production。建立 SLA/SLO、容量、升级、回滚、漏洞响应、数据治理和长期运维制度。

## 研发优先级

优先实现可证明、可复现、可部署、可监控、可回滚的结构约束中间件能力。算力思维、虚拟拟合意识模式、芯片物理映射作为独立研究分支管理，不能挤占中间件生产化验收，也不能将其未经验证的主张写入产品承诺。


### PostgreSQL migration-managed runtime 增量（2026-12-21）

- 版本化迁移 001–022：RuleProtocol、proof revalidation、evidence、candidate、rule、operation、PlanContext、LocalScope、fenced proof worker leases、backend profiles、finite rule expressions 与 least-privilege runtime grants。
- checksum 固定与 drift 拒绝、advisory transaction lock、迁移批次原子提交。
- runtime 通过 `initialize_schema=False` 禁止 DDL，并只读验证 ENABLE/FORCE RLS 和租户策略。
- 集成测试覆盖非表所有者应用角色、无 DDL 权限、跨租户相同业务键隔离、迁移重放、Evidence/Candidate/Rule/Operation/PlanContext/LocalScope adapters 和 OpenDomainPipeline PostgreSQL ports。
- 该实现是生产部署路径原型，尚未完成真实部署环境的密钥、网络、权限审计、备份灾备、压力/混沌和运维验收；RuleExpressionStore、identity/authority state 与服务端 API 尚未迁移。


### EAG-PS 0.2 与 EvidenceGraph 投影增量（2026-12-21）

- EAG-PS 有限 grammar 升级为 `LCSE-EAG-PS/0.2.0-EQ-NE-EXISTS`。CandidateManifest 保存 schema/constants 本体及 expected count，独立 validator 重新枚举候选集合；COMPLETE / INCOMPLETE / SEARCH_BUDGET_EXCEEDED 三种状态具有互不混淆的验证条件。
- 新增 `PSEvidenceBinding` 与 `derive_ps_truth_table`，由 EvidenceGraph claim 评估生成 FourValue truth table；缺失不推断为 FALSE，过期/未验证证据不能进入支持/反驳投影。
- P(S) trust admission 重建 canonical bindings、重算 truth table、复核证书与证据 snapshot，并拒绝不完整候选语言。
- 测试：EAG-PS/P(S) 的有限域测试纳入 PostgreSQL 16 reference-kernel，最新整套 reference-kernel 为 433 passed；该结果只证明当前有限 grammar 与测试夹具范围，不证明开放域全局完备。
- 未完成：relation atoms/constraints、结构代数闭包、target/universe membership evidence、真实独立 checker、生产 PKI/KMS 与部署验收。


### P(S) frame identity binding（2026-12-21）

- trust admission 要求 EvidenceGraph 中存在签名 frame claim，精确绑定 target_structure_ref、identity_contract_ref、universe、target、scope 与 semantic version；其四值结果必须为 TRUE。
- frame claim 的 supporting evidence refs 并入 P(S) certificate，过期/缺失/冲突均 fail-closed。
- HMAC reference verifier 支持 pin checker_ref 与 issuer_ref；生产仍需独立 trust registry、KMS/HSM/PKI 和真实 checker。
- 最新 PostgreSQL 16 reference-kernel：435 passed；Python 3.11/3.12/3.13 research matrix 各 399 passed、3 skipped；仍为有限域研究内核。


---

## 恢复审计校正（2026-12-21）

本轮新增：
- `00_PROJECT_CONTROL/RECOVERY_AUDIT_2026-12-21.md`：资料哈希、理论位阶、七部分编号、DEV-0.17 实测结果、路线图与代码快照差异及恢复顺序。
- `01_THEORY/M1_UNIFIED_STRUCTURE_COMPUTATION_AND_OPEN_DOMAIN_DRAFT.md`：统一结构计算元模型、结构还原元逻辑职责、开放域局域结构三轴范围、增量扩展/证明重验证、RuleProtocol/SIR 分层契约草案。

本轮实际复跑（Python 3.13.5）：
- DEV-0.17 主测试：186 passed / 1 skipped；
- V4.1.0 frozen source regression：59 passed；
- Adapter Golden：6 passed。
- 完整 `verify_dev17_release.py` 本轮执行超出当前工具执行时限，故不能把历史 14/14 记录写成本轮完整复跑结果。

**关键进度校正：** 当前可取得的 DEV-0.17 ZIP 只有 0001—0003 三个迁移文件，且没有检索到 `OpenDomainPipeline`、`LocalScopeStore`、`ScopeExpansionDelta`、`PSEvidenceBinding`。路线图中记载的 migration 001—022、435 passed 等后续增量尚未在本轮可取得代码快照中定位。仓库搜索仅找到一个 SIR/0.2 证据测试提交；其测试依赖 `lcse_nextgen`，但该提交未包含被测实现文件，且该测试文件无法从当前研究分支内容路径取得。因此这些进展标记为 **CODE_PROVENANCE_BLOCKED**，不能归入 DEV-0.17 或作为已复核源码。

阶段状态（以本轮可核验材料为准）：
- M0：PARTIAL；核心资料已取得并完成重点章节抽取，完整逐段交叉追溯仍在进行。
- M1：PARTIAL；统一元模型和反例/未决问题草案已建立，形式语义与运算代数未冻结。
- M2：PARTIAL / CODE_PROVENANCE_BLOCKED；开放域机制已有设计基础，但最新研究实现尚未定位。
- M3：PARTIAL；RuleProtocol/SIR 关系已有设计，映射和语义保持契约未冻结。
- M4：PARTIAL；DEV-0.17 候选代码具备有限模拟闭环，非生产运行时。
- M5：BLOCKED；当前未取得真实部署与外部系统验收证据。
- M6：NOT_STARTED。

下一执行任务：先恢复/定位路线图所述 M1/M2 源码快照及其提交来源，再开展差异审计；不重复实现已经存在且可复核的功能。


### 研究内核代码恢复校正（2026-12-21）

此前仅检查 DEV-0.17 ZIP 时，将 NGM 研究代码误判为未定位；继续枚举研究分支目录后，已定位 `src/lcse_nextgen/` 58 个条目、`tests/nextgen/` 38 个测试文件及 `migrations/postgres/` 001—022 共 22 个迁移。该代码属于独立的 NGM research kernel，不属于 DEV-0.17 ZIP，现阶段应作为新一代中间件研究基线继续审计。

关键实现已存在：OpenDomainPipeline、三轴 OpenDomainScopeSnapshot、ScopeExpansionDelta、LocalScope/ProofImpact、SQLite/PostgreSQL LocalScope stores、proof revalidation plan/worker/lease、SIR/0.2、RuleProtocol projection、SIR backend/compiler、P(S) Evidence projection/trust admission。

CI：研究分支 commit `dfbdf07beed0aa56e98727a87c934c632cbe82cef2751b4771a64dfd9ec4ae9e` 对应 GitHub Actions run `50762279803`，Python 3.11/3.12/3.13 三个 job 均 SUCCESS。注意 `tests/nextgen/test_postgres_migrations.py` 在 `LCSE_TEST_POSTGRES_DSN` 未配置时 skip；当前 workflow 未配置 PostgreSQL service/DSN，因此 CI 通过不能算 PostgreSQL 集成测试已运行。

修正状态：
- M1：PARTIAL（已有研究内核原型；代数/语义闭包仍需审计）。
- M2：PARTIAL（开放域/局域结构机制已有代码；生产级 checker 与真实环境尚未验收）。
- M3：PARTIAL（SIR/0.2、RuleProtocol projection 和 compiler 已有代码；规范及语义保持未冻结）。
- M4：PARTIAL（多种 stores/worker 原型已存在；完整服务与生产部署未完成）。
- M5：PARTIAL / NOT_EMPIRICALLY_VALIDATED（真实 PostgreSQL 测试代码存在，但当前 CI 未配置 DSN 而跳过）。
- M6：NOT_STARTED。

下一步从 DEV-0.17 基线审计切换到 NGM research kernel 的模块级安全、语义、并发一致性与测试覆盖审计；不得重复实现已经存在的模块。


### PostgreSQL 16 参考内核集成 CI 已通过（2026-12-21）

新增 PostgreSQL 16.16 独立 CI job，并解决 SHA-256 Git object format checkout 配置问题。最新验证 run `50763131000`：
- PostgreSQL 16.16 integration：16 passed；
- Python 3.11：401 passed / 3 skipped；
- Python 3.12：401 passed / 3 skipped；
- Python 3.13：401 passed / 3 skipped；
- compileall 与 JSON schema validation 均通过。

M5 更新为：**PARTIAL — PostgreSQL 16 reference-kernel CI 已实测通过；生产部署环境、PKI/KMS、真实 Provider、多主机故障、安全与性能验收仍未完成。** 不得把 CI 通过升级为 Production GA。


### 独立 checker 执行边界适配器增量（2026-12-21）

新增 `src/lcse_nextgen/checker_executor.py`：
- 通过 `IndependentProofChecker` 与 `ProofRevalidationReceiptSigner` 分离 checker 与 signer；
- 绑定 plan/task/historical proof/new scope 与稳定幂等键；
- 续租后调用 checker，并校验 checker_ref/version pin；
- 对依赖/证据/假设引用实施 canonical validation；
- 签名后逐字段回验 receipt，拒绝 signer 改写 decision；
- receipt TTL 有上限，时钟必须 timezone-aware。

新增 6 类契约测试（见 `tests/nextgen/test_checker_executor.py`）。**状态仍为 PARTIAL：**这是可信边界适配器，不是独立 checker 的具体证明算法、隔离进程或生产 PKI/KMS。不得把该增量描述为独立 checker 已上线。

PostgreSQL 16 CI 扩展为同时运行 `test_postgres_migrations.py` 与 `test_postgres_proof_revalidation_store.py`，将 fenced proof worker 的 lease、重试、歧义提交恢复和 tenant RLS 纳入实际数据库测试。


### 开放域 Candidate Generator 资源边界增量（2026-12-21）

新增 `src/lcse_nextgen/subprocess_candidate_generator.py`，实现 CandidateGenerator JSON 子进程适配器：argv/no-shell、干净环境、输入/输出字节上限、wall-clock deadline、进程组超时终止、POSIX CPU/address-space/file-size/open-fd/core 限制、临时工作目录和严格输出 schema。stdout 使用受 RLIMIT_FSIZE 限制的临时文件并在读取前检查输出上限，避免 `communicate()` 将无界输出全部缓冲到父进程内存。

新增 `tests/nextgen/test_subprocess_candidate_generator.py`，覆盖成功解析、输出超限、超时杀进程组、输入超限和候选数量超限。

**边界：**这不是完整 hostile-code sandbox。网络出口、文件系统隔离、syscall 过滤、容器身份、cgroup、镜像供应链和租户并发配额必须由部署层完成；文档见 `00_PROJECT_CONTROL/OPEN_DOMAIN_GENERATOR_SANDBOX.md`。不得把 POSIX rlimit 描述成容器级隔离。


### 2026-12-21 production-hardening evidence update

- Strict checker executor adapter added and exercised through PostgreSQL fenced worker.
- Resource-bounded subprocess candidate generator added; process-group cleanup now also runs after normal leader exit to prevent orphan descendants.
- NGM reference workflow `50768590688`: 451 passed.
- Research-kernel CI `50768590333`: Python 3.11/3.12/3.13 each 416 passed, 3 skipped; PostgreSQL 16 integration 30 passed; compileall/schema checks passed.
- Both increments remain reference adapters, not independent checker implementation or complete hostile-code sandbox. Production KMS/PKI, container/microVM isolation, cross-store saga recovery, real Provider and operational acceptance remain outstanding.


### Signed checker identity binding (2026-12-21)

Proof revalidation receipts now optionally sign `checker_ref`. The executor pins the checker reference, asks the signer to include it, and validates it after signing. A verifier can pin the expected checker identity and reject other/legacy-unbound receipts. Legacy receipts with empty checker_ref retain their original canonical signature shape; enabling checker pinning intentionally requires re-issuance/revalidation for old receipts.

Latest CI: NGM reference 452 passed; Python 3.11/3.12/3.13 each 417 passed / 3 skipped; PostgreSQL 16 30 passed.


### Durable OpenDomain run ledger storage primitive

Added PostgreSQL migrations 023/024 and `PostgresOpenDomainRunStore` with tenant RLS, least-privilege runtime grants, monotonic saga state transitions, CAS versions, append-only payload fields, per-tenant event hash chain, idempotent begin/advance and repeatable-read integrity audit. Tests cover tenant isolation, concurrent begin, immutable payload and runtime event write denial.

CI: NGM reference 454 passed; Python 3.11/3.12/3.13 each 417 passed / 3 skipped; PostgreSQL 16.16 32 passed.

**PARTIAL:** ledger is not yet integrated into `OpenDomainPipeline.run/run_scoped`; end-to-end crash recovery remains open.


### OpenDomain durable saga integration — reference kernel complete

`OpenDomainPipeline.run()` / `run_scoped()` now accept the durable run-store port and persist generation, exact evidence bundles, evidence snapshot, admission result, scope plan, scope commit and completion. Added `EVIDENCE_PREPARED` to the SQL/Python state machine. Replay reuses signed evidence bundles; scoped replay checks evidence drift and reconciles a scope commit that succeeded before the journal update. Proof-plan rebuild uses the persisted original timestamp.

A PostgreSQL end-to-end scoped recovery test now uses PostgreSQL run/evidence/candidate/local-scope stores and simulates process death after scope commit. Recovery finalizes without duplicate scope version.

CI checkpoint `c393210d...`: NGM 458 passed; Python 3.11/3.12/3.13 each 420 passed / 3 skipped; PostgreSQL 16 33 passed; compileall/schema validation passed.

**M4/M5 status:** reference-kernel crash recovery is implemented and tested. Production GA remains blocked on mandatory service composition, production auth/tenant context, KMS/HSM, real provider trust, multi-host load/chaos, backup/restore, deployment hardening, SLO/observability and security review.


### Durable runtime composition and checker process boundary

Added `create_postgres_open_domain_runtime()` to compose all four PostgreSQL stores and require durable journaling. Added a runtime guard so production-configured pipelines fail closed if the journal is removed. The factory leaves migrations to the separate deployment identity and requires a server-derived tenant context and externally supplied verifiers.

Added a resource-bounded `SubprocessIndependentProofChecker` adapter with strict JSON/idempotency protocol, minimal environment, timeout, heartbeat, POSIX limits and process-group termination. It is a process adapter only, not the checker algorithm or complete sandbox.

CI checkpoint `e1e502e4`: NGM 462 passed; Python 3.11/3.12/3.13 each 424 passed / 3 skipped; PostgreSQL 16 33 passed; compileall/schema checks passed.

**M5 remains PARTIAL:** checker algorithm/certificate semantics, external identity/KMS/HSM, complete sandbox/network isolation, multi-host performance/chaos, disaster recovery, deployment and operational acceptance remain.


### Proof Certificate v1 architecture proposal

Added `02_ARCHITECTURE/PROOF_CERTIFICATE_V1_DESIGN.md`. It specifies a proposed content-addressed derivation DAG bound to P(S), frozen scope, RuleProtocol versions, evidence and assumptions, and defines PASS/FAIL/INCONCLUSIVE boundaries plus the PostgreSQL certificate-store and checker-executor integration sequence.

**This is a proposal, not implemented functionality.** Current LocalProofRecord has a certificate digest but no certificate-body artifact store; the subprocess adapter receives metadata only. A complete independently replayable proof system remains a blocking production gap.


### Proof certificate v1 artifact pipeline

Implemented the canonical certificate model (scope/proof binding, RuleProtocol digest, per-node rule digest, derivation DAG validation), immutable in-memory and PostgreSQL stores, tenant RLS/event-chain audit, executor artifact lookup/binding and subprocess certificate handoff. PostgreSQL runtime composition now exposes the certificate store as part of the NGM runtime bundle.

CI checkpoint `3d1712e0`: NGM 469 passed; Python 3.11/3.12/3.13 each 430 passed / 3 skipped; PostgreSQL 16 34 passed; compileall/schema checks passed.

**Still open:** independent deterministic RuleProtocol evaluator, certificate compiler from SIR/P(S), source evidence verification in the checker, KMS/HSM attestation and complete sandbox deployment. A structurally valid certificate must not be treated as a valid proof.


### Bounded finite-rule certificate checking

Added a reference checker for one-node, dependency-free ProofKind.INSTANCE certificates. It binds the signed active RuleRecord/version/body digest, finite-rule expression hash, semantic version, evidence snapshot membership, exact evidence payload fact and assumptions. It detects verified contradictions and returns INCONCLUSIVE for unresolved conflicts, out-of-domain assignments or unsupported proof shapes.

Added exact immutable rule lookup and a tenant/claim/scope-filtered PostgreSQL evidence snapshot query. CI checkpoint `ecbb1076`: NGM 475 passed; Python 3.11/3.12/3.13 each 436 passed / 3 skipped; PostgreSQL 16 34 passed; compileall/schema checks passed.

**M5 remains PARTIAL:** multi-node proof DAG replay, external proof dependencies, broader RuleProtocol semantics, certificate compiler, process-isolated production checker deployment, KMS/HSM, provider trust, multi-host load/chaos, backup/restore and operational acceptance remain.

### 2026-12-21 — tenant-bound evidence replay hardening

- Evidence snapshots now carry authenticated tenant identity into their canonical digests across SQLite and all PostgreSQL snapshot projections; evidence-domain projection digests retain that binding.
- Open-domain scoped replay, finite proof checking and relation graph construction reject untagged/cross-tenant evidence snapshots when tenant-scoped proof context is required.
- Multi-claim scope journal decoding preserves tuple-typed related-claim lineage; relation evidence aggregation now computes support/refutation bits without collapsing contradictory evidence.
- Regression tests cover multi-claim PostgreSQL snapshots, tenant digest binding, related-claim lineage and cross-tenant/untagged rejection.
- Verified HEAD 64f3449fe7be02d33d05947ac957932ed8cfd3cb1c97676523ad92199455ad4a: Python 3.11/3.12/3.13 each **521 passed / 3 skipped**; PostgreSQL 16.16 **42 passed**; reference-kernel **568 passed**; all workflow jobs successful.

**Next M5/M3 gate:** implement the V2 compositional proof-certificate schema and deterministic finite-rule/2 evaluator, then integrate per-node claim/evidence/rule/assumption checks and trusted root target-contract verification. Unsupported semantics and any resource-budget breach remain INCONCLUSIVE. Do not enable multi-node PASS until differential replay and adversarial binding tests pass.

**Release boundary unchanged:** NGM remains Research Kernel / Engineering Candidate. KMS/HSM/PKI custody, immutable checker image provenance, external container/network/filesystem/syscall sandboxing, deployed provider/readback, backup/restore, load/chaos/security testing and production operational acceptance remain open.


### 2026-12-21 — immutable scope snapshot binding for compositional proof replay

- FiniteRuleCompositionalCertificateChecker now resolves open_domain_scope_snapshot_ref through a durable scope-snapshot provider and compares the verified snapshot's LocalScope with the exact old/new proof scope.
- The PostgreSQL OpenDomain run journal is injected as the checker provider by the production-shaped runtime factory.
- Missing, invalid, or mismatched committed snapshots fail closed as INCONCLUSIVE.
- CI: reference kernel 609 passed; Python 3.11/3.12/3.13 each 562 passed / 3 skipped; PostgreSQL 16.16 42 passed. All jobs succeeded at 1d65e303bb.

**Next gate:** package and independently replay all proof inputs (scope snapshots, target contract, rules, evidence payloads/receipts, revocation/time state and certificate DAG) behind a separately trusted checker with pinned verification keys and a bounded execution sandbox. The in-process checker plus subprocess transport is not yet a production trust boundary.

### 2026-12-21 — signed evidence revocation snapshot closure

- EvidenceStoreSnapshot now carries signed revocation receipts in SQLite and PostgreSQL full/scoped snapshots; non-empty revocation sets are part of the canonical source digest and EvidenceDomainSnapshot projection reference.
- EvidenceGraph treats a revocation receipt as a hard block even if a caller attempts to restore the record's verification flag; it also verifies the revocation signature when the verifier is configured.
- Both finite-rule proof checker profiles require a revocation verifier whenever the frozen evidence snapshot contains revocations. Missing or invalid revocation verification is INCONCLUSIVE; a verified revocation of evidence used by the certificate makes the prior proof FAIL.
- CI at c49740f897: reference kernel 610 passed; Python 3.11/3.12/3.13 each 563 passed / 3 skipped; PostgreSQL 16.16 42 passed. All jobs successful.

**Next gate:** build a canonical replay-input bundle containing frozen old/new scope snapshots, tenant-bound evidence and revocation receipts, exact rule records/publication receipts and expressions, target contract, task/plan/proof and certificate DAG; verify it in a separately trusted checker process using pinned asymmetric trust roots and explicit resource/termination budgets.