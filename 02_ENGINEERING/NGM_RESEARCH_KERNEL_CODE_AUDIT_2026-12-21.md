> **HISTORICAL CODE AUDIT — SUPERSEDED 2026-12-26:** The active-branch implementation has advanced substantially. Use [NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md](../00_PROJECT_CONTROL/NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md), [NGM_ENGINEERING_UNIT_REGISTRY_V2.md](../00_PROJECT_CONTROL/NGM_ENGINEERING_UNIT_REGISTRY_V2.md), and [POSTGRES_MIGRATION_AUDIT_2026-12-26.md](../00_PROJECT_CONTROL/POSTGRES_MIGRATION_AUDIT_2026-12-26.md) for current status. This audit is historical only.

# NGM Research Kernel 源码审计初报

版本：0.1.0  
日期：2026-12-21  
对象：`research/m0-source-integration` 分支上的 `src/lcse_nextgen`  
状态：PARTIAL CODE REVIEW；不是安全审计、形式化证明或生产准入。

## 1. 审计对象已确认

研究分支包含：
- 58 个 `src/lcse_nextgen` 文件/目录条目；
- 38 个 `tests/nextgen` 测试文件；
- PostgreSQL 迁移 `001—022`；
- Python 包 `lcse-nextgen-middleware-research-kernel 0.1.0a1`；
- SIR JSON schemas 与 CI workflow。

这是一套独立于 DEV-0.17 ZIP 的 NGM research kernel。DEV-0.17 仍是历史基线/兼容桥来源，不是 NGM 当前代码。

## 2. 已复核模块与其职责

| 模块 | 已确认的实现职责 | 当前边界 |
|---|---|---|
| `model.py`, `kernel.py`, `checker.py` | 结构对象、N mind、ThinkGraph、运算契约、主验证与第二路径 checker | checker 是同一代码库内实现多样性，不是第三方独立证明器 |
| `eag_ps.py`, `evidence.py`, `ps_evidence.py`, `ps_trust.py` | 有限候选生成/证书、四值证据图、P(S) evidence projection、frame trust binding | 有限 grammar；HMAC 为参考验证器，不是生产 PKI/KMS |
| `open_domain.py` | OpenDomainPipeline、候选/证据/形式检查适配器、统一证据快照、局域 scope 流程 | Generator/EvidenceProvider/FormalCandidateChecker 是注入式 Protocol；没有通用开放域外部适配器 |
| `open_domain_scope.py` | 对象域/语义域/证据域三轴快照、参数摘要、scope digest、delta 重算校验 | 摘要格式正确不等于底层数据来源真实可信，必须由可信服务端快照解析器负责 |
| `locality.py` | 局域依赖闭合、UNKNOWN/CONFLICT/资源限制/不可判定/超范围等呈现状态、ProofImpact 分类 | 局域闭合只对当前 scope；没有全域完备承诺 |
| `locality_store.py`, `postgres_locality_store.py` | SQLite/PostgreSQL scope version、CAS、proof lineage、proof impact、审计事件 | proof 记录初始状态是 RECORDED_UNVERIFIED；哈希链本身不是 WORM |
| `proof_revalidation.py`, `postgres_proof_revalidation_store.py`, `proof_revalidation_worker.py` | proof revalidation plan/receipt、持久化任务、lease/fencing/worker orchestration | Checker executor 仅定义 Protocol；真实 checker executor、生产签名与跨服务信任根未实现 |
| `sir.py`, `sir_v2.py`, `sir_v2_protocol.py`, `sir_v2_backend.py`, `dsl_to_sir_v2.py` | SIR/0.1、SIR/0.2、证据绑定、RuleProtocol 投影、DSL lowering、backend artifact | 规范仍为研究版；转换和语义保持尚未由独立 checker/后端实测全覆盖 |
| `rules.py`, `operations.py`, `planning_contracts.py` 及 stores | 规则位阶、操作定义、PlanContext、backend profile、finite rule expression registry | HMAC authority 是研究内核信任模型，不是生产密钥管理 |
| `v5_bridge.py` | NGM SIR/0.1 到 V5 DEV-0.17 的 fail-closed 有限兼容桥 | 仅有限单结构子集；不代表 RuleProtocol 与 SIR 完全等价 |
| `compiler.py` | SIR 到 RuleProtocol/backend 的匹配与语义字段核对 | Preservation certificate 当前是本地 digest 自校验，不是外部签名证明或形式化语义保持证明 |

## 3. 已确认的工程优势

1. 开放域不是裸“无限输入”：对象域、语义域、证据域被明确快照化。
2. ScopeExpansionDelta 能从前后快照重算，不只相信调用方提交的 flag。
3. LocalScope/ProofImpact 明确禁止旧证明被静默扩大到新范围。
4. UNKNOWN、CONFLICT、UNDECIDABLE、OUT_OF_SCOPE、RESOURCE_LIMIT 等不同状态没有简单折叠为 FALSE。
5. OpenDomainPipeline 对候选生成数量设置 1—256 admission bound，超限在证据/候选持久化前拒绝。
6. 证据在候选评估前形成同一冻结快照；每轮会重评证据，避免旧 admission receipt 掩盖新增、冲突或撤销证据。
7. PostgreSQL stores 有 tenant context、事务和 CAS；迁移采用 checksum、advisory lock、runtime role 分离及 least-privilege grants 的设计。
8. Proof revalidation worker 不自行伪造 checker receipt；外部 executor 提供 receipt，store 侧验证并原子应用。

