# LCSE — 逻辑迫使性结构存在论与逻辑结构运算体系

本仓库是 LCSE 理论资料整合、形式化研究与下一代中间件工程的唯一项目仓库。

## 当前阶段

**M0 → NGM Research Kernel：理论映射、可信边界、持久化参考适配器与 V5 受限兼容桥。**

核心原则：统一底层元逻辑贯穿完整结构运算，包括结构指称/身份、关系成立、具体运算、结构变化、目标输出、输入输出对应和结果验证；结构还原只是完整结构运算中的一类机制，不是全部体系。

## 项目边界

- 仅使用本仓库。
- 用户明确禁止的另外两个代码仓库现阶段不得读取、引用或操作。
- 原始资料只读保留；派生整理稿不得覆盖原文。
- 严格区分《逻辑迫使性结构存在论》的存在论立场与《逻辑结构运算体系》的形式化运算框架。
- 不将作者主张、设计方案、有限域结果或合成测试误写成已证明或生产验证。
- 不在证据不足时宣称开放域完备或 Production GA。
- 拓扑光子硬件、虚拟意识拟合不作为当前软件中间件成立或先行交付的前置条件。

## 研究文档

- [统一底层元逻辑与完整结构运算语义](01_THEORY_AND_COMPUTATION/UNIFIED_META_LOGIC_AND_STRUCTURAL_OPERATION.md)
- [V1.0 七部分核心本质解构整合基线](01_THEORY_AND_COMPUTATION/THEORY_V1_0_SEVEN_PARTS_SYNTHESIS.md)
- [开放域局域结构运算运行规范](01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_STRUCTURAL_COMPUTATION_RUNTIME.md)
- [PostgreSQL 租户隔离与 RLS 生产边界](02_ARCHITECTURE/POSTGRES_TENANT_ISOLATION_AND_RLS.md)
- [理论到工程统一映射](01_THEORY_AND_COMPUTATION/THEORY_TO_ENGINEERING_MAP.md)
- [结构运算代数](01_THEORY_AND_COMPUTATION/STRUCTURAL_OPERATION_ALGEBRA.md)
- [EAG-PS 有限语言证书模型](01_THEORY_AND_COMPUTATION/EAG_PS_FINITE_PROOF_MODEL.md)
- [P(S) 四项性质与 EAG-PS 证书规范](01_THEORY_AND_COMPUTATION/PS_FOUR_PROPERTIES_AND_EAG_PS_CERTIFICATION.md)
- [DSL 参考解释器审查与加固](01_THEORY_AND_COMPUTATION/DSL_REFERENCE_PROFILE_AND_HARDENING.md)
- [开放域局域性与还原专项分支](01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_LOCALITY_AND_REDUCTION_BRANCHES.md)
- [下一代中间件架构](02_ARCHITECTURE/NEXT_GENERATION_MIDDLEWARE_ARCHITECTURE.md)
- [V2.0 架构与更新理论统一映射](02_ARCHITECTURE/NGM_V2_UPDATED_UNIFIED_ARCHITECTURE.md)
- [SIR 与 RuleProtocol 下一代边界](02_ARCHITECTURE/SIR_RULEPROTOCOL_VNEXT.md)
- [RuleProtocol 状态机与签名回执](02_ARCHITECTURE/RULEPROTOCOL_VNEXT_STATE_MACHINE.md)
- [L0–L4 规则治理与冲突解析](02_ARCHITECTURE/RULE_REGISTRY_L0_L4.md)
- [有限域规则蕴含与冲突检查器](02_ARCHITECTURE/FINITE_RULE_LOGIC_CHECKER.md)
- [签名 Operation Registry 与运行时信任门](02_ARCHITECTURE/OPERATION_REGISTRY_AND_RUNTIME_GATE.md)
- [ThinkGraph DAG 规划、资源预算与终止契约](02_ARCHITECTURE/THINKGRAPH_PLANNING_AND_BUDGETS.md)
- [DEV-0.17 与 NGM 运行时集成边界](02_ARCHITECTURE/DEV_0.17_NGM_RUNTIME_INTEGRATION_BOUNDARY.md)
- [开放域候选与证据谱系模型](02_ARCHITECTURE/OPEN_DOMAIN_CANDIDATE_AND_EVIDENCE_MODEL.md)
- [生态关系 Proof Replay Bundle v4 历史实现记录](02_ARCHITECTURE/NGM_PROOF_CLOSURE_BUNDLE_V4_IMPLEMENTATION.md)
- [Proof Replay Bundle v5 历史撤销协议记录](02_ARCHITECTURE/NGM_PROOF_CLOSURE_BUNDLE_V5_REVOCATION.md)
- [Proof Replay Bundle v6 传递证明源闭包实现](02_ARCHITECTURE/NGM_PROOF_CLOSURE_BUNDLE_V6_TRANSITIVE_CLOSURE_IMPLEMENTATION.md)
- [传递证明源闭包图 V1 设计与实现边界](02_ARCHITECTURE/NGM_TRANSITIVE_PROOF_SOURCE_CLOSURE_V1_DESIGN.md)
- [项目章程](00_PROJECT_CONTROL/PROJECT_CHARTER.md)
- [资料来源登记](00_PROJECT_CONTROL/SOURCE_REGISTER.md)
- [理论边界与层级](00_PROJECT_CONTROL/THEORY_BOUNDARIES.md)
- [证据与结论政策](00_PROJECT_CONTROL/CLAIM_AND_EVIDENCE_POLICY.md)
- [研发路线图](00_PROJECT_CONTROL/ROADMAP.md)

