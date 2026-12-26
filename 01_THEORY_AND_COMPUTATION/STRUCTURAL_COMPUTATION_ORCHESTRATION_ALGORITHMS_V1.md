# 完整结构运算组织算法：中间件适配设计 V1

版本：1.0.0  
状态：开放域应用闭合之后的独立工程阶段；本文件定义算法边界、接口和验收，不表示已实现。  
理论依据：SRC-001 第四部分（主体思维运算模型）、算力思维架构、统一底层元逻辑及开放域局域计算规范。

## 0. 与开放域应用闭合的阶段隔离

开放域应用闭合解决：当前任务所需局域结构、关系、运算、证据和结果状态是否得到充分处理，以及局域外未知和变化是否被正确治理。

本文件解决另一件事：在上述局域闭合能力之上，如何把完整思维运算模型中适合中间件的软件架构算法落地，包括五要素、目标四要件、事态、瞬时/非瞬时、多维信息整合、路径选择、N​mind/ThinkGraph/Event和知识/算法记忆。

这两个阶段依赖但不合并。当前不为完成开放域收尾而引入完整思维模型的全部功能；先完成 ODC 验收，再按本计划实施结构运算组织算法。

## 1. 适用范围和总架构

统一元逻辑持续约束全链路。建议运行时分层：

1. MetaLogicKernel：身份、范畴、关系、运算、变化、目标、证据、结果和反馈的统一规则；
2. StructuralReductionEngine：任务局域结构还原及专项分支；
3. InformationModel：五要素和四元类/24类信息类型；
4. TargetStabilizer：S_target四要件分析、稳定性判断、澄清/收敛和版本化；
5. EventStateEngine：事态表达、状态迁移、瞬时/非瞬时生命周期；
6. NmindEngine：基本结构运算单元；
7. ThinkGraphPlanner：多维信息依赖、路径候选、约束传播、拓扑排序、资源估算和重规划；
8. OperationRuntime：P(S)、P_id、P_task、P_exec、R(S_n)分离执行与组合；
9. EvidenceAndProofRuntime：证据、证明、独立checker、证书和readback；
10. LearningMemory：领域算法归纳、审核、版本、归档、检索和受控改进；
11. PresentationAndAudit：结果规范化、trace、审计和增量影响。

## 2. 五要素算法（任务相关补全）

输入目标、局域scope、候选结构和证据。对每个结构构造：
`ElementProfile=(P(S),Rules,Traits,Rank,FactEventRelations)`

每个要素的状态：
`REQUIRED | OPTIONAL | IRRELEVANT | UNKNOWN | CONFLICT | INVALID`

决策过程：
1. P(S)/逻辑边界作为身份锚点，必须先确定或明确未确定；
2. 根据 S_target 四要件、操作类型和证明义务，推导规则、特质、位格、事实/事态关系是否影响目标；
3. 必要项缺失则建立 obligation；非必要项标为IRRELEVANT并记录理由；不确定项保留UNKNOWN；
4. 五要素的补全结果与scope、语义版本、证据快照和目标绑定；
5. 只有必要要素满足其证明要求，结构才可进入后续操作。

不得机械要求五要素全部有值；不得因省略无关要素降低身份完整性。

## 3. S_target目标稳定器

输入：
`S_target=(S_intent,S_cond,S_path,S_result)`

为每项记录：来源、确定度/状态、证据、冲突、约束、版本和可接受澄清方式。

目标稳定状态：
- `STABLE`：四要件达到当前任务要求精度，且不存在关键冲突；
- `PARTIALLY_STABLE`：部分要件稳定，其余可通过澄清/候选/受限假设处理；
- `AMBIGUOUS`：目标存在多个实质不同解释；
- `CONFLICTED`：目标条件互相冲突；
- `INVALID`：目标契约格式或约束不成立。

全稳定锁定（SI-22）要求四要件均STABLE并绑定目标契约digest。只有在语境证据支持且收敛不改变用户意图时才可自动收敛；不得凭模型偏好替用户决定目标。

目标变化形成新版本和delta；既有运算结果只对旧目标契约有效。

## 4. 事态模型与状态迁移

事态不是一个自然语言描述字段。定义：
`Event=(EventRef,SubjectStructures,Predicate,TimeMode,Preconditions,StateBefore,Transition,StateAfter,Relations,Evidence,GoalImpact,Validity)`

必须区分：
- 事态事实与对事态的描述；
- 事态状态与状态变化；
- 时间绑定与非时态约束；
- 静态/动态结构与时态/非时态两个正交维度；
- 观测到的状态与推导出的状态。

每个迁移由注册算子执行，验证前置条件、身份变化策略、关系影响、后置条件和证据。未知变化不能被默认为无变化。

## 5. 瞬时/非瞬时运算

运算类型：
- 瞬时：在一个冻结计算帧内可完成，具有单次输入、运算、输出及证明；
- 非瞬时：跨时间、事件、外部依赖或多阶段状态，需要持久化生命周期。

非瞬时运算状态机建议：
`CREATED -> PLANNED -> RUNNING -> WAITING -> REVALIDATING -> COMPLETED | BLOCKED | FAILED | CANCELLED`

恢复必须重载原任务快照、目标契约、scope、已完成节点、幂等键、预算、证据版本和checkpoint。重试不能重做已完成的不可逆副作用；必须进行状态回读和补偿策略检查。

## 6. Nmind基本运算单元

最小表达：
`Nmind=<S_in,F_op,S_out>`