## 4. 高优先级缺口 / 风险

### P0 — 真实信任根与 checker 执行

- `ProofRevalidationExecutor` 目前是 Protocol；没有可用于生产的独立 checker executor。
- HMAC verifiers 在测试和参考实现中可用，但不能替代 KMS/HSM/PKI、issuer registry、key rotation、revocation 和审计授权。
- `checker.py` 是同一仓库的第二路径实现；共享数据模型/语义假设仍可能产生共同模式错误。必须增加第三方 checker 或独立可执行 checker 契约，并用差分反例测试。
- `compiler.py` 的 semantic preservation certificate 通过 digest 自检，不能单独作为可信语义保持证明。

### P0 — PostgreSQL 真实验收尚未发生

- 迁移与真实 PostgreSQL 集成测试代码存在，fixture 需要 `LCSE_TEST_POSTGRES_DSN`。
- 当前 `.github/workflows/ci.yml` 没有 PostgreSQL service，也没有设置该环境变量。
- 因而当前 Python 3.11/3.12/3.13 CI 的 SUCCESS 仅能证明非 PostgreSQL 测试、compileall 和 schema JSON 检查通过；PostgreSQL fixture 会 skip。
- 必须增加独立 PostgreSQL 16 CI service job，并在真实非 owner runtime role 下运行全部迁移、RLS、FORCE RLS、tenant isolation、权限负向测试和故障回滚测试。

### P1 — 开放域 admission bound 不是资源沙箱

`OpenDomainPipeline.run` 先调用 `generator.generate(request)`，随后才检查返回候选数量是否超过 `max_candidates`。该限制能拒绝超量结果，但不能限制 generator 生成阶段的 CPU、内存、网络、递归或时间消耗。生产部署必须将生成器放入受限 worker/process/container，配合 deadline、memory/CPU quota、egress policy、输入大小限制和取消/终止能力。

### P1 — 证据与范围更新的跨存储一致性

OpenDomainPipeline 会在独立 store 操作中追加证据、更新候选、扩展 LocalScope 并生成 proof plan。它们不构成跨多个 stores 的单一数据库事务。需要明确：
- 部分成功后的恢复协议和幂等键；
- Evidence append 成功而 scope CAS 失败时的重试/补偿；
- 同 claim/scope 并发证据写入对快照边界的影响；
- scope expansion 与 proof registration 的线性化点；
- 跨服务部署时 outbox/event relay 与 readback 契约。

当前代码对 LocalScope head 使用 CAS/锁，是重要基础，但不能自动覆盖所有跨存储事务边界。

### P1 — 服务层和部署层不完整

当前包是 research kernel，不是完整产品服务。仍需认证 API、服务端 tenant context、密钥/权限配置、队列/调度器、真实 checker adapter、外部 Provider adapter、Readback adapter、部署与回滚、观测、备份/恢复、限流、SLO 和运营手册。

### P2 — 形式语义覆盖

- EAG-PS 仍是声明有限 grammar 的枚举/证书机制。
- 结构关系 R(Sn)、更一般结构代数、复杂组合/动态结构演化和跨域证明仍未形成通用闭包。
- Nmind/ThinkGraph/Event 的调度语义、终止性、资源模型和并发冲突规则需继续形式化。
- 唯一性/完备性/确定性/最小性需按结果呈现、语义外延、候选语言、证据闭包和成本模型分层定义，不能把一个 finite PASS 推广为开放域定理。

## 5. CI 证据

研究分支 commit `dfbdf07beed0aa56e98727a87c934c632cbe82cef2751b4771a64dfd9ec4ae9e` 对应 GitHub Actions run `50762279803`：
- Python 3.11 / pytest：SUCCESS；
- Python 3.12 / pytest：SUCCESS；
- Python 3.13 / pytest：SUCCESS；
- 每个 job 均运行 pytest、compileall、JSON schema syntax validation。

由于 PostgreSQL DSN 未配置，这不是 PostgreSQL 集成验收。当前恢复会话本地容器无法直接访问 GitHub 网络，故源码复核以仓库内容和 GitHub Actions 结果为证；未声称本地完整运行 NGM 测试集。

## 6. 下一阶段审计顺序

1. 完成 NGM 所有模块/测试与源码哈希登记，建立理论条款—代码路径—测试用例矩阵。
2. 对 OpenDomainPipeline + ScopeSnapshot + LocalScope + proof revalidation 做完整状态机审计和并发故障模型。
3. 增加 PostgreSQL 16 CI job，使现有集成 fixture 真正执行。
4. 设计/实现可信 checker executor 接口和可独立部署参考 checker。
5. 加入 generator sandbox/资源预算执行器。
6. 明确跨 stores 部分成功恢复、幂等和 readback 机制。
7. 再推进服务 API、身份授权、KMS/PKI、真实 Provider 和生产部署。
8. 以上完成后才进入生产验收，不以当前 research-kernel CI 成功宣称 Production GA。