## 当前参考内核

实现位于 `src/lcse_nextgen`，测试位于 `tests/nextgen`。当前已有：
- 完整结构运算的 Nmind/ThinkGraph/Event 结构模型、双 checker 与 fail-closed StructuralRuntime；
- SIR/0.1、SIR/0.2 候选验证，以及 RuleProtocol 请求编译/状态机；
- P(S) 有限候选生成与证书独立校验；
- 签名证据收据、四值证据图、证据撤销信任域分离；
- 开放域候选生成/证据/形式检查编排与候选级准入；对象/语义/证据三轴不可变 scope 快照、claim/scope 绑定、局域证据投影、ScopeExpansionDelta、run_scoped 和 LocalScope proof-impact 适配；单次运行使用冻结证据图并重评证据准入；候选形式回执签名绑定完整三轴 scope digest；run_scoped 可接收与输入 LocalScope 匹配的历史证明并返回确定性保留/重验/实例检查计划；已定义签名回执与 PASS-only proof 更新协调器，HMAC 仅为参考验证器；
- 独立版本化的有限 Kripke 结构模态运算候选（POSSIBLE/NECESSARY），显式处理世界集合/可达关系闭合与四值证据；尚未进入 SIR 编译链；
- L0–L4 规则注册/层级解析、有限域蕴含/冲突 checker 与 SQLiteRuleExpressionStore；
- SQLiteEvidenceStore、SQLiteCandidateStore、SQLiteProtocolStore、SQLiteRuleStore、SQLiteRuleExpressionStore、SQLiteOperationStore、SQLitePlanContextStore、SQLiteLocalScopeStore 本地参考适配器；
- PostgreSQL 16+ RuleProtocol、ProofRevalidation、Evidence、Candidate、L0-L4 Rule、Operation、PlanContext、LocalScope、BackendRegistry、RuleExpression 十类租户隔离 store；迁移 001–021、checksum/advisory-lock runner、RLS/FORCE RLS、列级最小权限、不可变记录与单调事件头数据库触发器；OpenDomainPipeline 已改为通用 EvidenceStorePort/CandidateStorePort/LocalScopeStorePort，可组合 PostgreSQL 证据、候选准入与 proof-lineage 存储；run_scoped 会持久化 scope expansion 和 proof-impact closure；PostgreSQL proof queue 具备 SKIP LOCKED lease acquisition、monotonic fencing token、renewal 与独立 lease audit chain；
- 受限 NGM→V5 DEV-0.17 单结构桥接；生态关系 artifact v3 与 Proof Replay Bundle v6 已有 typed proof-reference source attestation 与有界传递源闭包结构/递归 worker 研究实现，独立 worker 可验证 P_id 合同/回执、独立签名撤销快照和 local proof replay receipt；完整多跳真实密钥端到端集成仍是发布门槛，关系语义未 FORMALIZED。

