# ThinkGraph DAG Planning、资源预算与终止契约

状态：NGM 参考实现。ThinkGraphPlanner 只生成不可变计划，不执行节点或外部副作用。

## 1. 规划输入

ThinkGraph 由 Nmind 节点、依赖边、merge_policy_refs、iteration_limit、resource_budget_ref 和 termination_condition_ref 构成。当前图结构必须是 DAG；节点、边、scope、迭代上限和预算/终止引用均需通过严格类型校验。

每个节点必须：
- 通过统一元逻辑验证；
- 通过独立 checker，且双方 verdict、失败/未决/冲突义务、输出结构和 scope 完全一致；
- 由 OperationRegistry/SQLiteOperationStore 精确解析到签名 OperationDefinition；
- 与注册版本的 OperationContract 完全相等。

## 2. 可信计划上下文

PlanContextRegistry / SQLitePlanContextStore 管理签名的：
- ResourceBudgetSnapshot：max_nodes、max_parallelism、max_iterations、max_runtime_ms、max_cost_units；
- TerminationSnapshot：终止条件引用、scope、最大迭代次数和 proof_ref；
- merge policy 引用集合；
- resource_cost_ref 到成本单位的目录。

计划解析时会验证发布凭证、scope、有效期、merge policy 引用和每个节点的成本映射。未来生效上下文在生效前为 UNRESOLVED。计划上下文摘要覆盖预算、终止契约、merge refs 和逐节点成本。

## 3. 并行批次

同一拓扑深度的节点只有在其 OperationContract 同时声明 deterministic + parallel_safe 且携带 proof_refs 时，才有资格进入并行批次。Planner 还必须确认节点之间读写 footprint 不冲突：
- A 的写集合不得与 B 的读/写集合相交；
- B 的写集合不得与 A 的读/写集合相交。

任何冲突都拆分为不同批次。最后按 max_parallelism 再切分。并行声明或资源预算不能覆盖数据冲突。

## 4. 资源和终止约束

Planner 强制：
- 节点数不超过 max_nodes；
- 图 iteration_limit 不超过预算和终止契约的上限；
- 每个节点必须存在成本映射；
- 总成本不超过 max_cost_units；
- 每个 join 至少绑定一个已登记 merge policy；
- 所有节点处于同一 scope。

max_runtime_ms 被保留在完整预算快照中，实际运行时必须由未来执行器强制执行；当前 Planner 不运行节点，也不能证明真实执行耗时。

## 5. 计划摘要

ExecutionPlan 绑定：
- 图 ID、拓扑顺序和分层并行批次；
- 每个节点对应的 operation snapshot digest；
- 完整预算快照、终止快照和逐节点成本；
- merge policy refs；
- plan context digest；
- plan_digest。

计划摘要可用于后续执行授权、幂等、审计和状态回读，但它本身不是执行许可。

## 6. 明确限制

- PlanContextRegistry 的 HMAC 是参考签名机制；生产必须接入外部 authority service 和 KMS/HSM。
- SQLitePlanContextStore 是单机参考实现，不是分布式生产数据库。
- merge policy refs 目前由已签名上下文登记；尚无独立的 merge 表达式 AST、形式语义解释器和蕴含证明器。
- termination proof_ref 目前是受签名保护的引用，尚无通用终止证明验证器。
- max_runtime_ms 尚待执行器落实；当前无实际调度、锁、超时、取消、补偿或结果回读。
- 迭代执行语义、循环不变式和收敛证明尚未实现。