## 7. 结论

NGM 已经拥有比 DEV-0.17 更完整的开放域局域结构研究内核，包含可追溯的三轴 scope、证据图、P(S) 投影、SIR/0.2、RuleProtocol 投影、局域 proof impact、PostgreSQL stores 和 proof worker 基础。它应当作为下一代中间件的主研发基线。

但当前的关键瓶颈不是继续增加概念模块，而是把已有机制推进到可信执行闭环：真实 PostgreSQL 验收、独立 checker、生产信任根、资源沙箱、跨存储恢复和服务化部署。未完成前只能称为 NGM research kernel，不能称为成熟生产中间件。


---

## 8. PostgreSQL 16 CI 实测结果（2026-12-21，后续增量）

为避免 PostgreSQL fixture 因缺少 `LCSE_TEST_POSTGRES_DSN` 而静默 skip，新增独立 GitHub Actions job：
`PostgreSQL 16 / tenant RLS and store integration`。

首次运行发现本仓库使用 SHA-256 Git object format，PostgreSQL job 的 checkout 未初始化该格式，导致 checkout 失败；已在该 job 增加与原 Python matrix 相同的 `git config --global init.defaultObjectFormat sha256` 步骤后重跑成功。

成功运行：
- Workflow run：`50763131000`
- Commit：`30803709cc20e966f5a55a684c6b5ee6ad42e0df747a83df8d2d361a5b7c7d74`
- PostgreSQL：16.16
- Python 3.13 PostgreSQL job：`16 passed in 7.41s`
- Python 3.11 main suite：`401 passed, 3 skipped`
- Python 3.12 main suite：`401 passed, 3 skipped`
- Python 3.13 main suite：`401 passed, 3 skipped`
- 三个 Python job 均完成 compileall 和 JSON schema validation。

PostgreSQL 日志中出现的 immutable binding violation、event-head monotonicity violation、runtime DDL permission denied、RLS/lease shape constraint 等 ERROR，是测试主动执行的负向篡改/越权用例；pytest 最终 16/16 通过，属于预期拒绝，不是测试失败。

**证据边界：** 这是 PostgreSQL 16.16 GitHub Actions 容器中的真实数据库集成测试，足以把先前“PostgreSQL fixture 未运行”的限制更新为“参考内核 PostgreSQL 16 CI 集成测试已通过”。但它仍不是用户生产环境的权限、网络、KMS、备份、灾备、负载、混沌和运营验收，也不构成 Production GA。


---

## 9. 严格 Checker Executor 适配器增量（2026-12-21）

新增：
- `src/lcse_nextgen/checker_executor.py`
- `tests/nextgen/test_checker_executor.py`

适配器实现 `ProofRevalidationCheckerExecutor`，通过独立 checker port 和独立 signer port 组合，不在 worker 中自行推导 proof verdict。执行前验证 plan/task/proof/scope/幂等键绑定，刷新 lease；执行后验证 checker 身份 pin、checker version、规范化依赖/证据/假设引用、PASS 证书摘要、instance binding；签名后逐字段检查 receipt 是否与 checker decision 完全一致。Malformed response、身份不匹配、引用非规范化、签名器篡改和 naive clock 均 fail-closed。

测试覆盖：正常签发、错误幂等键、checker 身份冒充、非规范化引用、签名器改写和无时区时钟。

**证据边界：**该实现闭合的是 worker—checker—signer 的协议适配与防错边界，不是独立 checker 本身。实际证明算法、可信输入/证据解析、独立进程/服务隔离、CPU/内存/网络预算、取消机制及生产 KMS/HSM/PKI 仍未实现/验收。HMAC 仍仅用于参考测试。

另修正 PostgreSQL CI 的覆盖范围：此前专用 job 只执行 migration aggregate 测试，未执行单独的 fenced proof revalidation store/worker 测试文件。现将 `tests/nextgen/test_postgres_proof_revalidation_store.py` 加入 PostgreSQL 16 job，确保 worker heartbeat、歧义提交恢复、失败重试、错配 receipt 和 stale fencing 用例进入真实 PostgreSQL 执行。


---

## 10. Open-domain generator process/resource boundary increment（2026-12-21）

新增 `src/lcse_nextgen/subprocess_candidate_generator.py` 与对应 5 项测试。该 adapter 实现 CandidateGenerator port，使用 no-shell argv、显式环境、输入/输出字节限额、wall-clock timeout、进程组 kill、POSIX CPU/AS/file-size/NOFILE/core rlimits、临时 cwd、严格 JSON/candidate schema。stdout 通过受文件大小限制的临时文件落地，再以 max_output_bytes + 1 有界读取，避免父进程对不可信 stdout 无界内存缓冲。

新增 `00_PROJECT_CONTROL/OPEN_DOMAIN_GENERATOR_SANDBOX.md`，明确进程级限制与完整容器/microVM 沙箱之间的边界。

**证据/安全限制：**当前 adapter 不阻断网络、不提供 seccomp/AppArmor/cgroup、只读根文件系统、PID quota 或容器级身份隔离。必须由生产部署层补齐；不得称为完整沙箱。CandidateGenerator 仍是不可信候选来源，形式 checker/evidence/trust/admission 流程不变。


