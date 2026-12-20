# 项目状态（M0 / NGM 研究内核）

更新：2026-12-21

## 当前阶段

M0 理论/工程基线整合持续进行；NGM 已建立独立参考内核，尚未集成到 V5.0 运行时，也未进入生产环境。

## 本地研究内核验证

- 测试：94 passed。
- compileall：通过。
- 模块覆盖：DSL、有限 EAG-PS、开放域候选生成器编排、候选级证据隔离、四值证据图、候选生命周期、SQLite 证据/候选/协议存储、身份与关系模型、Nmind/ThinkGraph、独立 checker、SIR→RuleProtocol、后端能力匹配、局域结构结果呈现、局域证明扩展影响分类、结构还原专项分支守卫。
- 环境：隔离本地 Python 3.13.5 / pytest 9.0.2。

测试通过仅证明研究内核当前测试范围，不证明 V5 集成、完整语义正确性、分布式可靠性或生产就绪。

## 已完成重点资料读取

已完成 V1.0 以下重点区段的全文读取：
- PDF 8–14：作者立场和文本性质；
- PDF 78–623：逻辑结构运算体系本质解构、P(S)、完整结构运算及性质边界；
- PDF 624–762：结构还原体系与标准流程；
- PDF 953–1122：AI 算力思维架构与虚拟意识拟合模式；
- PDF 1291–1334：拓扑光子芯片 3.7 结构化计算运转机制；
- PDF 1374–1431：第五章创世编译器基础架构；
- PDF 1533–1660：中间件设计/实现规范；
- PDF 1721–1868：中间件及位阶分离通用范式；
- PDF 1869–1947：总体评估与作者结论。

## 已固化设计边界

1. 统一底层元逻辑贯穿完整结构运算，不限于结构还原。
2. P(S)、P_id、P_task、P_exec、R(S_n)、证据和应用参数严格分离。
3. M1/M2 普遍适用；M3 特殊协议切换必须显式且局部。
4. 四值证据状态与经典范畴成员判断分层。
5. 静态/动态与非时间绑定/时间绑定正交；CA 后身份恢复策略不同。
6. 输出目标四要素锁定。
7. SIR 0.2 表达完整结构运算；RuleProtocol 负责请求治理和执行生命周期。
8. 芯片与虚拟意识拟合不作为当前软件产品已完成的证明。

## DEV-0.17 归档基线独立复核

- 用户资料库中的 DEV-0.17 ZIP 已独立解压复核，归档 SHA-256：`ed9a3dee59c8cb40c2f24c74d8f6786f1def3b236af067ea0deac9e0b436c60a`。
- V5 pytest：186 passed / 1 skipped；V4.1.0 regression：59 项退出码 0；Adapter Golden：6 passed；ORM 13 表/102 列无结构漂移；三代离线 replay 各 8/8；compileall 与独立合成 E2E 通过。
- G3 mapping ledger 仅结构对账通过，freeze_ready=false；PostgreSQL 引擎、Shadow/Canary、真实 Provider、生产 KMS/PKI 均未验证。整体 verifier 串行脚本本次超时，组成检查分别运行，不标记总控 PASS。详见 `00_PROJECT_CONTROL/DEV_0.17_REPRODUCED_BASELINE_AUDIT.md`。

## 最近一轮协议安全增量（待完整回归）

- RuleProtocol 新增 `EXECUTION_OUTCOME_UNKNOWN` 与 `RECONCILIATION_PENDING`，将“调用超时/响应丢失”与“已证明执行失败”区分。
- 未知结果不得自动重试；必须取得外部正/负观察证据，正向结果仍需 readback，无法消歧转人工恢复。
- `transition_protocol` 增加可选 `expected_version` 过期版本拒绝检查，并保留状态版本递增。
- 新增 3 项针对未知执行结果、负向消歧和过期版本的测试；仅做了隔离状态机定向验证，尚未完成整个仓库的完整回归，不能据此更新 94 passed 基线。

## 研究内核 CI 与 SIR/RuleProtocol 关键校验

- GitHub Actions NGM 测试工作流：Python 3.12 下 **82 passed**。
- 独立 CI 矩阵：Python 3.11、3.12、3.13 均 **82 passed**；三个环境均完成 `compileall` 与两份 canonical JSON Schema 语法检查，workflow conclusion=success。
- 已修复仓库 SHA-256 Git object format 与默认 SHA-1 checkout 不兼容的问题：CI 在 checkout 前设置 `init.defaultObjectFormat=sha256`，并显式按 branch ref checkout。
- SIR 验证现要求每个 Nmind 同时通过主内核与 IndependentStructuralChecker；SIR constraints 必须绑定 canonical schema snapshot，并由 SIR validator 重新执行 DSL typecheck。
- RuleProtocol 手工构造请求也必须通过完整校验；capability_request 递归禁止 token/secret 等凭据字段；生命周期创建前再次验证。

## SIR / RuleProtocol Schema 一致性修复

- 发现原 `sir.schema.json` 混合了 SIR/0.2 标题/ID 与 0.1 runtime discriminator，且顶层字段与 `SIRModule` 不一致；已将原 0.2 内容单独保留为 `sir-0.2-draft.schema.json`，并将 canonical schema 对齐当前 SIR/0.1 dataclass。
- `rule_protocol.schema.json` 原有 anchor/precision/abstraction 字段与当前 `RuleProtocolRequest` 不一致；已改为与 2.0.0 runtime dataclass 完全一致的请求字段集合。
- 新增 `tests/nextgen/test_schema_contracts.py`，自动比较 dataclass fields、schema properties/required 和版本 discriminator。当前仅完成 schema JSON 解析及字段集合静态核对；pytest 尚待 CI/本地完整运行。

## 可重复构建基础

