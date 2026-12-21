# PostgreSQL RuleProtocol 存储：租户隔离与 RLS 参考实现

状态：已实现并通过 PostgreSQL 16 非超级用户集成测试；不是全系统生产 GA。
代码：src/lcse_nextgen/postgres_protocol_store.py
测试：tests/nextgen/test_postgres_protocol_store.py
分支：research/m0-source-integration

## 1. 安全边界

PostgresProtocolStore 必须注入 tenant_context: () -> str。它由服务端认证上下文提供，不得从模型生成文本、客户端请求体或未经验证的用户字段直接取得。缺少 tenant_context 时构造失败；tenant ID 必须是非空、规范化且长度受限的字符串。

每个事务通过 set_config('lcse.tenant_id', tenant_id, true) 设置事务局部上下文。两个持久化表均启用并 FORCE ROW LEVEL SECURITY：

- lcse_protocol_lifecycle
- lcse_protocol_transition_event

RLS policy 以 tenant_id = current_setting('lcse.tenant_id', true) 限制 USING 和 WITH CHECK。查询还显式附加 tenant_id 条件，形成数据库策略和应用查询的双重约束。

协议 ID 保持全局唯一，防止不同租户复用同一 protocol_id 后发生跨租户回执绑定歧义；幂等键和 nonce 当前也保持全局唯一。

## 2. 审计链与并发

- 审计事件摘要将 tenant_id 纳入哈希体，事件不能跨租户重放而保持相同摘要。
- 生命周期与事件使用租户复合外键关系。
- transition 使用 SELECT ... FOR UPDATE + expected_version CAS。
- get/events/verify_audit_chain 使用 REPEATABLE READ，使生命周期快照与事件链校验来自同一 MVCC 快照。
- events() 在返回审计事件前先验证整条链；完整性失败则拒绝返回。
- 回执仍需由独立 verifier 重新验证；HMAC 只是参考机制，不是生产 KMS/PKI。

## 3. 集成测试证据

GitHub Actions 的 NGM reference kernel workflow 启动 PostgreSQL 16。测试夹具创建 NOSUPERUSER、NOBYPASSRLS 的独立应用角色，由该角色拥有测试 schema 并执行实际读写；测试分别以两个 tenant_context 访问，并直接验证另一租户的 lifecycle/event 行不可见。

当前提交 b84f1784a2e813511a1eabf64a5be81ea01e0057b01ec17db419c3d0807a4053：
- NGM reference kernel：352 passed（run 50716761202）。
- Python 3.11/3.12/3.13 research-kernel CI：成功（run 50716761128）。

此前曾使用 PostgreSQL 超级用户运行 RLS 可见性测试，超级用户绕过 RLS，测试失败。测试已改为非超级用户应用角色后重新通过。这个失败属于测试环境角色配置问题，不能把超级用户下的可见性结果当作 RLS 证据。

## 4. 生产部署必须保留的限制

1. PostgreSQL 超级用户和 BYPASSRLS 角色可以绕过 RLS；生产应用连接角色必须为 NOSUPERUSER、NOBYPASSRLS，且不能持有不必要的表所有权/角色提升权限。
2. 当前 adapter 在 initialize() 中执行 CREATE TABLE/ALTER TABLE/DROP POLICY/CREATE POLICY，适合隔离参考环境；生产应迁移到独立、审查过的版本化 schema migration，运行时应用角色不应持有 DDL 权限。
3. 现有旧 schema 不会自动完成安全迁移。若旧表缺少 tenant_id，必须执行显式迁移和数据归属审查；不能靠 CREATE TABLE IF NOT EXISTS 自动升级。
4. RLS 目前仅覆盖 RuleProtocol lifecycle/event 两张表。Evidence、Candidate、Rule、Operation、PlanContext、LocalScope 等其他 store 仍需统一的 PostgreSQL 持久化、租户边界和迁移设计。
5. 事务级 tenant GUC 是应用层可信上下文；需防止应用代码在同一事务中被不可信 SQL 覆写该设置，生产必须使用参数化 SQL、最小权限和严格的连接/事务边界。
6. 审计哈希链不等于 WORM。数据库高权限管理员可重写整条链；生产需外部签名锚定、KMS/PKI、独立审计存储或不可变归档。
7. 当前不构成完整分布式幂等、租约 fencing、跨服务事务、故障恢复、备份/恢复演练、性能和灾备验收。

## 5. 下一步

- 将同一 tenant context / RLS / migration contract 扩展到其他生产存储。
- 将 schema 初始化移出运行时，建立版本化迁移、回滚与兼容矩阵。
- 增加角色权限负向测试：BYPASSRLS 禁用、表所有者 FORCE RLS、缺失 GUC、空租户、租户上下文切换。
- 增加并发读/写线性化与故障注入测试。
- 引入生产密钥管理、外部审计锚定和真实 Provider Readback。