---

## 11. Latest hardening CI and implementation evidence (2026-12-21)

Code checkpoint: `4ac60ce307531a2a83a7402938394e74507bfa1a9de41e6e3d496392d459dffa`.

New files:
- `src/lcse_nextgen/checker_executor.py`
- `tests/nextgen/test_checker_executor.py`
- `src/lcse_nextgen/subprocess_candidate_generator.py`
- `tests/nextgen/test_subprocess_candidate_generator.py`
- `00_PROJECT_CONTROL/OPEN_DOMAIN_GENERATOR_SANDBOX.md`

Additional test:
- `tests/nextgen/test_postgres_proof_revalidation_store.py::test_postgres_worker_runs_strict_checker_executor_adapter`

CI:
- NGM reference run `50768590688`: 451 passed.
- Research-kernel CI `50768590333`: Python 3.11/3.12/3.13 each 416 passed, 3 skipped; PostgreSQL 16 integration 30 passed; compileall and JSON schema validation passed.

The process adapter's first bootstrap implementation had a literal-newline escaping defect, discovered by CI and fixed before this checkpoint. The final tested implementation constructs a newline-delimited bootstrap and applies limits before `execvpe`, avoiding unsafe `Popen(preexec_fn=...)` in multithreaded services. A follow-up process-group cleanup kills descendants even if the generator leader exits normally; dedicated regression test passed.

Remaining limitations are explicit: no actual independently implemented checker algorithm/service, no production KMS/HSM/PKI, no complete container/microVM sandbox, and no production acceptance. Do not elevate reference CI to Production GA.


---

## 12. Signed checker identity binding increment (2026-12-21)

- `ProofRevalidationReceipt` now carries optional `checker_ref` as part of its signed canonical body.
- HMAC reference verifier supports configured checker pin and rejects receipts from a different checker.
- Checker executor passes its pinned checker_ref to the signer and rejects returned receipt if the field is absent or changed.
- Legacy receipts with empty checker_ref retain the original signature body. A verifier configured with a checker pin rejects those legacy-unbound receipts; migration/re-attestation must be explicit.

CI evidence:
- NGM reference run `50769022266`: 452 passed.
- Research-kernel run `50769022449`: Python 3.11/3.12/3.13 each 417 passed, 3 skipped; PostgreSQL 16 30 passed; compileall/schema validation passed.

Remaining: checker algorithm/process implementation, production signer trust registry, and durable OpenDomain saga recovery.


---

## 13. Durable OpenDomain run ledger reference store (2026-12-21)

Added `PostgresOpenDomainRunStore`, `OpenDomainRunStorePort`, migrations 023/024, and integration tests. Database invariants include tenant RLS/FORCE RLS, state transition guard, CAS version increment, top-level payload immutability, append-only event table permissions, per-tenant hash chain and repeatable-read integrity audit. Begin uses `INSERT ... ON CONFLICT DO NOTHING` plus locked readback to be concurrency-idempotent. Phase payload delta limit is 16 MiB.

Verified CI at code checkpoint `7bcfa10d...`: reference 454 passed; Python 3.11/3.12/3.13 each 417 passed/3 skipped; PostgreSQL 16 32 passed; compileall/schema checks passed.

**Scope limitation:** storage primitive only. Pipeline has not yet been wired to journal generated candidates, evidence snapshot, admission results, scope plan and scope commit, nor to reconcile crash-after-scope-commit. End-to-end saga recovery remains not established.


---

## 14. OpenDomain durable saga orchestration integrated (2026-12-21)

Checkpoint `c393210d93b4ec24c954cbcd4cdf50e7c77a1481aa1d061573d29a75e487c7ae`.

The `PostgresOpenDomainRunStore` is now injected into `OpenDomainPipeline` via `OpenDomainRunStorePort`. The durable state machine adds `EVIDENCE_PREPARED`; exact evidence records and signed receipts are persisted before the first append. `run()` and `run_scoped()` persist generation, evidence append result, admission result, scope plan, scope commit and completion.

Recovery checks result and payload digests, evidence snapshot and scoped baseline evidence drift. The scope plan is persisted before scope CAS; if scope commit succeeds but journal commit does not, recovery checks the current head and finalizes without duplicating the scope version. The proof-plan timestamp is persisted for deterministic rebuild.

Test evidence:
- evidence append commit + simulated crash + replay exact signed bundle;
- local-scope commit + simulated crash + reconciliation;
- PostgreSQL-backed scoped recovery using PostgreSQL run/evidence/candidate/local-scope stores;
- PostgreSQL run store idempotent replay of a completed OpenDomain run.

CI: reference 458 passed; Python 3.11/3.12/3.13 each 420 passed / 3 skipped; PostgreSQL 16 33 passed; compileall/schema validation passed.

**Production limitation:** pipeline journaling remains optional for backward compatibility. Production service composition must require a tenant-bound PostgreSQL run store. KMS/HSM, external identity/provider trust, multi-host load/chaos, disaster recovery, observability/SLO and security review remain unverified.


---

## 15. PostgreSQL runtime composition and isolated checker process adapter (2026-12-21)

Checkpoint `e1e502e4`.

