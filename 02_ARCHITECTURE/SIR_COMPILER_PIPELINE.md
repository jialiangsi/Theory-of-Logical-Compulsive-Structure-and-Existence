# SIR 多层编译管线与转换契约

## 抽象层

SIR 的五层抽象顺序为：

INTENT → COGNITION → SCHEDULING → COMPUTE_PRIMITIVE → HARDWARE_PRIMITIVE

每个 lowering pass 只能前进一个相邻层级，不得跳层或反向。中间层未实现时，编译器必须失败关闭。

## 转换契约

每个 pass 输出：
- source_sir_hash / target_sir_hash；
- source_layer / target_layer；
- versioned rule_ref；
- constraint_map：源约束到目标约束的映射；
- operation_map：源 Nmind 到目标 Nmind 的映射；
- source_map_ref；
- proof_obligation_refs；
- preservation_certificate_ref；
- checker_ref。

校验器核对源/目标 SIR 有效性、哈希、层级相邻性、scope、anchor、precision、目标身份、约束/操作映射覆盖、source map 和证明义务状态。

## 语义保持边界

上述检查只证明转换声明和结构映射完整、内部一致；不等于数学意义上的语义保持定理。真正的语义保持需要：
1. 每层的观察语义与等价关系；
2. 规则的前提/结论；
3. 对身份、关系、约束、事件和副作用的保持定理；
4. 独立 checker 或可检查证明；
5. 反例与边界测试。

当前仓库未注册完整五层转换 pass。现有 SIR→RuleProtocol 编译只对 COMPUTE_PRIMITIVE / SCHEDULING 层开放；尚未实现完整 DSL→SIR 前端和 COMPUTE→HARDWARE lowering。
