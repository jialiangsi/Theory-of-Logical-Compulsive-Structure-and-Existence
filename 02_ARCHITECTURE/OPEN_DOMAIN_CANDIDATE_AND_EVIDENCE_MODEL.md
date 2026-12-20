# 开放域候选接纳与证据谱系模型（NGM 参考实现）

## 1. 信任边界

模型、检索、解析器和外部适配器产生的结构/关系/操作候选一律是 PROPOSED_UNVERIFIED。候选不能凭自带 status、模型置信度或重复生成次数升级为事实、规则或授权。

候选要先通过格式/类型/范围检查，再由统一元逻辑和领域规则检查，最后结合有来源谱系的证据状态进行范围内判定。VALIDATED_WITHIN_SCOPE 仅表示在明确 scope 和当前证据快照下通过，不表示全局真理或开放域完备。

## 2. 证据图

ClaimRecord 绑定 subject、predicate、object、scope 和语义版本。EvidenceRecord 绑定 claim、支持/反驳极性、source_ref、source_family、scope、观测时间、有效期、载荷摘要、来源验证状态和溯源引用。

EvidenceGraph:
- 验证 scope、来源验证状态、载荷摘要和时间有效性；
- 排除未验证、撤销、过期、未来时间、损坏或跨 scope 的证据；
- 按 source_family 去重镜像/转载，避免重复网页被误算为独立来源；
- 分别保留支持和反驳，输出 TRUE/FALSE/UNKNOWN/CONFLICT；
- 不把 payload hash 当作来源真实性证明；真实性由连接器/签名/可信来源验证器提供。

## 3. 四值证据与结构判定

T/F/U/C 是证据层状态。对象层逻辑成立/不成立仍须绑定固定定义、范围、语义和证明条件。UNKNOWN/CONFLICT 不等于对象具有某种“第三种身份”，也不能被压成 FALSE 或 TRUE。

## 4. 候选状态机

PROPOSED_UNVERIFIED → WELL_FORMED → VALIDATED_WITHIN_SCOPE

旁路状态：
- UNRESOLVED：缺少形式或证据条件；
- EVIDENCE_CONFLICT：支持与反驳并存；
- REJECTED：形式失败或证据反驳。

新增证据可以使 VALIDATED_WITHIN_SCOPE 重新进入 UNRESOLVED/EVIDENCE_CONFLICT；冲突解除后可以重新评估。REJECTED 不会因新证据自动复活，必须有显式重新登记/复核流程。

## 5. 当前实现边界

src/lcse_nextgen/evidence.py 与 candidates.py 是内存态参考模型，没有持久化、签名验证器、可信时间服务、证据撤销总线、隐私访问控制或生产级来源信誉体系。生产实现必须把来源验证委托给可信连接器/PKI，并将每次评估绑定不可变证据快照、规则版本和审计记录。