- Added `create_postgres_open_domain_runtime()` composing Postgres evidence, candidate, local-scope and run stores; sets `require_durable_journal=True`; migration execution remains separate.
- Pipeline invocation enforces durable journaling when configured.
- Added `SubprocessIndependentProofChecker` with absolute command/no shell, strict protocol and idempotency binding, duplicate JSON-key rejection, non-secret environment allowlist, input/output bounds, timeout, lease heartbeat, POSIX rlimits and process-group termination.
- `prlimit` is preferred over `preexec_fn` when available; fallback remains POSIX-only.
- Documented that the adapter is neither a proof algorithm nor a complete OS sandbox.

CI: reference 462 passed; Python 3.11/3.12/3.13 each 424 passed/3 skipped; PostgreSQL 16 33 passed; compileall and JSON validation passed.

**Open production gaps:** independently implemented checker and certificate semantics; container/network/seccomp/cgroup isolation; KMS/HSM; production identity and provider trust; multi-host load/chaos; backup/restore; observability/SLO; security review.


---

## 16. Proof Certificate v1 gap and next dependency (2026-12-21)

The independent checker process adapter is implemented, but repository audit shows the current `LocalProofRecord` carries only `certificate_digest` and checker metadata. No content-addressed proof-certificate body store is currently connected to `ProofRevalidationCheckerExecutor`; the subprocess request therefore contains metadata, not a replayable derivation artifact.

Added `02_ARCHITECTURE/PROOF_CERTIFICATE_V1_DESIGN.md` as a proposal only. Required next work:
- canonical P(S)/RuleProtocol/SIR-aligned certificate DAG;
- content-addressed immutable tenant-scoped certificate store;
- LocalProofRecord certificate_ref binding;
- executor artifact fetch/digest/scope verification;
- subprocess certificate payload handoff;
- deterministic RuleProtocol evaluator subset and differential/adversarial tests.

Do not claim complete independent proof verification until these are implemented and tested.


---

## 17. Proof certificate artifact pipeline implemented (2026-12-21)

Checkpoint `3d1712e0`.

Added `ProofCertificate` and `ProofCertificateNode` with canonical content addressing, proof/scope binding, RuleProtocol digest, per-node rule-body digest, topological/reachability checks and exact dependency/evidence/assumption sets. Added in-memory and PostgreSQL immutable stores; PostgreSQL migrations 025/026 add tenant RLS, 16 MiB cap, append-only audit chain and least-privilege grants.

`ProofRevalidationCheckerExecutor` can resolve a certificate using the proof record's existing certificate digest and enforce binding before calling a certificate-aware checker. The subprocess adapter now transports the verified certificate payload. PostgreSQL runtime composition includes the certificate store.

CI: reference 469 passed; Python 3.11/3.12/3.13 each 430 passed / 3 skipped; PostgreSQL 16 34 passed; compileall/schema validation passed.

**Not complete:** no full RuleProtocol evaluator or certificate authoring/compiler exists. The adapter and certificate store do not prove rule semantics; unsupported rules must be INCONCLUSIVE.


---

## 18. Bounded finite-rule certificate checker and scoped evidence query (2026-12-21)

Checkpoint `ecbb10766a6d5d7d5b7a19beb023039f84bc1992edaf6f405867b0d35dbe121d`.

Implemented:
- `FiniteDomainRuleLogicChecker.evaluate_instance()` with explicit finite-domain, active status and validity-window checks;
- `PostgresRuleStore.get_rule()` exact immutable version lookup with store integrity and publication-authority verification;
- `PostgresEvidenceStore.snapshot_for_scope()` with tenant integrity verification and filtered claim/scope retrieval;
- `FiniteRuleCertificateChecker` requiring a single ProofKind.INSTANCE node, no dependencies, exact rule body and semantic version, verified evidence payload fact binding, active assumptions and conflict detection.

CI: reference 475 passed; Python 3.11/3.12/3.13 each 436 passed / 3 skipped; PostgreSQL 16 34 passed; compileall/schema validation passed.

**Not complete:** no multi-node inference replay, no general RuleProtocol evaluator, no full open-domain theorem checker, no production checker deployment sandbox or KMS/HSM.


---

## 12. Authenticated OpenDomain boundary and PostgreSQL 16 result (2026-12-21)

Added:
- `src/lcse_nextgen/open_domain_application.py`: framework-neutral principal validation, injected principal verifier, ContextVar tenant binding, claim authorization, quota enforcement, trusted server clock and authenticated idempotency-key binding.
- `src/lcse_nextgen/postgres_claim_authorizer.py`: tenant-scoped read-only claim/scope/action grant lookup with effective-time checks and append-only revocation semantics.
- `src/lcse_nextgen/postgres_tenant_rate_limiter.py`: atomic tenant/subject/operation token bucket, policy-version reset semantics and strict input/precision validation.
- `src/lcse_nextgen/postgres_open_domain_application.py`: composition factory wiring the durable PostgreSQL OpenDomain stores, claim authorizer, rate limiter and application service to one tenant context.
- PostgreSQL migrations 027–030: token bucket + runtime grants; immutable claim grants/revocations + read-only runtime grants.
- Integration tests for tenant isolation, token-bucket atomicity/concurrency, claim grant/revocation timing, least privilege and composition wiring.
- `02_ENGINEERING/OPEN_DOMAIN_APPLICATION_BOUNDARY.md`: identity, tenant, authorization, quota and production integration boundary.

