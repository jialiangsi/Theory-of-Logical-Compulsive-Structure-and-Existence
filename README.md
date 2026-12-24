# LCSE — 逻辑迫使性结构存在论与逻辑结构运算体系

本仓库是 LCSE 理论资料整合、形式化研究与下一代中间件工程的唯一项目仓库。

## 当前阶段

**NGM Research Kernel / Engineering Candidate（2026-12-25）：V6 proof-source closure 已推进到持久化 bundle store、独立 worker runtime、source-proof/root-proof 分阶段重放、依赖 DAG 调度和可配置 attestation provider。CI 已验证 812 passed / 5 skipped（Python 3.11/3.12/3.13 各）及 PostgreSQL 16 75 passed。仍未完成真实 Ed25519 P_id + A→B→C 多跳 attestation + 完整 V6 bundle + 独立 subprocess 的单一端到端集成验收；因此不得宣称 P(S)/OpenDomain 全闭合、Alpha 已部署或 Production GA。**

当前权威恢复点以 [2026-12-25 continuation checkpoint](00_PROJECT_CONTROL/NGM_CONTINUATION_CHECKPOINT_2026-12-25.md) 为准；2026-12-23 checkpoint 与此前审计仍保留为历史记录，若其分支、SHA、迁移号或测试数字与新 checkpoint 冲突，以新 checkpoint 的实际代码/CI 证据为准。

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
- [环境衍生关系语义契约 V1（设计契约，尚未 FORMALIZED）](02_ARCHITECTURE/NGM_ENVIRONMENT_DERIVATION_SEMANTIC_CONTRACT_V1.md)
- [NGM Alpha 验收标准 V1（尚未发布 Alpha）](02_ARCHITECTURE/NGM_ALPHA_ACCEPTANCE_CRITERIA_V1.md)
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
- 开放域候选生成/证据/形式检查编排与候选级准入；对象/语义/证据三轴不可变 scope 快照、claim/scope 绑定、局域证据投影、ScopeExpansionDelta、run_scoped 和 LocalScope proof-impact 适配；单次运行使用冻结证据图并重评证据准入；候选形式回执签名绑定完整三轴 scope digest；
- P(S) 已通过 EvidenceBackedPSReductionSourceResolver、SnapshotPSReductionProjector、EAG-PS 独立 checker 和签名 P_id receipt 接入 identity-required 的 run_scoped 路径；ProofTargetContract 签名绑定 required_identity_target_refs，PostgreSQL scope resolver 检查锁定开关、目标覆盖及生态关系参与者身份覆盖；OpenDomainRunResult 返回 LOCKED_WITHIN_SCOPE/NOT_REQUIRED 和 typed PIdIdentityProofBinding，run journal 持久化并在恢复时核对 proof/receipt/certificate/contract/scope；
- P_id 与普通 LocalScope proof 分开存储，并排除在通用 local-proof replay plan 之外；这不是 generic ProofCertificateV2 内部 P_id 节点，后者仍是明确的 proof-composition gap；
- 生态关系准入协调器已接入 OpenDomainPipeline：签名 target-contract/artifact/P_id preflight 在 proof replay 前执行；固定 evidence/rule snapshot digest，稳定 plan time，并在 GENERATED/EVIDENCE_PREPARED/EVIDENCE_APPENDED 恢复时重新验证 replay receipt 与原准入决策一致。当前 13 类生态关系仍 DECLARED_NOT_FORMALIZED，因此不会产生生态关系 SATISFIED 准入；环境衍生关系仍需独立语义 checker 与完整 V6 subprocess 端到端验收；
- 独立版本化的有限 Kripke 结构模态运算候选（POSSIBLE/NECESSARY），显式处理世界集合/可达关系闭合与四值证据；尚未进入 SIR 编译链；
- L0–L4 规则注册/层级解析、有限域蕴含/冲突 checker 与 SQLiteRuleExpressionStore；
- SQLiteEvidenceStore、SQLiteCandidateStore、SQLiteProtocolStore、SQLiteRuleStore、SQLiteRuleExpressionStore、SQLiteOperationStore、SQLitePlanContextStore、SQLiteLocalScopeStore 本地参考适配器；
- PostgreSQL 16+ RuleProtocol、ProofRevalidation、Evidence、Candidate、L0-L4 Rule、Operation、PlanContext、LocalScope、BackendRegistry、RuleExpression、P_id identity/contract 等租户隔离 store；迁移 001–049、checksum/advisory-lock runner、RLS/FORCE RLS、列级最小权限、不可变记录与单调事件头数据库触发器；OpenDomainPipeline 已改为通用 EvidenceStorePort/CandidateStorePort/LocalScopeStorePort，可组合 PostgreSQL 证据、候选准入与 proof-lineage 存储；run_scoped 会持久化 scope expansion 和 proof-impact closure；PostgreSQL proof queue 具备 SKIP LOCKED lease acquisition、monotonic fencing token、renewal 与独立 lease audit chain；
- 受限 NGM→V5 DEV-0.17 单结构桥接；V6 有界传递 source-closure 结构、PostgreSQL immutable bundle store、root/source proof 分阶段 bundle 语义、proof-task dependency DAG、独立 worker verification 和 EcologicalProofReferenceAttestationProvider.from_stores() 组合适配。真实 Ed25519 P_id + A→B→C 多跳闭包目前仍由分离的局部测试覆盖，完整 V6 bundle → subprocess 一体化验收尚未完成；关系语义未 FORMALIZED。

