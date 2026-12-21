# 结构运算代数与组合合法性（研究规范草案）

## 1. 原则

逻辑结构运算不是只对结构执行 P(S) 识别。结构对象、结构信息、关系、约束、领域操作、变化、目标结构和验证共同构成运算域。所有操作均在统一元逻辑约束下解释。

不能从操作名称或实现函数推断其代数性质。交换性、结合性、幂等性、可逆性、单调性、并行安全性和终止性必须由操作定义明确声明并有证明/测试支持。

## 2. 操作定义

OperationDefinition 至少包含：
- operation_id / semantic_version；
- 输入结构类型、基数和 scope；
- 输出结构类型、基数和目标契约；
- 适用领域规则和关系上下文；
- 前置条件、效果模型、后置条件；
- P_id / P_task / P_exec 的适用性和引用；
- 允许的身份变化策略；
- 证据需求、证明义务、独立 checker；
- 资源成本、预算、超时、错误模型；
- 副作用分类、幂等策略、补偿/恢复语义；
- 代数性质声明及其证明/测试依据。

## 3. 核心运算族

以下是类型化运算族的研究分类，不是当前已全部实现的操作清单：

1. Anchor / Identify：目标指称、范围、结构类型和来源锚定。
2. Decompose：结构分解，要求子结构与整体存在可检查的部分—整体对应。
3. Compose / Merge：结构组合或合并，要求关系和合并规则、冲突策略及身份变化策略。
4. Relation：关系建立、关系推演、关系校验与关系撤销。
5. ConstraintMerge：身份、任务、环境/执行和领域约束的分层合并。
6. ConstraintConverge：在给定目标、范围和语义规则下求约束交集/可行域；不可行时返回冲突证据。
7. Map / Transform：结构映射或变换，需给出语义保持或允许偏差。
8. Infer / Evolve：基于关系、规则、证据和状态执行推演、状态演化或结构创建。
9. Validate / Compare：验证结构成立、身份连续性、关系、目标和输入输出对应。
10. Feedback / Revise：吸收新证据、反例和真实回读，触发局部或全局重算。

## 4. 组合规则

若 O1 的输出结构类型、scope、语义版本和身份契约与 O2 的输入契约兼容，且 O1 后置条件蕴含 O2 前置条件，才可构造 O2 ∘ O1。

组合后必须：
- 重新构造组合操作的目标结构契约；
- 合并而不丢失证据谱系；
- 传播未知/冲突状态；
- 保留各步骤的操作轨迹与证明义务；
- 检查身份变化的传递关系；
- 生成组合级错误模型、资源上界和终止条件；
- 重新运行统一元逻辑的全链路检查。

组合合法不等于可合并为一个原子操作；优化器必须证明可观察语义保持。

## 5. 并行与合并

两个操作只有在依赖图、读写集、资源约束、状态版本和副作用策略均允许时才可并行。即使无数据读写冲突，也必须确认外部副作用、租户隔离和顺序语义。

分支结果合并必须有显式 MergeDefinition：输入类型、关系要求、冲突/未知处理、身份策略、证据合并、确定性 tie-break 和合并后目标契约。不得默认把两个输出对象合并为一个结构。

## 6. 变化与身份

变化类型至少区分：
- 属性变化但身份保持；
- 状态变化但身份连续；
- 合法结构变换；
- 分化（一个输入对应多个输出）；
- 合并（多个输入对应一个输出）；
- 创建新结构；
- 身份断裂/范畴异化；
- 无法判定/证据冲突。

身份连续性不能仅由 ID 字符串相同决定。应结合 P_id、时态/因果连续性要求、来源谱系和操作规则；本参考内核中的 ID/lineage 校验只是最低限度原型。

## 7. 代数性质

- Commutative：A∘B 与 B∘A 在明确观察语义下等价；
- Associative：组合括号变化不改变观察语义；
- Idempotent：重复应用不改变结果；
- Invertible：存在满足前后条件的逆操作；
- Monotone：相对于声明的偏序不减少信息/约束；
- ParallelSafe：并行执行不改变声明的观察结果；
- Deterministic：固定输入、证据、语义版本和资源策略产生同一规范结果。

未声明或未证明时一律按“不保证”处理。任何调度优化不得凭经验假定这些性质。

## 8. 失败语义

操作失败至少区分：
- INVALID_INPUT / TYPE_MISMATCH；
- OUT_OF_SCOPE；
- PRECONDITION_FAILED；
- RELATION_UNESTABLISHED；
- DOMAIN_RULE_UNRESOLVED；
- IDENTITY_CHANGE_FORBIDDEN；
- TARGET_NOT_SATISFIED；
- EVIDENCE_INSUFFICIENT / EVIDENCE_CONFLICT；
- RESOURCE_EXHAUSTED / TIMEOUT；
- CHECKER_DIVERGENCE；
- EXECUTION_FAILED / EXECUTION_OUTCOME_UNKNOWN；
- READBACK_MISMATCH；
- REQUIRES_REPLAN。

UNKNOWN、CONFLICT、TIMEOUT、CHECKER_DIVERGENCE 不得转换成成功，也不得简单压成 FALSE。