Important design correction: tenant-specific journal integrity cannot be run at process startup without an authenticated tenant. The composition factory therefore verifies schema at construction and defers the five tenant-scoped journal integrity checks to `bundle.verify_tenant_integrity()`, which must be called inside the authenticated tenant context. It does not invent a synthetic tenant to bypass the RLS boundary.

The identity provider remains injected; no in-repository fake JWT verifier is represented as production trust. Production must supply OIDC/JWT/JWKS signature, issuer, audience, expiry, revocation and token-binding verification. Claim provisioning remains an administrative operation; runtime role is read-only.

CI run for commit `54ca4d859586cbf296c165bd96357b297ca64453a939f26320aac68b38b00f1d`:
- Python 3.11 / pytest: SUCCESS
- Python 3.12 / pytest: SUCCESS
- Python 3.13 / pytest: SUCCESS
- PostgreSQL 16 / tenant RLS and store integration: SUCCESS

The subsequent documentation-only theory baseline commit does not alter runtime code. The successful run confirms the branch's current authenticated application, migration 027–030 and PostgreSQL integration tests at the tested commit. It is not a production deployment validation.

## 13. Remaining P0/P1 work after this increment

P0:
- Production identity provider adapter and externally governed claim administration.
- Independently deployed checker implementation and production signer/KMS/HSM/PKI.
- Complete SIR/RuleProtocol conformance and independent semantic-preservation verification.

P1:
- Cross-store atomicity/recovery, outbox and ambiguous commit handling.
- Full container/microVM sandbox and egress controls for generators/checkers.
- Production API service, real Provider/Readback adapters, observability and operational runbooks.
- Deployment-like load/failover/backup/restore/chaos/security testing.

The current evidence level is research implementation + unit tests + PostgreSQL 16 CI integration. It is not Production GA.


## 14. OIDC/JWT principal verifier increment (2026-12-21)

Added:
- `src/lcse_nextgen/oidc_principal_verifier.py`
- `tests/nextgen/test_oidc_principal_verifier.py`
- optional `auth` extra and PyJWT crypto test dependency
- `02_ENGINEERING/OIDC_PRINCIPAL_VERIFIER.md`

The adapter verifies asymmetric JWT signatures against an injected trusted key resolver, enforces issuer/audience/time claims, binds subject/tenant/issuer/token ID/capabilities/validity to the application principal, and requires injected revocation and credential-binding verifiers. Unknown key IDs, unsupported algorithms, malformed claims, signature failures, revoked tokens and binding failures all deny by default. The resolver is not permitted to be chosen by the request or LLM.

This closes the application-level JWT verification port with a tested reference adapter. It does **not** implement production JWKS retrieval/cache/rotation itself and does not establish a production trust root. A deployment still needs an issuer-pinned resolver, durable revocation, token-binding policy and KMS/key custody. Claim-specific access remains a separate authorization check.

Latest code checkpoint containing the adapter is commit `03cc0f2eded5f265cd19eb643ae23626c5fab0f4b0b579c419b8f0a127f54511`; CI is running at the time of this audit update. Do not mark the increment passed until the Python matrix and PostgreSQL job complete.


### OIDC verifier CI result and temporal-check correction

The first OIDC test run exposed an important clock-boundary bug: PyJWT's default temporal validation used the runner's wall clock instead of the injected trusted application clock. The verifier was corrected to disable PyJWT's host-clock temporal checks and validate `iat`, `exp`, and optional `nbf` explicitly against the injected aware timestamp and bounded leeway. It also validates the principal's own shape/time interval before key resolution.

Final verified checkpoint: commit `c00a5cb92092946f9c5380d5baff8cfd3a9e68bb29403c3de2a5349e03cfcab2`, workflow run `50788342556`:
- Python 3.11: 450 passed, 3 skipped — SUCCESS
- Python 3.12: 450 passed, 3 skipped — SUCCESS
- Python 3.13: 450 passed, 3 skipped — SUCCESS
- PostgreSQL 16: 37 passed — SUCCESS

The three skips in the general Python matrix are PostgreSQL-dependent tests, which are executed in the dedicated PostgreSQL 16 job. The PostgreSQL job passed all 37 tests.

This is reproducible CI evidence for the reference kernel and the new JWT verifier adapter. It does not remove the production trust-root requirements: deployment-pinned JWKS resolver, durable revocation, token-binding implementation, key custody and operational rotation remain mandatory.


## 15. JWKS resolver and HTTP service boundary increment (2026-12-21)

