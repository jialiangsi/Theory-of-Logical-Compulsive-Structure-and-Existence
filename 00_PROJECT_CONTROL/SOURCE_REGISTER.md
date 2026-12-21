# 资料来源登记

状态：M0 持续盘点；本登记区分已取得原始文件、已读取内容与尚未取得的独立材料。

## A. 已定位、取得并核验

| ID | 资料 | 来源 | 当前状态 | 用途与边界 |
|---|---|---|---|---|
| SRC-001 | 《爱与存在——逻辑迫使性结构存在论》V1.0 PDF | ChatGPT Library 根目录 | 已取得原件、SHA-256 已登记；已按整合目录复核逻辑结构运算体系七部分（印刷页79–623），重点完整核对第4）428–510、第5）511–550、第6）551–591、第7）592–623；另阅读结构还原体系624–772、3.7结构化计算运转机制、第五章创世编译器及中间件相关章节。非本轮目标的全书其他存在论分支不宣称通读 | 七部分分别覆盖前八次解构、统一计算理论/语言/内核规范、形式理论、思维运算模型、开放域初步论证、统一底层元逻辑连续性评估、结构呈现必然性与四项性质。新增 THEORY_V1_0_SEVEN_PARTS_SYNTHESIS.md；作者主张、形式证明、代码测试和真实验证严格分级 |
| SRC-002 | LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0.zip | ChatGPT Library 根目录 | 已取得原始 ZIP；277 条目；SHA-256：ed9a3dee59c8cb40c2f24c74d8f6786f1def3b236af067ea0deac9e0b436c60a；V5 全套 186 passed/1 skipped，V4.1 冻结回归 59 passed，ConcreteReadPort Golden 6 passed，发布验收脚本 14/14 PASS | 仅为 V5.0-GA-BASELINE-CANDIDATE；TEST_RESULTS 明确 G2 PostgreSQL RLS 真实引擎未实证、G3 102 字段全部 OPAQUE_UNMAPPED、G7 未准入 Shadow/Canary；Strict simulated GA 与 Production GA 均未声明 |
| SRC-005 | 《LCSE 前八次阶段性本质解构与统一计算理论、语言及内核规范》V0.9 | SRC-002 内 docs/LCSE_前八次解构与计算理论_V0.9.txt | 已读取全文主要章节 | 当前统一计算理论的重要工程规范依据；仍需逐条对照原始解构稿 |
| SRC-006 | 《LCSE 逻辑迫使性 AI 中间件流程机制与工程实现设计》V0.2 | SRC-002 内 docs/LCSE_Middleware_V0.2.txt | 已读取全文 | 中间件架构和接口设计基线；不是已完成软件发行版 |
| SRC-007 | 《拓扑光子结构化计算芯片技术体系》3.7“结构化计算运转机制的底层逻辑与全流程” | SRC-001 PDF 内嵌章节 | 已读取章节主流程和层级边界 | 物理载体与结构化运转机制研究；其中物理参数、性能指标不得当作实测事实 |
| SRC-008 | 《拓扑光子结构化计算芯片技术体系》第五章“创世编译器基础架构” | SRC-001 PDF 内嵌章节 | 已读取主要编译层级、模块与语义映射内容 | 结构语义到 SIR/后端/物理载体的编译衔接研究 |
| SRC-009 | 第八次解构及统一结构运算模型相关文本 | SRC-001 PDF 内嵌章节、SRC-005 | 已读取主要核心章节 | 统一元逻辑贯穿完整结构运算；Nmind/ThinkGraph/Event、操作语义、结构变化和开放域局部证明的关键依据 |
| SRC-010 | 《“逻辑结构运算体系”的核心本质解构——修订整合版》PDF | SRC-002 内 `vendor/v4_1_0/reference_sources/` | 已提取并阅读全文文本；重点复核第4）存在性、第5）最小性、第6）唯一性、第7）四项性质逻辑关系 | 对 P(S) 数学定义、有限/无限表示边界、不可约与最小基数、语义唯一与语法不唯一进行工程化对照；不是独立 Library 原件 |
| SRC-011 | 《LCSE 逻辑迫使性 AI 中间件流程机制与工程实现设计 V2.0》PDF | SRC-002 内 `vendor/v4_1_0/reference_sources/` | 已提取并阅读全文文本；重点复核七层架构、十二阶段流程、P(S)、结构约束运算、模块设计和验收标准 | 中间件 V2.0 设计基线；与 SRC-010 的第4）—7）部分联合用于 NGM 更新；不是 Production GA 证据 |

