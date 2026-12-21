# 创世编译器软件阶段：SIR lowering 与后端能力匹配

## 1. 编译器职责

编译器把已规范化、类型检查、统一元逻辑验证的结构运算表示，降低为目标后端可理解的操作计划。它不能把 LLM 生成的自然语言或候选 AST 直接当作可执行程序。

当前 NGM 编译阶段：
1. 验证 SIR 版本、结构引用、scope、关系、P_ID/P_TASK/P_EXEC、ThinkGraph、证明义务、后端需求和 readback；
2. 按后端 profile 匹配操作原语、结构类型、能力引用、资源预算、确定性和回读能力；
3. 生成 RuleProtocol 请求（不签发 capability、不执行操作）；
4. 校验 SIR 与 RuleProtocol 的 hash、目标结构/版本、身份契约、P_ID/P_TASK/P_EXEC、前后置条件、身份策略和流程步骤一致；
5. 生成语义保持证书，记录源 SIR hash、协议 hash、后端和被保留字段。

## 2. 后端能力描述

BackendCapabilityProfile 需明确：
- backend_id / family / version / scope；
- capability_refs；
- supported_operation_ids；
- supported_structure_types；
- resource_budget_refs；
- 支持的副作用类别；
- readback_supported；
- deterministic。

任何必需能力缺失都应阻止 lowering，不得把“不知道是否支持”当作支持。

## 3. 语义保持边界

当前证书是同仓库内的结构字段对齐证明/哈希记录，不是数学意义上完整语义保持证明。生产级需对每个 compiler pass 定义观察语义、等价关系、保持定理和独立 checker；优化重写必须有规则版本和证明义务。

## 4. 软件与物理后端

软件后端是当前交付路线。拓扑光子芯片的后端 profile 未来可声明物理原语、拓扑模式、可用资源、采样/纠错、回读和性能指标，但在器件实测和独立验证前不得被注册为可生产执行后端。
