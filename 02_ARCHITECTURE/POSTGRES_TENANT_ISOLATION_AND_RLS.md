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