## B. 尚需单独取得或核验的独立原始材料

以下名称在综合文本中出现，但当前 Library 根目录只有 SRC-001 与 SRC-002 两个独立文件；本轮在 SRC-002 的 vendor/reference_sources 中定位到 SRC-010、SRC-011 两份随包参考 PDF，但它们仍不是独立 Library 原件。不能仅凭汇编引用就认定对应独立原件已取得：
- 《逻辑迫使性结构还原体系》完整独立原始工具文档；
- 《AI 算力思维架构》独立完整文本及结构信息运算、结构信息五要素、输出目标结构四核心要件的原始章节；
- 《逻辑结构运算体系核心本质解构》各次独立原始稿、完整整合版和第八次联合内核独立代码包；
- 《逻辑迫使性中间件及位阶分离通用范式架构》独立原件；
- 拓扑光子芯片技术体系完整独立文件（如其与 V1.0 内嵌章节有版本差异）；
- RuleProtocol/SIR 的独立冻结规范及后续修订稿。

## C. 明确排除范围

- Library / 游戏制作中的 VN Simulator 资料属于另一个应用项目，不作为当前 LCSE 中间件主仓库的代码基线。
- 用户明确禁止的另外两个代码仓库现阶段不得读取、引用、检索或操作。
- V5.0 DEV-0.17 ZIP 内部自带的 V4.1 vendor 快照属于用户明确提供的 DEV-0.17 工程包内容；仅可作为该包内部的历史基线/适配资产审查，不得因此访问用户禁止的外部仓库。

## D. 取得状态规则

LOCATED：已定位；READ_PARTIAL：部分读取；READ_COMPLETE：完整读取；HASH_VERIFIED：原件哈希登记；TESTED：明确环境复跑；BLOCKED：缺文件/环境/必要信息。

所有资料必须登记原始文件名、版本、来源、哈希（适用时）、内容范围、读取状态和派生关系。缺失材料应明确标记，不得用推测补齐。


## E. 研究分支 NGM 工程快照（与 DEV-0.17 分开登记）

| ID | 资料 | 来源 | 当前状态 | 用途与边界 |
|---|---|---|---|---|
| SRC-012 | NGM research kernel `src/lcse_nextgen/` | 本仓库 `research/m0-source-integration` 分支 | 已定位 58 个条目；关键模块已抽查；源码树 HEAD 以本次最新分支提交为准 | 新一代中间件研究代码主线；包括 OpenDomainPipeline、三轴 scope、LocalScope/ProofImpact、SIR/0.2、RuleProtocol projection、PostgreSQL stores、proof revalidation worker 等。独立于 DEV-0.17 ZIP，不得混用测试结果 |
| SRC-013 | NGM tests `tests/nextgen/` | 同 SRC-012 | 已定位 38 个测试文件；GitHub Actions Python 3.11/3.12/3.13 CI 成功 | 研究内核测试集；PostgreSQL 16.16 专用 CI job 已配置 `LCSE_TEST_POSTGRES_DSN` 并实测 16 passed；Python 主测试矩阵仍为 401 passed / 3 skipped |
| SRC-014 | PostgreSQL migrations 001—022 | 同 SRC-012 `migrations/postgres/` | 已定位 22 个 SQL 迁移及 README runbook | PostgreSQL 16+ 参考部署迁移；必须通过专用 PostgreSQL CI job 和真实环境验证，迁移文件存在不等于真实数据库验收 |
| SRC-015 | NGM Research Kernel 源码审计初报 | 本仓库 `02_ENGINEERING/NGM_RESEARCH_KERNEL_CODE_AUDIT_2026-12-21.md` | 已创建 | 模块职责、现有优势、生产差距和下一阶段审计顺序；初报不是完整安全/形式化审计 |

注意：`LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0.zip` 仍仅是历史候选基线。NGM research kernel 才是当前下一代中间件研究主线；两者的代码、测试和成熟度必须分别报告。
