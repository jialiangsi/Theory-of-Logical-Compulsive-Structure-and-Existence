# Proof Revalidation Worker — Runtime Contract

状态：**Research Kernel orchestration implementation**。这是 checker executor 与 PostgreSQL fenced persistence 之间的运行时编排层，不是生产准入声明。

## 1. 信任边界

运行链路：

`PostgreSQL claim_tasks` → `leased task + fencing token` → `read-only checker executor` → `signed ProofRevalidationReceipt` → `PostgresProofRevalidationStore.apply_receipt` → `independent verifier + atomic outcome/proof/event persistence`

职责严格分离：

- Worker 只负责领取任务、读取不可变 plan/proof、续租、调用 checker executor、提交其返回的 receipt。
- Executor 负责执行实际 checker，并返回由受信任 signer 签发的 receipt。Executor 必须把 `task.task_id` 作为稳定 idempotency key，以处理 worker 崩溃后可能发生的重复调用。
- Worker 不生成 checker 结论、不自行签名、不直接写入或提升 proof。
- Store 在事务内再次校验 receipt、签名、task/proof/scope 绑定、lease owner/token/fencing/expiry，并原子写入 receipt、PASS-only 新 proof、task terminal state 与审计事件。
- Historical proof 永远保留；非 PASS receipt 不创建新 proof。
- Executor 抛错、超时、进程崩溃或无法提交时，task 保持 PENDING；租约到期后由下一 worker 以更高 fencing token 重新领取。没有可信 receipt 时，worker 不得伪造 FAIL/INCONCLUSIVE 结果。

## 2. Executor 接口

实现 `ProofRevalidationExecutor.execute(plan, task, proof, *, idempotency_key, heartbeat)`：

- `plan`、`task`、`proof` 是 store 中的已验证对象。
- `idempotency_key` 固定为 `task.task_id`，跨 worker retry 不变。
- 长时间运行时必须周期性调用 `heartbeat()`；返回值是续租后的 `ProofRevalidationLease`。续租失败应立即停止/取消 checker 工作，不可继续计算后提交。
- 返回 `ProofRevalidationReceipt`，由独立授权的 signer 签名；Worker/store 会再次验证，Executor 的返回值本身不构成信任。
- Executor 应是只读检查器。若 checker 内部会触发外部副作用，必须单独建立幂等和补偿边界，不能把副作用放进 proof-check 流程。

## 3. 运行方式

`ProofRevalidationWorker` 依赖支持 `claim_tasks`、`renew_lease`、`get_plan`、`get_proof`、`apply_receipt` 的 store；当前正式实现目标是 PostgreSQL adapter，并应启用 `require_worker_lease=True`。

调用方负责调度 `run_once(limit=N)`、进程生命周期、限流、退避、健康检查、指标、结构化日志和 shutdown。Worker 本身不启动后台线程、不持有全局循环，也不假设单进程常驻。

结果：
- `APPLIED`：receipt 已由 store 验证并原子落库；具体 PASS/FAIL/INCONCLUSIVE 读取 `outcome.status`。
- `RETRYABLE_FAILURE`：本次没有成功应用 receipt，task 保持待处理；只返回异常类型，不泄露异常文本或密钥。由调度器监控 lease expiry 后重试。

## 4. 生产部署前必须补齐

- 将参考 HMAC verifier 替换为 KMS/HSM/PKI-backed signer/verifier，落实 signer 身份、权限、密钥轮换、吊销和审计。
- 为 checker executor 提供真实独立验证实现、可信证书格式、依赖/证据引用解析和 checker 版本治理。
- 为 executor 加入超时、取消、资源隔离、沙箱、并发上限、租户配额和幂等存储。
- 生产服务需实现调度器、metrics/tracing、告警、dead-letter/人工复核策略、备份恢复和灾难恢复演练。
- 进行真实部署环境的多 worker 并发、进程 kill、网络分区、DB failover、过期 receipt、旧 fencing token、重放、恶意/错误 signer、压力和安全测试。

因此本模块闭合了一个可测试的编排接口，但不等于真实 checker 已接入，也不等于 Production GA。


## 5. Strict checker executor adapter (NGM increment)

`src/lcse_nextgen/checker_executor.py` now provides `ProofRevalidationCheckerExecutor`, a concrete adapter for the worker's executor port.

Its boundary is deliberately narrow:
- validates exact plan/task/proof/scope binding and requires the stable `task.task_id` idempotency key;
- refreshes the worker lease before entering checker execution and passes the heartbeat callback through;
- accepts only a typed `CheckerDecision` with canonical dependency/evidence/assumption references;
- pins both `checker_ref` and `checker_version` to deployment configuration;
- requires an aware clock and bounds receipt TTL to 1–86400 seconds;
- delegates attestation to a separate signer port and checks that the returned signed receipt preserves every decision field and exact task/proof/scope/time binding;
- fails closed on malformed, unregistered, non-canonical, or mutated checker/signer output.

This is an adapter, **not** the independent checker implementation, process sandbox, or production signer. A deployment must implement `IndependentProofChecker` in a separately controlled process/service, with immutable evidence/scope resolution, explicit CPU/memory/deadline/network quotas and cancellation. The `ProofRevalidationReceiptSigner` must be backed by KMS/HSM/PKI with issuer authorization, rotation and revocation. HMAC remains suitable only for deterministic reference tests.

New tests in `tests/nextgen/test_checker_executor.py` cover happy-path binding, wrong idempotency key, checker identity mismatch, non-canonical refs, signer mutation and naive clock rejection. PostgreSQL CI now also runs the dedicated fenced proof-revalidation store/worker suite, rather than only the migration aggregate suite.


## 6. Latest PostgreSQL worker integration

The PostgreSQL 16 suite now runs the strict `ProofRevalidationCheckerExecutor` adapter through `ProofRevalidationWorker` and `PostgresProofRevalidationStore`, including lease renewal and receipt application. The reference workflow reports 451 passed; PostgreSQL integration reports 30 passed. This proves the adapter contract composes with the tested PostgreSQL fencing path, not that the checker algorithm or signer is production-grade.


## 7. Checker identity is part of the signed receipt

The proof revalidation receipt now optionally carries `checker_ref`, and the field is included in the signed canonical body when non-empty. The executor supplies its configured checker pin to the signer and verifies the returned field. Production verifier configuration must pin the expected checker identity, not merely signer_id or checker_version.

Legacy receipts without checker_ref retain their old signature body, but a verifier configured with a checker_ref intentionally rejects them. Production rollout must explicitly re-attest or invalidate legacy receipts; do not silently treat unbound historical receipts as bound to the new checker identity.

Verified CI at the corresponding code checkpoint: NGM reference 452 passed; Python matrix 417 passed / 3 skipped each; PostgreSQL 16 integration 30 passed.