SQLite 和 HMAC 均是参考实现：不等于分布式数据库、WORM、生产 KMS/HSM、外部可信来源或真实 Provider。PostgreSQL adapter 与迁移路径已具备，但未经过真实部署、压力/混沌/灾备与安全验收。当前内核不签发生产 capability，也不执行外部副作用。

## 验证

当前隔离研究分支：`research/ngm-proof-closure-admission-gate-2026-12-23`。

- 最近一次完整全绿代码基线：`250c841d0ae8ad22a99708489c61c985614ccad78bcac7b725067d89bba62865`；workflow `51196205520`：Python 3.11/3.12/3.13 各 **699 passed / 3 skipped**，PostgreSQL 16 tenant-RLS/store integration **50 passed**。
- 后续 pre-fix HEAD `1a4f45f4c71b7160e9b5d87028f0e1c1229f7a9a58d1e1fd797cf3179888bde1` 的 workflow `51317106995` 为失败：三种 Python 均 **699 passed / 1 failed / 3 skipped**，失败为 P_id worker 从错误的 proof-reference binding 读取身份 checker/language 字段；PostgreSQL 16 集成 job 仍为 **50 passed**。
- 已在 worker 中改为从生态关系 artifact 的 participant identity binding 读取并交叉验证字段，增加了 checker-version/language-digest 篡改测试。修复提交为 `4cac9b6...` 和 `40eb3ea...`；实际 NGM CI workflow `.github/workflows/ci.yml` 已覆盖 `research/**` 分支，但 connector 尚未返回修复提交的新 workflow run，故修复**尚未 CI 验证**。多余的 `nextgen-tests.yml` 分支过滤改动已撤销。
- 当前隔离研究分支仍未合并到 `main`。
- DEV-0.17 V5.0 归档是独立历史基线，不能与 NGM 当前代码或测试结果混为一谈；其审计见 [DEV-0.17 基线审计](00_PROJECT_CONTROL/DEV017_BASELINE_CODE_AUDIT.md)。

以上仅证明对应代码 SHA 在自动化测试环境中的结果，不证明完整语义正确性、开放域全局完备性、生产信任根、真实 Provider、副作用执行、灾备或 Production GA。
## SIR Schema 版本

- `schemas/sir.schema.json` 对应当前 SIR/0.1 runtime dataclass。
- `schemas/sir-0.2-draft.schema.json` 仍是候选 schema；`sir_v2.py` 已有参考 validator，但尚未完成 schema registry、完整 compiler lowering 和后端集成。
- `schemas/rule_protocol.schema.json` 对应 RuleProtocol/2.2.0 请求对象，绑定 P(S) 证书引用/摘要、签名信任回执引用/摘要和带类型的外部操作规则引用（前置/后置条件、领域规则、目标条件、回读后置条件）；capability 请求字段不是实际授权凭据。

## 下一阶段

优先完成开放域三轴 scope 的传递依赖闭包、局域 proof revalidation 与跨域组合证明；identity/authority state PostgreSQL adapters；规则/操作/计划上下文的暂停撤销生命周期与生产 authority ACL/KMS；可证明的规则蕴含/冲突和 merge 语义 checker；完整 DSL→SIR/0.2 编译链；V5 运行时无损映射证明；worker crash recovery 与 lease-expiry operations；真实来源与 Provider 签名适配；实际执行器与独立 readback；服务端认证 API；威胁建模、性能/混沌/灾备测试。任何未映射语义继续 fail-closed。