- 已加入 `pyproject.toml`，明确 Python 版本、包发现路径和 pytest 配置。
- 已加入 GitHub Actions Python 3.11/3.12/3.13 测试矩阵，执行 pytest、compileall 和 JSON 语法检查。
- 两份现有 JSON Schema 已通过本轮 JSON 解析检查；这只证明 JSON 语法有效，不证明其与当前 dataclass 的字段级一致性。CI 首次运行尚未观察到，不能宣称 CI 通过。

## 开放域证据可信链与持久化

- `EvidenceGraph` 不再把 `verification=VERIFIED` 当作充分条件；必须提供绑定 evidence/claim/polarity/payload/source/scope/time/provenance 的签名 receipt，并由注入的 verifier 验签。未提供 receipt、verifier 不可用或验签失败一律不计入事实聚合。
- 新增 HMAC reference verifier、独立 `EvidenceRevocationVerifier`、`SQLiteEvidenceStore`、稳定快照摘要、不可覆盖写入、签名 revocation tombstone 与事件 hash chain；审计验证检查 canonical JSON、record digest、event chain 及事件到数据表绑定。
- 参考实现测试已扩展至 **114 项通过**；Python 3.11、3.12、3.13 三版本矩阵均 114 passed，三个环境的 compileall 与 JSON Schema 语法检查均成功。HMAC 参考实现不等于生产 KMS/HSM；SQLite hash chain 不等于 WORM 或分布式数据库。

## OpenDomainPipeline 与候选持久化

- 新增 `OpenDomainPipeline`，以独立 `CandidateGenerator`、`EvidenceProvider`、`FormalCandidateChecker` 适配器串联候选生成、证据收集/验签、候选形式校验、四值证据评估及范围内准入；失败时 fail-closed，不触发执行。
- 新增 `SQLiteCandidateStore`：版本化候选记录、CAS 状态转换、保留正式校验与证据评估收据、事件 hash chain；重试时按候选身份幂等恢复，`is_admissible` 会重新检查收据有效期。
- 当前 Pipeline 只提供协议化编排和参考适配器测试，不包含实际 LLM 供应商、开放域检索供应商、KMS/HSM 或生产执行器连接。

## RuleProtocol 持久化参考实现

- 新增 `SQLiteProtocolStore`：以 `BEGIN IMMEDIATE` 事务执行状态变更、expected-version 条件更新、idempotency key / nonce 唯一约束，并将每次状态变化写入 hash-chain transition event。
- 审计链校验同时核对事件连续性、前序 hash、事件内容摘要及当前 lifecycle head；新增 5 项持久化、重放、CAS、事务回滚和篡改检测测试。
- 该实现仅为单机 SQLite 参考后端；不代表 PostgreSQL RLS、多主机并发、WORM、防管理员篡改或生产密钥审计。测试等待仓库 CI/完整回归确认。

## V5 / NGM 运行时集成审计

- 确认 DEV-0.17 SIR/1.0.0、NGM SIR/0.1.0、SIR/0.2 draft 是三套不同契约；V5 十字段 RuleProtocol 与 NGM RuleProtocol/2.0.0 也不兼容。
- V5 API 的 proof bundle 校验缓存为进程内字典，且现有执行后端是 synthetic Fake Provider；不得直接复用为生产授权或生产状态。
- 已形成显式 fail-closed 集成边界文档；当前没有无损桥接器，任何直接转换都必须等待字段映射、语义保持证明和独立 checker。

## 下一阶段必须完成

- 将 EAG-PS 多通道生成器、EvidenceGraph、CandidateRegistry 与 SIR 0.2 同步入仓；
- 完成 SIR JSON Schema、schema registry 和 independent conformance checker；
- 建立完整 DSL→SIR 操作 lowering 和五层 compiler pass；
- 审计并集成 V5.0 DEV-0.17 真实运行时，而非只保留参考内核；
- 实现 PostgreSQL 持久化、租户隔离、事务幂等、fencing、outbox、readback、恢复；
- 真实 Provider 适配、故障注入、压力、安全和 Shadow/Canary 验收；
- 生产 GA 只有在真实环境全部阶段门通过后才可声明。

## 开放域局域结构与结构还原专项分支（新增）

- 已专门读取并整理 SRC-001 PDF 611–623 页：开放域对象域/语义域/证据域、局域结构运算、局域唯一性/完备性/确定性/最小性、九类结果呈现及后续七项数学证明义务。
- 已对照 PDF 644–650、697–711 页：结构位阶/本体层/应用适配层、局域结构和暂时性局域本体结构、静态/动态与时态/非时态正交划分、七步常规还原和四个专项分支的启动边界。
- 新增 `locality.py`：LocalScope、结果呈现、证明扩展影响分类、正交结构轴和专项分支 fail-closed guard；新增 23 项左右的局域性/分支测试（并入当前 164 项）。
- 非判定性分支仅限制 M3 的全集补集穷尽效力，M1/M2 和 M3 的核心要件/范畴异化检查仍保持；暂时性局域结构必须带客观观测边界、可证伪条件、强制更新和失效条件；悖论分支禁止真值修补；多结构同步还原要求独立结构锁定及关系证据。
- 这些是工程治理契约，不等于已自动实现结构本质推演、双重否定归谬证明或现实本体论证明。

## 候选级证据隔离修复

- 同一 claim 可能对应多个候选。原聚合方式按 claim 汇总全部证据，会造成候选间支持/反驳污染。
- 已将 EvidenceAssessment 与签名收据绑定 candidate subject，并允许按 candidate evidence_ids 构造独立评估快照；CandidateStore 进一步校验 subject、claim、scope 和 evidence refs。
- 新增同一 claim 多候选、一正一反证据隔离测试；当前 164 项测试通过。