Added:
- `src/lcse_nextgen/jwks_resolver.py`: issuer-pinned JWKS key resolver with bounded in-memory cache, unknown-kid refresh throttling, strict asymmetric JWK metadata, duplicate-kid rejection and private-key-material rejection. Network transport remains injected.
- `tests/nextgen/test_jwks_resolver.py`: cache hit, unknown-kid refresh throttle, wrong issuer, malformed/private key metadata and duplicate/symmetric-key rejection.
- `src/lcse_nextgen/api.py`: optional FastAPI service boundary with bearer-principal extraction (untrusted until verified by the application), idempotency-header binding, bounded request body, liveness/readiness, and distinct 401/403/413/422/429/503 failure mapping.
- `tests/nextgen/test_api.py`: request auth, idempotency, readiness, body-size, quota and error classification coverage.
- `PostgresOpenDomainApplication.verify_schema()`: complete schema readiness probe across five runtime stores, claim authorizer and rate limiter.
- `02_ENGINEERING/OIDC_PRINCIPAL_VERIFIER.md` and `02_ENGINEERING/OPEN_DOMAIN_API.md`: trust and API deployment boundaries.

CI workflow correction: the legacy `nextgen-tests.yml` job installed only pytest and psycopg, which made optional JWT/API test modules fail collection. It now installs `.[test,postgres]`, ensuring all declared test extras are present. A test fixture also had a duplicate `headers` keyword; corrected.

Verified checkpoint: commit `f9dda94ba5cfcfeea5f7f6eb52cfd107ced34a336e856ee180d41a9b8cfd4fc3`, run `50789631102`:
- Python 3.11: 460 passed, 3 skipped — SUCCESS
- Python 3.12: 460 passed, 3 skipped — SUCCESS
- Python 3.13: 460 passed, 3 skipped — SUCCESS
- PostgreSQL 16 integration: 37 passed — SUCCESS

The 3 skipped cases in the general matrix are PostgreSQL-dependent; all such tests are run in the dedicated PostgreSQL 16 job. This checkpoint validates the reference API and JWKS resolver tests in CI. It does not validate deployment transport security, actual issuer JWKS endpoints, production key rotation/revocation, or a production ASGI deployment.

### Remaining service/identity gates

- Injected JWKS transport still needs production TLS/redirect/DNS/egress/response-size policy and issuer metadata pinning.
- Revocation and credential-binding ports still need production implementations.
- API is a narrow OpenDomain admission endpoint, not the side-effect execution gateway; no generic action execution endpoint is exposed.
- Production deployment still needs gateway rate limits, request deadlines, TLS, trusted proxy policy, secrets, telemetry, SLOs, rollback and operational controls.


## 16. Asymmetric P(S) trust and traceability checkpoint

Added `Ed25519PSTrustSigner` and `Ed25519PSTrustVerifier` in `src/lcse_nextgen/ed25519_ps_trust.py`. The signer accepts a narrow `sign(bytes) -> bytes` port so a deployment can delegate signing to KMS/HSM without exposing private key material to the application. The verifier pins verifier/checker/issuer identity and binds the exact P(S) certificate digest, target, identity contract, scope, semantic version and evidence snapshot digest, plus validity window and Ed25519 signature. HMAC remains a test/reference implementation.

Added `tests/nextgen/test_ed25519_ps_trust.py` for valid signatures, binding tampering, expiry, verifier/key identity and an external signing port. Added `00_PROJECT_CONTROL/THEORY_TO_NGM_TRACEABILITY_MATRIX.md` to map theory obligations to implementation, tests and current maturity.

Verified checkpoint `b5c8626750c2a9f688e307412b191fff811dd5c6d59eee750b0f0d0ec3a3b5bf`, workflow run `50792125855`:
- Python 3.11: 466 passed, 3 skipped, 1 warning — SUCCESS
- Python 3.12: 466 passed, 3 skipped, 1 warning — SUCCESS
- Python 3.13: 466 passed, 3 skipped, 1 warning — SUCCESS
- PostgreSQL 16: 37 passed — SUCCESS

The remaining Python warning was Starlette's deprecation warning for its TestClient/httpx adapter. The API tests have since been changed to use httpx ASGITransport directly; this test-harness-only adjustment is undergoing a fresh CI run. Node/GitHub Actions runner deprecation notices are external workflow-runtime warnings.

Ed25519 is a reference asymmetric primitive, not a complete trust infrastructure. Production still requires a managed KMS/HSM or isolated signer, public-key registry and rotation/revocation, independent checker service and operational separation.


## 17. Crash-resumable RuleProtocol execution coordinator

Added `src/lcse_nextgen/protocol_coordinator.py` and exported `ProtocolExecutionCoordinator` / `ProtocolValidationDecision`. The coordinator drives the versioned lifecycle through validation, evidence/human pause, authorization, idempotent provider begin/execute, unknown-outcome reconciliation, independent readback, compensation and manual recovery. Every transition uses the store's expected-version CAS and configured receipt verifiers. It never manufactures provider receipts.

Added Ed25519 receipt sign/verify support for authorization, execution, compensation and readback, with execution and compensation verifier instances pinned to a provider identity. Added coordinator integration tests for full verified commit, lost provider response and idempotent resume, UNKNOWN→reconciliation, readback mismatch→compensation, evidence/human pause-resume, DENY, actor/capability binding, unresolved manual recovery and durable request loader.

A coordinator test exposed that SQLiteProtocolStore stored verifier dependencies but did not pass them to `transition_protocol()` unless explicitly supplied on every call. It now applies configured defaults, matching PostgreSQLProtocolStore. This is covered by coordinator tests.

