**2026-12-26 live ODC/SCO continuation:** Active branch `research/open-domain-application-closure-2026-12-26`, HEAD `d8b56321df11a8e0eae0875832fb412c3e96d5101977218e9cd48a99d9b23155`, repository API `pushed_at=2026-12-26T00:24:42Z`. Latest CI [run 51870489234](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51870489234) is fully green across Python 3.11/3.12/3.13, PostgreSQL 16 tenant/store integration and Alpha Compose acceptance. Normative open-domain semantics are now in `OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md`; ODC is task-local application closure, never exhaustive unknown-global-universe reconstruction. The manifest-bound closure evaluator and task-only dependency graph are tested, but ODC-01 is not yet integrated/accepted as full application closure. Production GA has not started.**

本仓库是 LCSE 理论资料整合、形式化研究与下一代中间件工程的唯一项目仓库。

## 当前阶段

**2026-12-26 live ODC/SCO continuation:** Active branch `research/open-domain-application-closure-2026-12-26`, HEAD `d8b56321df11a8e0eae0875832fb412c3e96d5101977218e9cd48a99d9b23155`, repository API `pushed_at=2026-12-26T00:24:42Z`. Latest CI [run 51870489234](https://github.com/jialiangsi/Theory-of-Logical-Compulsive-Structure-and-Existence/actions/runs/51870489234) is fully green across Python 3.11/3.12/3.13, PostgreSQL 16 tenant/store integration and Alpha Compose acceptance. Normative open-domain semantics are now in `OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md`; ODC is task-local application closure, never exhaustive unknown-global-universe reconstruction. The manifest-bound closure evaluator and task-only dependency graph are tested, but ODC-01 is not yet integrated/accepted as full application closure. Production GA has not started.**

当前工程事实权威基线为 [NGM_ENGINEERING_FACT_BASELINE_2026-12-26](00_PROJECT_CONTROL/NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md)，续接检查点为 [NGM_CONTINUATION_CHECKPOINT_2026-12-26](00_PROJECT_CONTROL/NGM_CONTINUATION_CHECKPOINT_2026-12-26.md)，工程单元清单为 [NGM_ENGINEERING_UNIT_REGISTRY_V2](00_PROJECT_CONTROL/NGM_ENGINEERING_UNIT_REGISTRY_V2.md)，PostgreSQL 迁移审计为 [POSTGRES_MIGRATION_AUDIT_2026-12-26](00_PROJECT_CONTROL/POSTGRES_MIGRATION_AUDIT_2026-12-26.md)，关系门禁审计为 [OPEN_DOMAIN_PROTOCOL_RELATION_GATE_AUDIT_2026-12-26](00_PROJECT_CONTROL/OPEN_DOMAIN_PROTOCOL_RELATION_GATE_AUDIT_2026-12-26.md)，EAG-PS 提案桥审计为 [EAG_PS_DISCOVERY_BRIDGE_AUDIT_2026-12-26](00_PROJECT_CONTROL/EAG_PS_DISCOVERY_BRIDGE_AUDIT_2026-12-26.md)，Alpha 验收环境说明见 [deploy/alpha](deploy/alpha/README.md)。以活动分支 ref、commit parent chain、仓库 API pushed_at、Actions run 和实际代码为准；旧 checkpoint、项目状态和审计文件仅作为历史证据，冲突时不得引用其旧 SHA/测试数字/功能缺口。

核心原则：统一底层元逻辑贯穿完整结构运算，包括结构指称/身份、关系成立、具体运算、结构变化、目标输出、输入输出对应和结果验证；结构还原只是完整结构运算中的一类机制，不是全部体系。


## Open-domain application-closure and structural-computation continuation (2026-12-26)

The normative target is **task-local open-domain application closure, not exhaustive reconstruction of the unknown global universe**. Normative semantics: [Formal Model V2](01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md). Historical V1 is retained for traceability. Work units and resume state: [ODC work-unit ledger](00_PROJECT_CONTROL/OPEN_DOMAIN_APPLICATION_CLOSURE_WORK_UNITS.md), [live continuation checkpoint](00_PROJECT_CONTROL/OPEN_DOMAIN_APPLICATION_CLOSURE_CHECKPOINT_2026-12-26.md), and [combined ODC/SCO engineering registry](00_PROJECT_CONTROL/OPEN_DOMAIN_AND_STRUCTURAL_COMPUTATION_ENGINEERING_REGISTRY_V1.md).

The active branch `research/open-domain-application-closure-2026-12-26` currently has a green CI at HEAD `d8b5632...`. ODC-01's manifest-bound evaluator is implemented and tested, including exact plan/outcome separation, trusted manifest verification, required-only dependency closure and explicit out-of-scope dispositions. It is not yet integrated through every application/pipeline exit and is not accepted as complete application closure. ODC-02's base taxonomy registry exists but its full orthogonal rules and five-element necessity mapping remain incomplete. ODC-03..09 are still under implementation; ODC-10/11 are not accepted.

The separate post-ODC algorithm stage is specified in [Structural Computation Orchestration Algorithms V1](01_THEORY_AND_COMPUTATION/STRUCTURAL_COMPUTATION_ORCHESTRATION_ALGORITHMS_V1.md). It covers five-element necessity, S_target stability, Event, instantaneous/non-instantaneous lifecycle, Nmind, ThinkGraph path planning, and the learning/knowledge/algorithm memory system. It must not be merged into ODC acceptance criteria.
## 项目边界

- 仅使用本仓库。
- 用户明确禁止的另外两个代码仓库现阶段不得读取、引用或操作。
- 原始资料只读保留；派生整理稿不得覆盖原文。
- 严格区分《逻辑迫使性结构存在论》的存在论立场与《逻辑结构运算体系》的形式化运算框架。
- 不将作者主张、设计方案、有限域结果或合成测试误写成已证明或生产验证。
- 不在证据不足时宣称开放域完备或 Production GA。
- 拓扑光子硬件、虚拟意识拟合不作为当前软件中间件成立或先行交付的前置条件。

## 研究文档

- [开放域应用闭合统一形式模型 V2（规范性）](01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_APPLICATION_CLOSURE_FORMAL_MODEL_V2.md)
- [结构运算组织算法 V1（ODC 之后独立阶段）](01_THEORY_AND_COMPUTATION/STRUCTURAL_COMPUTATION_ORCHESTRATION_ALGORITHMS_V1.md)
- [ODC/SCO 工程单元统一注册表](00_PROJECT_CONTROL/OPEN_DOMAIN_AND_STRUCTURAL_COMPUTATION_ENGINEERING_REGISTRY_V1.md)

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

> **历史模块清单：** 以下长篇模块盘点保留早期工程记录，可能包含旧迁移编号、旧完成度或旧验证结果；不得据此判断当前进度。当前事实以本文件顶部状态、NGM_ENGINEERING_FACT_BASELINE_2026-12-26.md 和 NGM_ENGINEERING_UNIT_REGISTRY_V2.md 为准。

实现位于 `src/lcse_nextgen`，测试位于 `tests/nextgen`。当前已有：
- 完整结构运算的 Nmind/ThinkGraph/Event 结构模型、双 checker 与 fail-closed StructuralRuntime；
- SIR/0.1、SIR/0.2 候选验证，以及 RuleProtocol 请求编译/状态机；
- P(S) 有限候选生成与证书独立校验；
- 签名证据收据、四值证据图、证据撤销信任域分离；
- 开放域候选生成/证据/形式检查编排与候选级准入；对象/语义/证据三轴不可变 scope 快照、claim/scope 绑定、局域证据投影、ScopeExpansionDelta、run_scoped 和 LocalScope proof-impact 适配；单次运行使用冻结证据图并重评证据准入；候选形式回执签名绑定完整三轴 scope digest；
- P(S) 已通过 EvidenceBackedPSReductionSourceResolver、SnapshotPSReductionProjector、EAG-PS 独立 checker 和签名 P_id receipt 接入 identity-required 的 run_scoped 路径；ProofTargetContract 签名绑定 required_identity_target_refs，PostgreSQL scope resolver 检查锁定开关、目标覆盖及生态关系参与者身份覆盖；OpenDomainRunResult 返回 LOCKED_WITHIN_SCOPE/NOT_REQUIRED 和 typed PIdIdentityProofBinding，run journal 持久化并在恢复时核对 proof/receipt/certificate/contract/scope；
- P_id 与普通 LocalScope proof 保持类型边界；P_id 已作为 typed `P_ID_IDENTITY` leaf 纳入 ProofCertificateV2 并由独立 compositional checker replay，不应再描述为 generic ProofCertificateV2 proof-composition gap；
- 生态关系准入协调器已接入 OpenDomainPipeline：签名 target-contract/artifact/P_id preflight 在 proof replay 前执行；固定 evidence/rule snapshot digest，稳定 plan time，并在 GENERATED/EVIDENCE_PREPARED/EVIDENCE_APPENDED 恢复时重新验证 replay receipt 与原准入决策一致。当前 13 类生态关系仍 DECLARED_NOT_FORMALIZED，因此不会产生生态关系 SATISFIED 准入；环境衍生关系仍需独立语义 checker 与完整 V6 subprocess 端到端验收；
- 独立版本化的有限 Kripke 结构模态运算候选（POSSIBLE/NECESSARY），显式处理世界集合/可达关系闭合与四值证据；尚未进入 SIR 编译链；
- L0–L4 规则注册/层级解析、有限域蕴含/冲突 checker 与 SQLiteRuleExpressionStore；
- SQLiteEvidenceStore、SQLiteCandidateStore、SQLiteProtocolStore、SQLiteRuleStore、SQLiteRuleExpressionStore、SQLiteOperationStore、SQLitePlanContextStore、SQLiteLocalScopeStore 本地参考适配器；
- PostgreSQL 16+ RuleProtocol、ProofRevalidation、Evidence、Candidate、L0-L4 Rule、Operation、PlanContext、LocalScope、BackendRegistry、RuleExpression、P_id identity/contract 等租户隔离 store；迁移 001–049、checksum/advisory-lock runner、RLS/FORCE RLS、列级最小权限、不可变记录与单调事件头数据库触发器；OpenDomainPipeline 已改为通用 EvidenceStorePort/CandidateStorePort/LocalScopeStorePort，可组合 PostgreSQL 证据、候选准入与 proof-lineage 存储；run_scoped 会持久化 scope expansion 和 proof-impact closure；PostgreSQL proof queue 具备 SKIP LOCKED lease acquisition、monotonic fencing token、renewal 与独立 lease audit chain；
- 受限 NGM→V5 DEV-0.17 单结构桥接；V6 有界传递 source-closure、PostgreSQL immutable bundle store、root/source proof 分阶段 bundle 语义、proof-task dependency DAG、source/root target-contract separation、独立 worker 和 attestation provider 已实现。真实 Ed25519 P_id + A→B→C source-task V6 bundle/subprocess 集成测试已通过；PostgreSQL OpenDomain runtime/application 已通过真实 coordinator/gate/replay service 的 composition test；完整 relation-bearing app→A/B/C replay→root subprocess→durable root readback E2E 仍待验收，root 语义结论仍 INCONCLUSIVE。

SQLite 和 HMAC 均是参考实现：不等于分布式数据库、WORM、生产 KMS/HSM、外部可信来源或真实 Provider。PostgreSQL adapter 与迁移路径已具备，但未经过真实部署、压力/混沌/灾备与安全验收。当前内核不签发生产 capability，也不执行外部副作用。

## 历史验证快照（2026-12-25，已被 2026-12-26 基线取代）

- **历史快照，仅供审计：** 当前分支/HEAD/CI 以顶部 2026-12-26 状态和实时 GitHub API 为准。
- 当前研究分支代码/测试 HEAD：`ab3ceb1a2aa516d35bc3f899319cd7898ca06bf17f96003bf4f2116b120b3311`。
- 历史 CI：run 51787396433，success；Python 3.11/3.12/3.13 各 825 passed / 5 skipped；compileall/JSON 检查通过；PostgreSQL 16 tenant-RLS/store integration 75 passed。该数字已被顶部 2026-12-26 CI 基线取代。
- 当前 main HEAD：7af0a14e22f110d2ef49800db4b28fdeefcee743a8ecf1e810d51c77d22ff92a；研究分支尚未合并到 main。
- 迁移 048/049 新增 tenant-scoped immutable V6 replay bundle store、append-only audit chain、RLS/FORCE RLS 和最小权限 runtime grants。
- 研究分支测试结果只证明相应自动化环境中的有限代码路径；不证明全局开放域完备、真实外部 PKI/KMS、商业 Provider、副作用执行、长期负载/灾备或 Production GA。
- 尚未完成的关键发布门槛：将已经接通的 PostgreSQL 16 durable stores、标准 PostgresOpenDomainApplication、EcologicalRelationAdmissionCoordinator 和真实 A/B/C source/root subprocess path 接成单一 relation-bearing request 端到端验收，覆盖 exact root bundle/receipt readback、crash/recovery、duplicate delivery、wrong tenant、stale digest、missing bundle、tampered receipt 和 source omission。当前 application composition 与同实例依赖注入已完成并有 75 项 PostgreSQL CI 验证；尚缺的是执行级完整闭环验收。

## SIR Schema 版本

- `schemas/sir.schema.json` 对应当前 SIR/0.1 runtime dataclass。
- `schemas/sir-0.2-draft.schema.json` 仍是候选 schema；`sir_v2.py` 已有参考 validator，但尚未完成 schema registry、完整 compiler lowering 和后端集成。
- `schemas/rule_protocol.schema.json` 对应 RuleProtocol/2.2.0 请求对象，绑定 P(S) 证书引用/摘要、签名信任回执引用/摘要和带类型的外部操作规则引用（前置/后置条件、领域规则、目标条件、回读后置条件）；capability 请求字段不是实际授权凭据。

## 下一阶段

按用户指定的交付顺序推进：

1. 完成 P_id proof typed node/independent replay 的工作已实现并有测试；保留类型边界，转向 PostgreSQL 端到端 composition 和恢复验收。
2. 增加 PostgreSQL Evidence/P_id/Scope/Run/Revalidation/V6 Bundle + coordinator + subprocess + root readback 的单一路径端到端集成测试，覆盖真实 receipt readback、租户隔离、恢复和失败关闭。
3. 将三谓词微服务部署 P(S) 例子接入完整 OpenDomain demo，分开验证 P_id、P_task、P_exec 和关系约束。
4. 实现对象域/语义域/证据域扩张下的 P_id 重新证明、UNKNOWN/CONFLICT/OUT_OF_SCOPE/RESOURCE_LIMIT 呈现和可复现 trace bundle，形成内部 Alpha。
5. 再推进生态关系逐类语义形式化、SIR/0.2 schema 冻结与 lowering、真实 Provider/授权/独立 readback、生产信任根与部署验收。

十三类生态关系仍为 DECLARED_NOT_FORMALIZED；不得批量提升为 SATISFIED。Alpha 不等于 Production GA。