SQLite 和 HMAC 均是参考实现：不等于分布式数据库、WORM、生产 KMS/HSM、外部可信来源或真实 Provider。PostgreSQL adapter 与迁移路径已具备，但未经过真实部署、压力/混沌/灾备与安全验收。当前内核不签发生产 capability，也不执行外部副作用。

## 验证（2026-12-25 当前分支）

- 当前隔离研究分支：research/ngm-handoff-adversarial-2026-12-24。
- 当前研究分支 HEAD：ae457dba7b0d27e73d12ec3c11cd1c119d8abba294c4b3feb4cdca48537daae5。
- 当前 CI：run 51654909111，success；Python 3.11/3.12/3.13 各 812 passed / 5 skipped；PostgreSQL 16 tenant-RLS/store integration 75 passed。
- 当前 main HEAD：7af0a14e22f110d2ef49800db4b28fdeefcee743a8ecf1e810d51c77d22ff92a；研究分支尚未合并到 main。
- 迁移 048/049 新增 tenant-scoped immutable V6 replay bundle store、append-only audit chain、RLS/FORCE RLS 和最小权限 runtime grants。
- 研究分支测试结果只证明相应自动化环境中的有限代码路径；不证明全局开放域完备、真实外部 PKI/KMS、商业 Provider、副作用执行、长期负载/灾备或 Production GA。
- 尚未完成的关键发布门槛：使用真实 Ed25519 P_id receipt、真实身份 contract/revocation snapshot、真实 A→B→C local proof certificates/receipts，将完整 lcse-proof-replay-input/6 bundle 交给独立 subprocess worker，验证 PASS、digest exact echo、tamper/revocation/omission/cross-tenant 拒绝，并由 OpenDomain admission gate 做最终 readback。现有 A→B→C in-process closure 测试、通用 subprocess checker 测试和 V6 bundle store 测试仍是分离覆盖，不能合并表述为完整端到端通过。

## SIR Schema 版本

- `schemas/sir.schema.json` 对应当前 SIR/0.1 runtime dataclass。
- `schemas/sir-0.2-draft.schema.json` 仍是候选 schema；`sir_v2.py` 已有参考 validator，但尚未完成 schema registry、完整 compiler lowering 和后端集成。
- `schemas/rule_protocol.schema.json` 对应 RuleProtocol/2.2.0 请求对象，绑定 P(S) 证书引用/摘要、签名信任回执引用/摘要和带类型的外部操作规则引用（前置/后置条件、领域规则、目标条件、回读后置条件）；capability 请求字段不是实际授权凭据。

## 下一阶段

按用户指定的交付顺序推进：

1. 完成 P_id 证明与通用 ProofCertificateV2 的 typed node/独立 replay 组合，保持 P_id 证书与 LocalScope proof 的类型边界。
2. 增加 PostgreSQL EvidenceStore + P_id identity/contract stores + OpenDomainPipeline 的单一路径端到端集成测试，覆盖真实 receipt readback、租户隔离、恢复和失败关闭。
3. 将三谓词微服务部署 P(S) 例子接入完整 OpenDomain demo，分开验证 P_id、P_task、P_exec 和关系约束。
4. 实现对象域/语义域/证据域扩张下的 P_id 重新证明、UNKNOWN/CONFLICT/OUT_OF_SCOPE/RESOURCE_LIMIT 呈现和可复现 trace bundle，形成内部 Alpha。
5. 再推进生态关系逐类语义形式化、SIR/0.2 schema 冻结与 lowering、真实 Provider/授权/独立 readback、生产信任根与部署验收。

十三类生态关系仍为 DECLARED_NOT_FORMALIZED；不得批量提升为 SATISFIED。Alpha 不等于 Production GA。