# EAG-PS 与 P(S) 有限语言证书模型（NGM 参考实现）

## 1. 设计边界

开放域候选生成与 P(S) 最小性证明是两个不同问题。LLM、检索、结构抽取、反例扩展等可帮助提出候选谓词，但不能因为候选生成器停止输出，就认定候选全集已经穷尽。

只有在固定 grammar、schema、常量域、语义版本、成本模型和搜索预算下完成规范化 AST 的完整枚举，并且剪枝可靠，才能标记 GENERATION_COMPLETE_WITHIN_BOUNDS。任何 LLM/启发式候选加入后，候选全集必须标记 GENERATION_INCOMPLETE；若预算中断则标记 SEARCH_BUDGET_EXCEEDED。

## 2. 当前实现范围

src/lcse_nextgen/eag_ps.py 提供：
- EQ / NE / EXISTS 三类有限谓词语法；
- 类型化 schema 和常量校验；
- canonical AST 与稳定候选 ID；
- CandidateManifest，绑定 grammar/schema/constants/预算/生成器版本；
- 四值候选评估，保留 UNKNOWN 与 CONFLICT；
- 有限候选集上的精确最小覆盖求解；
- 负例排除 witness；
- 证书哈希和独立 bit-mask DP 检查器；
- 区分冻结有限语言内认证最小，与生成候选集内最小。

## 3. 结果状态

- CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE：只对声明的冻结有限语言成立；
- MINIMAL_WITHIN_GENERATED_CANDIDATES：仅对当前生成候选集成立，不宣称开放域全局最小；
- INSUFFICIENT_EVIDENCE：存在未知证据，禁止二值化；
- EVIDENCE_CONFLICT：存在支持/反驳冲突；
- NOT_FINITE_DEFINABLE_IN_LANGUAGE：当前候选语言内无解；
- SEARCH_BUDGET_EXCEEDED：候选枚举或搜索预算不足，不得称为完成。

## 4. 独立性边界

当前主求解使用组合枚举；证书 checker 使用独立 bit-mask DP 重新计算最小基数并枚举最优集合。这比单纯重复读取求解器输出更强，但同属同一代码库，不构成第三方/独立团队实现。生产等级需有独立实现者根据冻结规范重写 checker，并使用隐藏测试集。

## 5. 适用限制

当前语法仅含 EQ/NE/EXISTS，不支持一般关系逻辑、递归谓词、任意函数、时间演化、复杂类型和通用 DSL。它是 EAG-PS/P(S) 的最小研究原型，不是开放域本体学习器或完整结构还原系统。证书只证明声明的有限样本/论域、语义和候选语言内的性质，不自动证明现实因果、物理存在或无界完备性。