## 6. 版本化迁移与非所有者运行角色（2026-12-21 增量）

新增组件：

- `src/lcse_nextgen/postgres_migrations.py`：按 `001/002/003` 顺序加载 SQL，SHA-256 固定迁移内容；在 PostgreSQL advisory transaction lock 下原子应用；重复运行不重复执行；已应用版本 checksum 改变或数据库记录未知版本时拒绝启动。
- `migrations/postgres/001_protocol_store.sql`：RuleProtocol lifecycle/event 结构、租户复合主键/唯一约束、复合外键、FORCE RLS。
- `migrations/postgres/002_proof_revalidation_store.sql`：plan/proof/task/receipt/event-head/event 六表、租户复合外键、状态一致性 CHECK、FORCE RLS。
- `migrations/postgres/003_runtime_role_grants.sql`：创建无登录的 `lcse_runtime` 最小权限组角色，并仅授予存储操作所需的 SELECT/INSERT/UPDATE；不授予 DDL、DROP 或表所有权。
- `src/lcse_nextgen/postgres_schema.py`：只读检查每张表是否启用并 FORCE RLS，且仅存在预期租户策略。
- `PostgresProtocolStore` 与 `PostgresProofRevalidationStore` 新增 `initialize_schema=False` 模式；此模式不执行 DDL，只验证迁移后的 schema。生产运行应采用此模式。

部署顺序：

1. 使用独立 migration-owner 账号设置专用 schema/search_path，执行：
   `python -m lcse_nextgen.postgres_migrations --dsn-env LCSE_MIGRATION_DATABASE_URL`
2. 由密钥管理系统创建登录角色 `lcse_app`（NOSUPERUSER、NOBYPASSRLS），并执行 `GRANT lcse_runtime TO lcse_app`。
3. 应用进程使用 `lcse_app` 连接；服务端认证中间层注入 tenant_context；构造 PostgreSQL store 时设置 `initialize_schema=False`。
4. migration-owner 与运行角色不得共用凭据；运行角色不得拥有业务表或 schema 的 CREATE/ALTER/DROP 权限。

PostgreSQL adapter 现默认 `initialize_schema=False`：构造时只读验证已迁移 schema，不执行 DDL；仅在隔离测试或明确授权的本地开发中显式设置 `initialize_schema=True`。生产默认因此 fail-closed，迁移角色与运行角色分离。迁移脚本目前覆盖 RuleProtocol 与 proof revalidation 两个持久化子系统，不代表 Evidence/Candidate/Rule/Operation/PlanContext/LocalScope 已完成 PostgreSQL 迁移。


## 7. PostgreSQL EvidenceStore adapter（2026-12-21）

新增 `PostgresEvidenceStore` 与迁移 004/005：

- claims/evidence/verification receipts/revocations 均按 tenant_id 复合键持久化，并由复合外键约束证据必须属于本租户已登记 claim。
- 六张表均 ENABLE + FORCE RLS，策略使用事务局部 `lcse.tenant_id`。
- 每租户 event head 行锁串行化事件序列；事件 hash 将 tenant、sequence、action、entity、前序 hash、payload、时间绑定。
- evidence/receipt/revocation 不允许 runtime UPDATE/DELETE；event 只允许 SELECT/INSERT；event head 只允许更新 last_sequence/last_hash。
- snapshot 与 integrity audit 使用 REPEATABLE READ；snapshot digest 与 SQLite reference adapter 的数据结构保持同一规范，便于 open-domain scope projection。
- `graph()` 在返回图之前验证存储审计链，并将 receipt verification 交给独立 EvidenceVerifier；撤销必须经独立 EvidenceRevocationVerifier。

目前已将 OpenDomainPipeline 的存储类型从 SQLite 具体类改为 EvidenceStorePort/CandidateStorePort，且统一以 expected_version 执行 candidate 状态转换；这为 PostgresCandidateStore 接入打开路径。PostgresCandidateStore 及其迁移尚未完成，因此当前仍不能声称 open-domain pipeline 的候选注册全链路已实现多节点持久化。


## 8. PostgreSQL CandidateStore adapter（2026-12-21）

新增 `PostgresCandidateStore` 与迁移 006/007：

- 候选记录、事件 head、事件 journal 均 tenant-scoped；候选 ID 在租户内唯一。
- CandidateStorePort 与 EvidenceStorePort 已接入 OpenDomainPipeline，去除 SQLite 类型分支；所有 candidate 状态迁移统一使用 expected_version CAS。
- 形式回执和证据评估回执保留完整签名对象；候选内容、scope digest、claim binding 进入不可变 candidate 子对象。
- 数据库触发器禁止更新候选身份/内容/scope/claim，并要求版本恰好递增一；event head 只允许序列单调递增。
- runtime 无权 UPDATE/DELETE candidate event；候选表仅开放 version/state/record_json/record_digest/updated_at 列更新，触发器再保护 record_json 内的不可变部分。