Verified checkpoint `06bcdb54f4d8bfab0141a9df642bdfbd0198092bc23163e5b4a3db7e5aa7e62e`, run `50795109402` and `50795070734`:
- NGM reference-kernel suite: 521 passed.
- Python 3.11/3.12/3.13: 479 passed, 3 skipped each.
- PostgreSQL 16 integration: 37 passed.
All jobs succeeded.

### Explicit residual coordinator limits

- Production requires a durable canonical request/SIR loader; ProtocolLifecycle stores hashes and references, not the complete request/SIR.
- Provider begin/execute/reconcile must be idempotent by the same protocol idempotency key. A timeout leaves the record in its pending state; retries must not create a second side effect.
- Validation, authorization, provider, readback and compensation implementations are injected; the coordinator does not supply their external trust roots.
- `COMPENSATED` currently means the compensation provider signed SUCCESS. It does not yet prove independently that the original target state was restored; a compensation-readback contract and verifier are still required.
- The coordinator is tested against SQLite reference persistence. A full PostgreSQL tenant-bound coordinator end-to-end test and deployment worker/queue are still required.


---

## 18. Committed open-domain scope replay binding (2026-12-21)

The finite-rule compositional proof checker now accepts an explicit scope_snapshot_provider. When a proof's old scope or proposed new scope carries an open_domain_scope_snapshot_ref, the checker resolves that immutable reference through the durable OpenDomain run journal, verifies the snapshot, converts it back to LocalScope, and requires exact equality with the scope being revalidated. Missing provider, absent/malformed snapshot, validation errors, or any scope mismatch return INCONCLUSIVE; they do not become a PASS or a guessed failure. The PostgreSQL runtime composition wires PostgresOpenDomainRunStore as this provider.

Regression coverage includes:
- Open-domain scope ref without a committed snapshot provider → INCONCLUSIVE.
- Exact committed scope snapshot → normal compositional proof evaluation.
- Snapshot resolves to a different scope → INCONCLUSIVE.
- Runtime factory binds the same tenant-scoped durable run store as the checker resolver.

This closes an important trust gap between a caller-supplied LocalScope and the immutable OpenDomain scope record. It does not by itself prove that the underlying semantic claims/evidence are true; those remain governed by independent evidence and proof checks.

Verified checkpoint:
- Commit: 1d65e303bb1cde2cf38cf44f4fe18f993f74851a5a125f012da51a868f0a456e
- Reference-kernel run 50844705855: **609 passed**.
- Research-kernel CI run 50844705602:
  - Python 3.11: **562 passed, 3 skipped**
  - Python 3.12: **562 passed, 3 skipped**
  - Python 3.13: **562 passed, 3 skipped**
  - PostgreSQL 16.16 tenant RLS/store integration: **42 passed**
- All jobs SUCCESS.

The three general-matrix skips are PostgreSQL-dependent tests; the dedicated PostgreSQL 16.16 job executes the relevant integration suite. This is research-kernel CI evidence, not production deployment acceptance.

### Next engineering gate

The next gate is not another metadata-only proof field. It is an independently replayable proof-input package and checker boundary that can verify the exact frozen scope, rule semantics, target contract, evidence payloads, verification receipts, revocation/time state, and certificate DAG without trusting the worker's in-process objects. The checker must have pinned public trust roots, bounded execution, explicit resource/termination outcomes, and differential/adversarial test vectors. Until that is implemented and independently operated, compositional PASS remains a bounded reference-kernel result, not a production-grade proof guarantee.

---

## 19. Signed evidence revocation is now part of immutable snapshots (2026-12-21)

SQLite and PostgreSQL EvidenceStoreSnapshot now preserve the signed EvidenceRevocationReceipt set, include non-empty revocation receipts in the canonical snapshot digest, and carry the receipt set into scoped multi-claim projections. EvidenceDomainSnapshot validates the source digest and binds the filtered revocation set into the projection reference. EvidenceGraph rejects an evidence ID if any revocation receipt is present, exposes explicit revocation-signature verification, and includes revocations in assessment snapshot digests. Both finite-rule checker profiles receive the independent revocation verifier; a snapshot containing revocations without that verifier, or with an invalid receipt, returns INCONCLUSIVE. Relation graph construction also carries the revocation set.

Regression coverage now verifies:
- Revocation receipt survives SQLite and PostgreSQL full/scoped snapshots.
- Scoped evidence-domain projection reports REVOKED and is digest-bound to the revocation receipt.
- A record cannot be restored to VERIFIED while its revocation receipt remains present.
- Compositional proof replay without a revocation verifier is INCONCLUSIVE; with a valid revocation receipt for proof evidence it returns FAIL (the prior proof no longer holds).

Verified commit c49740f897cd9e624439d260e681f94b7b50f1a31f46ea908f941ff6ad9229a5:
- NGM reference kernel: **610 passed**.
- Python 3.11/3.12/3.13: **563 passed, 3 skipped** each.
- PostgreSQL 16.16 tenant RLS/store integration: **42 passed**.
- All workflow jobs SUCCESS.

This strengthens the evidence lifecycle but does not make the HMAC reference verifier a production public-key trust system. The next gate remains an independently replayable proof-input bundle, pinned asymmetric trust roots/KMS integration, and a separately deployed bounded checker.