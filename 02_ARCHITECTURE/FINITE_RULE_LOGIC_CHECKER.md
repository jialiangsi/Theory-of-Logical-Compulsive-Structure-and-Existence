# 有限域规则蕴含与冲突检查器（finite-rule/1）

状态：已实现的有限域证明组件；不是开放域通用定理证明器。

## 1. 设计边界

`FiniteDomainRuleLogicChecker` 将规则形式表达引用解析为带显式有限域的受限 AST，在声明域的笛卡尔积上穷举求值。它只对该有限域、该 AST 版本和该表达式摘要负责；不把有限域结果外推为开放域真理。

任何未知 schema、缺失表达式、域不一致、赋值空间超限或求值类型不兼容，均返回 UNKNOWN。表达式内容哈希不匹配返回 FAIL。

## 2. 有限表达语言

schema：`finite-rule/1`。

支持：
- `const`：布尔常量；
- `and` / `or` / `not`；
- `eq` / `ne`；
- `lt` / `lte` / `gt` / `gte`；
- `in` / `not_in`。

每个字段必须出现在显式 domain 中。每个字段的值域必须非空、有限、同类型、无重复。表达式 AST 最大深度 32、节点数 256；默认最大赋值数 10,000。超限不近似、不采样、不猜测，返回 UNKNOWN。

表达式文档摘要由 schema_version、domains、condition、effect 共同计算，并与 RuleRecord.formal_expression_hash 比对。

## 3. 规则收紧证明

对于 lower 和 higher，要求二者使用完全相同的有限域。对每个赋值：
- lower 与 higher 的 effect 必须完全相同（当前没有通用 effect 偏序证明器）；若 effect 不同，返回 UNKNOWN。
- 若 lower 条件成立，则 higher 条件也必须成立；
- 发现一个 lower=true 且 higher=false 的反例，返回 FAIL；
- lower 在整个域内不可满足，也返回 FAIL，避免把空规则当成有意义的收紧；
- 全域穷举且存在 lower 可满足赋值、无反例，返回 PASS。

这证明的是有限域上的命题蕴含，不证明域外对象或未建模语义。

## 4. 同层规则冲突

若两条规则条件在有限域内有重叠，且 effect 不同，返回 FAIL；若条件互斥，或重叠区域 effect 相同，返回 PASS。表达式/域缺失或空间超限返回 UNKNOWN。

冲突策略仍由 RuleRegistry 的 DENY、REQUIRE_HUMAN、MOST_SPECIFIC、LATEST_AUTHORIZED 处理。checker 只判断有限表达式的相容性，不替代规则权限、层级和 scope 检查。

## 5. 接入方式

将 `FiniteDomainRuleLogicChecker(provider)` 同时注入 RuleRegistry 的 `refinement_checker` 与 `conflict_checker`。Provider 可使用 SQLiteRuleExpressionStore；必须按 formal_expression_ref 精确返回不可变 RuleExpressionDocument；RuleRecord 的签名发布回执再绑定其 formal_expression_hash。

缺少 checker 时，涉及跨层级收紧或同层冲突的规则解析继续 fail-closed，不允许默认 PASS。

## 6. 尚未覆盖

- 无开放域谓词、无限域、实数区间自动定理证明；
- 无完整一阶逻辑、量词、递归、函数解释和自定义领域语义；
- 无 SMT/证明助理后端与 proof object 独立重放；
- 无表达式注册表的持久化、版本撤销和权限 ACL；
- 无从自然语言到有限规则 AST 的可信编译器；
- 形式表达正确性仍依赖来源、定义、scope 和 authority 审查。

因此该组件可用于受限、显式有限域的规则收紧与冲突判定；不得将其标记为完整开放域规则证明能力。
