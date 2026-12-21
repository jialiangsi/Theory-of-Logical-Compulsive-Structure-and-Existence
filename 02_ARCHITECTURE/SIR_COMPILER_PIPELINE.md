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
- structure_map：源结构实例（ID@version）到目标结构实例的映射；
- relation_map：源关系到目标关系的映射；
- constraint_map：源约束到目标约束的映射，并保持 P_ID/P_TASK/P_EXEC 分类；
- operation_map：源 Nmind 到目标 Nmind 的映射；
- event_map：源事件到目标事件的映射；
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

当前仓库未注册完整五层转换 pass。现有 SIR→RuleProtocol 编译只对 COMPUTE_PRIMITIVE / SCHEDULING 层开放；尚未实现完整 DSL→SIR 前端和 COMPUTE→HARDWARE lowering。DSL/0.1 的布尔公式与原子已有参考解释器；V2.0 模态算子当前由独立 `LCSE-MODAL/0.1.0` 候选模块评估，尚未纳入正式 SIR lowering。


## 当前代码落点（NGM）

`src/lcse_nextgen/sir_lowering.py` 已实现相邻层转换契约校验：
- 只允许 INTENT → COGNITION → SCHEDULING → COMPUTE_PRIMITIVE → HARDWARE_PRIMITIVE 的相邻推进；
- 源/目标 SIR hash、层级、scope、锚点、目标结构/版本、身份契约、证据快照和精度绑定；
- structure/relation/constraint/operation/event maps 必须覆盖全部源对象，且目标引用必须存在；
- 结构类型、身份契约、scope、静态/动态与时间绑定轴，关系语义/证据、事件状态及 P_ID/P_TASK/P_EXEC 分类不得在无证明情况下改变；
- source map 必须绑定目标 SIR；
- proof obligation 必须在目标 SIR 中存在且状态为 PASS；
- 必须注入独立 `SIRTransformationCertificateVerifier`，checker_ref 必须与 verifier 身份一致，缺失或失败均拒绝。

此外，`sir_v2_backend.py` 已提供 `verify_sir_v2_backend_artifact`，在消费端重新解析签名 BackendRegistry、重新验证 SIR/admissibility、重新匹配 backend，并逐字段重算 preservation claims 与 certificate hash；编译端生成证书不再被视为自证完成。

`sir_v2_protocol.py` 现直接从 SIR/0.2 构造 RuleProtocol/2.1 请求，不再降级成 SIR/0.1。请求绑定原始 SIR/0.2 hash、P(S) certificate ref/digest、签名 P(S) trust receipt ref/digest、RuleSnapshot、BackendRegistry snapshot 和 backend artifact digest；协议字段由 SIR/0.2 的结构、约束分类、ThinkGraph 与回读合同直接派生；操作前置/后置条件、domain rule、target conditions、readback postconditions 作为带 scope/version 的 `SIRExternalRuleReference` 保留，不伪装成 P_ID/P_TASK/P_EXEC 约束，并由独立 verifier 重编译核验。

当前这些是可复用的 transformation contract validator 与 backend artifact verifier，不代表五层 lowering pass 已经实现。实际 pass registry、签名发布治理、各层转换器、可检查语义保持证明和真实硬件后端仍是待完成项。没有已注册的相邻层 pass 时，系统不得伪造转换或跳过中间层。
