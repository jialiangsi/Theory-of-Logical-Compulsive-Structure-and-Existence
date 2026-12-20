# LCSE — 逻辑迫使性结构存在论与逻辑结构运算体系

本仓库是 LCSE 理论资料整合、形式化研究与下一代中间件工程的唯一项目仓库。

## 当前阶段

**M0：资料整合、统一元逻辑规范化与 DEV-0.17 代码审计。**

核心原则：逻辑迫使性结构还原体系提供的统一底层元逻辑规则贯穿完整结构运算——结构指称/身份、关系成立、具体运算、结构变化、目标输出、输入输出对应和结果验证；它绝非仅在输入端执行一次的结构识别工具。

## 项目边界

- 仅使用本仓库。
- 用户明确禁止的另外两个代码仓库现阶段不得读取、引用或操作。
- 原始资料只读保留；派生整理稿不得覆盖原文。
- 不将作者主张、设计方案、有限域结果或合成测试误写成已证明或生产验证。
- 不在证据不足时宣称开放域完备或 Production GA。
- 现阶段不以拓扑光子硬件作为软件中间件成立或先行交付的前置条件。

## 当前研究文档

- [统一底层元逻辑与完整结构运算语义](01_THEORY_AND_COMPUTATION/UNIFIED_META_LOGIC_AND_STRUCTURAL_OPERATION.md)
- [理论到工程统一映射](01_THEORY_AND_COMPUTATION/THEORY_TO_ENGINEERING_MAP.md)
- [结构运算代数](01_THEORY_AND_COMPUTATION/STRUCTURAL_OPERATION_ALGEBRA.md)
- [EAG-PS 有限语言证书模型](01_THEORY_AND_COMPUTATION/EAG_PS_FINITE_PROOF_MODEL.md)
- [DSL 参考解释器审查与加固](01_THEORY_AND_COMPUTATION/DSL_REFERENCE_PROFILE_AND_HARDENING.md)
- [下一代中间件架构](02_ARCHITECTURE/NEXT_GENERATION_MIDDLEWARE_ARCHITECTURE.md)
- [SIR 与 RuleProtocol 下一代边界](02_ARCHITECTURE/SIR_RULEPROTOCOL_VNEXT.md)
- [DEV-0.17 与 NGM 运行时集成边界审计](02_ARCHITECTURE/DEV_0.17_NGM_RUNTIME_INTEGRATION_BOUNDARY.md)
- [完整结构运算模型](01_THEORY/FULL_STRUCTURE_OPERATION_MODEL.md)
- [SIR V0.2 类型化中间表示](02_ARCHITECTURE/SIR_V0.2_TYPED_STRUCTURAL_IR.md)
- [SIR V0.1 历史草案](02_ARCHITECTURE/SIR_V0.1_TYPED_INTERMEDIATE_REPRESENTATION.md)
- [SIR 编译器与后端能力](02_ARCHITECTURE/SIR_COMPILER_AND_BACKEND_CAPABILITY.md)
- [SIR JSON Schema](schemas/sir.schema.json)
- [RuleProtocol JSON Schema](schemas/rule_protocol.schema.json)
- [RuleProtocol 下一代状态机](02_ARCHITECTURE/RULEPROTOCOL_VNEXT_STATE_MACHINE.md)
- [开放域候选与证据谱系模型](02_ARCHITECTURE/OPEN_DOMAIN_CANDIDATE_AND_EVIDENCE_MODEL.md)
- [ThinkGraph 调度与并行安全](02_ARCHITECTURE/THINKGRAPH_SCHEDULING_AND_PARALLEL_SAFETY.md)
- [DEV-0.17 代码级差距分析](00_PROJECT_CONTROL/DEV_0.17_CODE_LEVEL_GAP_ANALYSIS.md)
- [项目章程](00_PROJECT_CONTROL/PROJECT_CHARTER.md)
- [资料来源登记](00_PROJECT_CONTROL/SOURCE_REGISTER.md)
- [理论边界与层级](00_PROJECT_CONTROL/THEORY_BOUNDARIES.md)
- [证据与结论政策](00_PROJECT_CONTROL/CLAIM_AND_EVIDENCE_POLICY.md)
- [研发路线图](00_PROJECT_CONTROL/ROADMAP.md)

## NGM 参考内核

研究性参考实现位于 src/lcse_nextgen；测试位于 tests/nextgen。新增 SQLiteProtocolStore、SQLiteEvidenceStore、SQLiteCandidateStore 作为本地事务/CAS/审计链参考持久化实现，不是分布式生产数据库适配器；EvidenceGraph 只有在验证收据通过注入 verifier 验签后才采信 VERIFIED 记录；证据撤销使用独立 revocation verifier，避免验证密钥与撤销权限共用。OpenDomainPipeline 通过 generator、evidence provider、formal checker 三类适配器串联候选生成、证据验证、形式校验与范围内准入，不提供执行能力。当前覆盖统一元逻辑义务、N mind 操作契约、P_id/P_task/P_exec 分离、身份变化、四值证据、有限 DSL/EAG-PS、候选接纳、ThinkGraph 安全批调度、Event 生命周期和实现多样性 checker 的研究性参考内核；仍不是完整中间件发行版，也不具备生产授权、真实执行、持久化和安全验收。

## 状态声明

仓库内容是持续研究和工程开发的工作基线。除非有相应证明、测试和验收证据，不对完整理论、开放域完备性或生产级安全作超范围声明。

## 开发与验证

```bash
python -m pip install -e ".[test]"
python -m pytest -q
python -m compileall -q src
```

GitHub Actions 在 push / pull request 时对 Python 3.11、3.12、3.13 执行测试、编译和 JSON 语法检查。CI 首次运行结果以仓库实际 workflow run 为准；研究内核的本地测试结果不得替代 PostgreSQL、真实 Provider、分布式故障和生产安全验收。

## SIR Schema 版本

- `schemas/sir.schema.json` 是当前 `SIRModule` 运行时的 `LCSE-SIR/0.1.0` 顶层传输契约，要求随 SIR 携带 canonical schema snapshot，以便独立复核 formal AST 的类型检查。
- `schemas/sir-0.2-draft.schema.json` 是尚未实现为当前运行时的 SIR/0.2 草案，不得与 0.1 混用。
- `schemas/rule_protocol.schema.json` 对应当前 `RuleProtocolRequest` / 2.0.0 请求对象；它不是 capability 或授权凭据。

- 局域结构/开放域证明扩展/还原专项分支治理：`01_THEORY_AND_COMPUTATION/OPEN_DOMAIN_LOCALITY_AND_REDUCTION_BRANCHES.md`，参考实现 `src/lcse_nextgen/locality.py`。
- 候选级证据聚合按 candidate subject 与 evidence IDs 隔离，防止同一 claim 下候选之间的支持/反驳证据污染。