到此，RuleProtocol、proof revalidation、evidence、candidate admission 四个关键持久化子系统有 PostgreSQL adapter 与版本化迁移。OpenDomainPipeline 的核心持久化路径可组合这些 adapter，但尚未完成多节点 worker lease/fencing、外部 PKI/KMS、规则/操作/PlanContext/LocalScope PostgreSQL adapters、服务端认证 API 与生产运行/灾备验收。


## 9. PostgreSQL signed Rule / Operation / PlanContext stores（2026-12-21）

迁移 008–013 与 adapter：

- `PostgresRuleStore` 保存 L0-L4 signed rule definitions 与 publication receipts；版本有效期重叠拒绝，签名在每次 integrity audit 与 resolve 时重新验证，并可接入 refinement/conflict checker。
- `PostgresOperationStore` 保存 signed structural operation definitions；operation id + semantic version 在租户内不可变，resolve 重新验证 authority receipt。
- `PostgresPlanContextStore` 保存 ThinkGraph resource budget、termination、merge policy 与 cost catalog 的签名快照；resolution 按 budget/termination/scope 三键绑定。
- 每个 store 都有 per-tenant event head/event hash chain、RLS/FORCE RLS、append-only records、runtime least-privilege grants 与单调 event-head trigger。

## 10. PostgreSQL LocalScope / proof-lineage store（2026-12-21）

迁移 014/015 与 `PostgresLocalScopeStore`：

- 所有 scope/proof 操作必须匹配可信 tenant context；tenant_ref 不由模型或请求 payload 决定。
- scope version immutable；head 使用 row lock + expected_version CAS；DB trigger 强制版本只增一、scope digest 变化。
- proof metadata 与 scope version 通过复合外键绑定；proof impact 必须指向同租户的新 scope version。
- proof recording 与 scope expansion 通过 head 的 SHARE/UPDATE row lock 串行化：旧 scope 扩张提交后，迟到的旧 scope proof 不能绕过刚完成的 impact closure。
- proof 永远只记为 `RECORDED_UNVERIFIED`；该 store 不执行 proof checker，也不把 metadata 升级为 verified。
- `OpenDomainPipeline.run_scoped` 可注入 `LocalScopeStorePort`：自动持久化输入 scope 与 proof、从存储合并当前 scope 的完整 proof 集，在证据图变化后执行 CAS expansion，再从持久化闭包重读 proof 集构建 revalidation plan；旧 scope 的迟到 proof 会被拒绝，避免绕过 impact closure。

截至迁移 015，PostgreSQL 已覆盖八个核心 registry/store。仍未覆盖 RuleExpressionStore、identity/authority state、worker lease/fencing、服务端认证 API、真实 PKI/KMS/WORM、provider execution/readback 与灾备验收。


### Proof worker fencing

Migration 016/017 adds a tenant-scoped worker lease row and a separate lease event chain. Acquisition uses `FOR UPDATE SKIP LOCKED`; lease reassignment increments a monotonic fencing token and rotates a cryptographically random capability. Only the SHA-256 digest is stored. Renewal preserves the fencing token and capability while extending expiry; stale owner/token/capability tuples cannot apply a proof receipt. Production must set `require_worker_lease=True`, derive worker identity from authenticated service credentials, and never log or expose the lease capability.


## 11. Backend capability profile registry（2026-12-21）

迁移 018/019 与 `PostgresBackendRegistryStore` 将已签名的 backend capability profile 纳入租户隔离持久化：

- backend_id/version/scope 三键不可变；重复相同 profile/receipt 幂等，内容或 receipt 冲突拒绝。
- resolve 重新验证 authority receipt，并通过 `BackendRegistry` 做有效期与 capability profile 检查。
- tenant RLS/FORCE RLS、append-only profile/event、hash-chained audit、单调 event-head trigger 与 runtime 最小权限。

## 12. Finite Rule Expression provider（2026-12-21）

迁移 020/021 与 `PostgresRuleExpressionStore` 提供 tenant-scoped immutable expression documents：

- expression_ref 一经绑定 content digest 不可改写；重复相同内容幂等。
- provider 实现 `RuleExpressionProvider`，可直接注入 `FiniteDomainRuleLogicChecker`；RuleRecord 的 formal_expression_hash 仍是表达式内容绑定依据。
- 表与事件均受 RLS/FORCE RLS 保护，具备 hash-chain audit 与 append-only runtime grants。

截至迁移 021，PostgreSQL 已覆盖十个核心 store/registry。仍未覆盖 identity/authority state、外部 WORM/KMS、真实 provider/readback、服务端认证 API、灾备与性能验收。
