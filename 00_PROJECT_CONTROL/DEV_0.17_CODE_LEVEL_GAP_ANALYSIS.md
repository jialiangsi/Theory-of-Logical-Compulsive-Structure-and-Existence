# DEV-0.17 代码级差距分析（初审）

状态：基于 ZIP 内源码、文档和测试的静态审查；不是完整安全审计或生产验收。

## 1. 重要结论

DEV-0.17 已把有限形式化内核、证据、SIR、RuleProtocol、Proof Bundle、合成治理、持久化模拟执行、Fake Provider、回读和离线回放组合起来。它是有价值的工程候选基线，但尚未实现完整结构运算运行时，也尚未形成生产级真实后端闭环。

## 2. 理论到代码的主要映射

| 理论/架构对象 | DEV-0.17 对应 | 初审状态 |
|---|---|---|
| P(S) 有限求解 | vendor/core_v0_8/lcse_pkernel.py、joint_kernel.py | 有限域原型；算法 A/B 差分路径存在于 joint_reduce |
| 四值证据 | joint_kernel.py、trust.py | 合成/冻结输入范围内有实现 |
| DSL | vendor/dsl_0_1、dsl_contract.py | DSL 0.1 有限实现；完整语言/通用语义仍待核 |
| SIR | sir.py | 类型化操作节点、DAG、约束/证据/证明引用；尚非完整结构运算 IR |
| RuleProtocol | sir.py、joint_kernel.py | 协议一致性与白名单/引用绑定；治理授权另行处理 |
| Proof Bundle | proof_bundle.py | 绑定 DSL、P(S)、证据快照、SIR、协议摘要 |
| Durable Governance | durable_governance.py、governance.py | SQLite 合成治理/HMAC 测试密钥，不是生产 PKI |
| Durable Execution | durable_execution.py | SQLite lease/fencing/Saga/Outbox 测试实现 |
| Provider | provider.py | Fake Provider，仅用于模拟 |
| Readback | execution.py、durable_execution.py | 从 Fake Provider 读取，不是独立真实外部系统验收 |

## 3. 关键缺口

### 3.1 完整结构运算语义缺口
现有 SIR 主要表达操作名称、输入/输出类型字符串、backend、依赖、前置/后置条件引用、资源范围和 action。尚未完整承载多输入/多输出结构和关系语义、R_meta 全维度及其适用范围、结构身份变化策略、领域操作语义/效果模型、目标输出结构的独立成立契约、运算轨迹、证明义务与变化前后对应、Nmind / ThinkGraph / Event 的统一运行语义、运算组合律、资源调度、迭代和终止条件。因此不能把现有 SIR Validator 通过等同于完整结构运算语义已验证。

### 3.2 元逻辑贯穿性缺口
当前代码具有 P_id/P_exec/P_task、证明义务、前后置条件和证据绑定等部分基础，但尚未将统一元逻辑规则形式化为贯穿结构指称、身份、关系成立、领域运算合法、结构变化、目标结构形成、输入输出对应和执行后结果验证的统一操作契约。NGM 必须把这些义务附着于每个 Nmind/操作和编译、执行、回读边界，而非只在入口进行一次校验。

### 3.3 独立检查边界
- P(S) 内核具有枚举求解与独立证书重算；joint_kernel.py 还包含算法 A 与独立 DP 算法 B 的差分比较。
- 但 V5 的 proof_bundle.independently_check_bundle 仍调用同一 validate_sir、solve_reference_ps 和证据快照重建路径；它是独立重新执行绑定逻辑的一部分，不等于由完全独立实现重建整个 SIR/RuleProtocol/ProofBundle 语义。
- DSL contract 的 checker 独立检查部分 AST 形状/类型和 hash，但依赖原始规范化结果，完整解释器与语义 checker 的独立性仍需加强。

### 3.4 生产执行缺口
durable_execution.py 与 provider.py 的当前闭环依赖 SQLite 和 FakeProvider。它不能证明 PostgreSQL 多租户 RLS、跨节点 lease/fencing、真实外部 Provider 的原子 CAS、真实 KMS/PKI、真实副作用幂等、分布式崩溃恢复、外部 readback 和补偿可靠性。任何执行成功状态均应继续标注 SYNTHETIC_TEST_ONLY。

### 3.5 开放域处理缺口
EAG-PS 候选生成和有限 DSL 原子语言之间的边界需要真正实现为候选登记、证据锚定、来源谱系、反例驱动、未知结构扩展、范围局部化和预算治理。LLM 不能成为候选事实的确证者，也不能把未穷尽候选空间标为 complete。

## 4. 继承策略

保留并复用：有限 P(S) 求解/证书、四值证据、DSL 规范、现有 SIR/RuleProtocol、Proof Bundle、治理/执行/回读流程设计、V4.1 只读适配资产、测试和发布证据框架。

重构/补齐：统一元逻辑 contract、完整结构运算对象模型、Nmind/ThinkGraph/Event 运行时、语义 IR、编译语义保持、真正独立 checker、开放域候选/证据工作流、真实数据库/Provider 适配。

禁止：将现有模拟测试称为生产验证；将 P(S) 等同于全部结构运算；将结构还原缩减为前置识别；将 RuleProtocol 与未来 SIR 等同；将光子硬件假设作为当前软件成立前提。
