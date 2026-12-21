# LCSE-DSL/0.1.0 参考解释器审查与 NGM 加固记录

## 1. 资料与代码基线

DEV-0.17 内含 vendor/dsl_0_1/dsl_reference.py，声明 DSL 0.1.0，语法覆盖 EQ/NE/LT/LE/GT/GE/EXISTS/INSTANCE_OF/RELATES/MEMBER_OF/COUNT/BEFORE/STATE_IS/OBSERVED_AS，以及 NOT/AND/OR/IMPLIES。其自带测试报告为 10 passed。它是参考 profile，不是生产完备语言。

## 2. 已发现并在 NGM 副本中加固的边界

NGM 的 src/lcse_nextgen/dsl.py 基于该参考解释器建立独立副本，保留其主要语法和四值语义，同时加固：
- 对程序根对象的未知字段拒绝；
- 对已规范化程序重新计算 AST/schema hash，不信任调用者传入的 hash；
- 常量实际值与声明类型的匹配检查，防止把字符串标成 Int；
- 对 COUNT 的 bool-as-int、空字段名、非字符串 relation 等输入做严格检查；
- schema fields/types/relations/sets 的结构校验；
- evidence 支持/反驳必须为证据 ID 列表，不将字符串 "false" 通过 Python truthiness 当作支持；
- 继续保留 UNKNOWN 与 CONFLICT，不进行隐式二值化；
- 公开 run 路径强制 parse → normalize → typecheck → evaluate。

## 3. 语义限制

- EXISTS 对字段存在性与字段值为 null 作区分；字段不存在只有在快照明确标记 complete_fields 时才可判 FALSE，否则 UNKNOWN。
- RELATES/COUNT 在关系范围未闭合时不能把未观察到关系当作 FALSE。
- OBSERVED_AS 依赖 evidence fact 记录；解释器不会凭模型输出生成传感器事实。
- 当前 DSL evaluator 仍是冻结语义 profile，不是完整关系演算、递归逻辑、任意程序或开放世界自动本体发现。
- DSL 中的对象层谓词结果与证据层状态必须区分；四值是证据/认识状态，不得混同结构本体身份。

## 4. 仍需完成

1. 独立规范文档和 JSON Schema；
2. 完整 schema/term/type/AST property tests；
3. parser fuzzing、恶意 JSON、Unicode、极端数值和资源消耗测试；
4. 独立 checker 从规范重写，不复用主解释器的规范化/求值关键函数；
5. 关系/时间/集合语义的边界测试和数据闭包证明；
6. DSL 到 SIR 的语义保持映射与差分测试。

当前 NGM DSL 副本 14 项原参考测试与额外 hardening 测试均通过；它们仍是同一代码库的单元测试，不等于独立实现或生产验收。