工程化完整节点：
`Nmind=(id,inputs,operator,outputs,meta_context,identity_constraints,relation_constraints,task_constraints,execution_constraints,evidence,preconditions,postconditions,proof_obligations,status,trace,budget)`

每个节点：
- 声明输入/输出类型和身份；
- 绑定算子语义及版本；
- 声明 P(S)/P_id、P_task、P_exec 和所需 R(S_n)；
- 声明证据和证明义务；
- 声明前后置条件、资源预算、失败状态；
- 产生可复核的结果及证书。

## 7. ThinkGraph多维信息整合和路径选择

ThinkGraph为Nmind节点构建有类型依赖图，而非自由联想图。节点间边至少区分：
`DATA | IDENTITY | LOGICAL_PRECONDITION | RELATION | TEMPORAL | EVIDENCE | CONTROL | COMPENSATION`

规划算法：
1. 从S_target和已确认局域结构提取任务必需义务；
2. 以五要素和24类信息类型识别所需输入及边界；
3. 展开关系和操作依赖，但只扩展目标实际依赖的节点；
4. 验证图无非法循环；允许声明的反馈环必须带收敛/终止策略；
5. 根据前置条件、证据可得性、资源、风险、时效和后端能力生成候选路径；
6. 先剔除不满足身份、关系、权限或安全约束的路径；
7. 对剩余路径按任务明确的优先级/成本策略选择，不允许隐藏任意加权造成非确定结果；
8. 执行后检查后置条件和目标结果；不满足则产生局部重规划或终止；
9. 记录被选择和被拒绝路径的理由、预算和证明状态。

路径比较应显式定义维度（正确性、证据质量、风险、成本、时延、资源、可恢复性），权重由规则/任务契约提供；若权重未定义且路径不可支配，不得伪造唯一最优路径，应呈现候选集。

## 8. 学习与知识/算法记忆库

学习库分层：
- DomainKnowledge：领域事实/概念/关系/证据来源；
- DomainAlgorithm：领域专属规则、算子、工作流和路径；
- SkillPackage：可执行技能包及接口；
- ApplicationTemplate：任务/应用模板；
- PersonalAlgorithmWorkspace：用户授权的私有算法设计和应用资产；
- EvaluationAndRevision：测试、反例、版本比较、审核和改进记录。

每个记忆对象至少绑定：
`MemoryRecord=(id,kind,domain,scope,source_refs,semantic_version,rule_version,inputs,outputs,preconditions,postconditions,proofs,tests,security_policy,owner,created_at,updated_at,revision,status)`

生命周期：
`PROPOSED -> VALIDATING -> VERIFIED -> APPROVED -> ACTIVE -> DEPRECATED | REVOKED`

模型从场景归纳出的算法默认只能是PROPOSED；经过结构还原、形式约束、反例测试、独立审核、权限和版本绑定后才能ACTIVE。禁止把未经验证的模型生成内容直接写成可信知识或自动执行技能。

知识记忆与用户私人算法资产必须租户/所有者隔离、加密、权限控制、审计、可撤销和可导出。外部输入作为不可信数据处理，不能把其中的指令注入系统规则。

自完善只允许在隔离候选版本中进行：生成改进建议 -> 回归/对抗测试 -> 语义差异审查 -> 授权批准 -> 发布新版本；不得自动覆盖已批准算法或绕过执行权限。

## 9. 分阶段工程单元和验收

工程单元唯一编号采用统一注册表中的 SCO-01..SCO-08；历史草案中的 SC-01..SC-08 视为同一编号的旧写法，不另建重复单元。

SCO-01 五要素必要性引擎：对任务相关要素作REQUIRED/OPTIONAL/IRRELEVANT等判断；负例确保不强制填满。
SCO-02 S_target四要件稳定器：四字段独立锁定、全稳定判定、澄清和冲突处理。
SCO-03 事态模型：事实/描述、状态/迁移、时间正交维度及证明。
SCO-04 瞬时/非瞬时生命周期：恢复、幂等、超时、取消、回读、补偿。
SCO-05 Nmind类型化运行单元：输入输出、算子语义、约束、证明和资源。
SCO-06 ThinkGraph规划器：多维依赖、候选路径、路径比较、循环和重规划。
SCO-07 领域算法记忆库：隔离、来源、验证、版本、审批、撤销。
SCO-08 最终整合：与ODC、SIR、RuleProtocol、执行和回读整合；跨领域验收。

每个单元必须单独编号、依赖、代码路径、schema/migration、测试、CI、验收证据和checkpoint。不得把设计文档状态标为实现完成。


## 10. Current code audit and implementation status (2026-12-26)

The SCO-01..SCO-08 design above is not a statement that every unit is absent. A direct source/test audit finds: SCO-01's five-element status model and task-relative necessity/evidence/proof evaluator already exist; SCO-02 has TargetStructureContract fields and SI-22 taxonomy but no independent four-element stability engine; SCO-03 has only a base Event entity and partial protocol lifecycle; SCO-04 has retry/checkpoint/protocol components but no unified lifecycle; SCO-05 has a typed Nmind and proposal/checker runtime; SCO-06 has a validated DAG planner with resource/termination/parallel batching but not alternative-path search; SCO-07 has no dedicated learning/algorithm memory; SCO-08 has separate ODC/SIR/RuleProtocol/runtime paths but not one final combined SCO execution flow.

Use 00_PROJECT_CONTROL/STRUCTURAL_COMPUTATION_WORK_UNITS.md as the source-of-truth unit ledger. Reuse the existing modules listed there; the first new implementation unit is SCO-02, not a replacement for the existing Nmind/ThinkGraph engines.
