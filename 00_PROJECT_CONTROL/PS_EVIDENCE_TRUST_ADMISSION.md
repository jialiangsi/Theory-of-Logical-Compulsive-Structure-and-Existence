# P(S) Evidence-Bound Trust Admission

状态：**Research Kernel / finite-language proof admission**，不是开放域完备性或 Production GA 声明。

## 1. 有限候选语言的可复核边界

EAG-PS grammar 当前版本为 `LCSE-EAG-PS/0.2.0-EQ-NE-EXISTS`。CandidateManifest 不再只保存 schema/constants 的 hash：它保存规范化 schema、规范化 constants、实际 candidate_count、expected_candidate_count、max_nodes、generator provenance 与 manifest hash。

独立 validator 会从 manifest 中的 schema/constants 重新枚举整个有限 grammar，并逐一核对 CandidateAtom 与 candidate_id：
- COMPLETE：候选集合必须与完整枚举逐项相同，且 expected_candidate_count 不超过 max_nodes。
- INCOMPLETE：候选只能是完整枚举的有序子集；不能据此声称有限语言完备。
- SEARCH_BUDGET_EXCEEDED：候选必须是完整枚举的精确前缀，且 expected_candidate_count 大于 max_nodes。

因此，仅修改候选列表、candidate_count 或重新计算 manifest hash，不能把缺失候选伪装成 COMPLETE。P(S) 的“存在/完备/最小”仍只相对于该冻结有限 grammar、schema、constants、universe、scope 和 precision 成立。

## 2. EvidenceGraph 到 truth table 的显式投影

`ps_evidence.py` 提供 `PSEvidenceBinding`、`build_ps_evidence_bindings` 和 `derive_ps_truth_table`。

当前字段绑定约定：
- 字段存在性 claim：`predicate_ref = "exists:<field>"`，`object_ref = "true"`。
- 字段值 claim：`predicate_ref = <field>`，`object_ref = <canonical JSON value>`。
- claim 必须绑定同一 object_ref、scope_id 和 semantic_version。
- 目标框架还必须提供 frame claim：`subject_ref=target_structure_ref`、`predicate_ref=identity_contract_ref`、`object_ref=canonical_json({"universe": universe, "target": target})`；其 EvidenceGraph 评估必须为 TRUE，frame evidence refs 并入证书引用。
- 每个 claim 的支持/反驳状态由 EvidenceGraph 独立评估；只有有效签名且当前未过期的证据进入 supporting/refuting refs。
- 缺失 claim 不等于 FALSE，返回 UNKNOWN；显式反驳才可返回 FALSE；冲突保持 CONFLICT；NE 对四值执行保守否定映射。

投影为每个 CandidateAtom × universe object 生成 FourValue truth table，并汇总实际使用的 evidence_refs 与 snapshot digest。当前实现不做关键词推断，也不把 absence 自动解释为 closed-world false。

## 3. Trust admission

`verify_ps_trust_admission` 在接纳前执行：
1. 验证 CandidateGeneration 与完整有限 grammar manifest；
2. 要求 certificate status 为 `CERTIFIED_MINIMUM_WITHIN_FROZEN_FINITE_LANGUAGE`；
3. 从 manifest schema 和 EvidenceGraph 重新构造 canonical bindings，拒绝调用方自选/篡改 binding；
4. 重新投影 truth table，并要求其与调用方输入及 certificate 完全一致；
5. 检查证书引用的 evidence refs 均存在、属于当前 scope、签名有效且未过期；
6. 检查 target_structure_ref、identity_contract_ref、scope、semantic version、certificate digest、evidence snapshot ref/digest、checker_ref、issuer_ref 与签名回执完全绑定；
7. 独立调用 `check_ps_certificate` 重算有限语言最小性与证书属性。

该入口不接纳 incomplete generation，也不把有限语言结论外推成全局开放域结论。

## 4. 明确未完成的信任工作

- 当前 HMAC verifier 只是参考/测试实现；生产必须使用 KMS/HSM/PKI signer/verifier、权限隔离、密钥轮换与吊销。
- trust receipt 中的 checker_ref 是签名绑定，不代表真实独立 checker 服务已部署；truth-table 与外部语义事实的独立核验仍需真实 checker executor。
- target/universe 的精确有限框架已由签名 frame claim 绑定；尚未实现逐对象 membership edge 的独立关系图证明，且 frame claim 的外部语义来源仍依赖受信任 checker/issuer。
- 当前 grammar 仅有 EXISTS/EQ/NE 原子；尚未覆盖关系原子、结构约束组合、完整结构运算代数或任意逻辑公式。
- 当前 EvidenceGraph 的字段投影是显式 claim adapter，不等于自动还原任意外部数据源的语义结构。

下一步应增加 universe/target membership claim、关系原子与关系约束投影，再把独立 checker 接到生产 PKI 信任链。
