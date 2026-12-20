# DEV-0.17 基线独立复核记录

日期：2026-12-21
对象：用户资料库中的 `LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0.zip`
归档 SHA-256：`ed9a3dee59c8cb40c2f24c74d8f6786f1def3b236af067ea0deac9e0b436c60a`
环境：Python 3.13.5；Linux 隔离运行环境。

## 已实际复核

| 检查项 | 结果 | 边界 |
|---|---|---|
| V5 完整 pytest | 186 passed, 1 skipped | 只覆盖归档测试集 |
| V4.1.0 frozen regression | 59 项测试通过，退出码 0 | 仅归档内冻结回归 |
| V41 Adapter Golden | 6 passed | 适配器黄金测试 |
| ORM inventory | 13 tables / 102 columns；无结构漂移 | 不代表业务语义映射批准 |
| Synthetic fixtures | 2 tenants × 9 object families；确定性复核通过 | 合成数据 |
| G3 baseline scope | 13 tables / 102 fields lossless opaque transport | 102 字段均 OPAQUE_UNMAPPED；无领域 owner signoff |
| Mapping ledger | 102 rows 与源字段结构对账通过 | freeze_ready=false；owner approval、最终路径等仍缺 |
| DEV-0.15 / 0.16 / 0.17 replay | 各 8/8 exact | 离线合成回放，不是 Shadow/Canary |
| V4.1.0 release archive | SHA-256 与冻结值一致 | 88 ZIP entries / 87 manifest files |
| compileall | 通过 | 语法/字节码编译，不是运行时安全证明 |
| E2E demo | VERIFIED_COMMITTED_SIMULATED；Outbox DELIVERED；Provider readback version 2 | SYNTHETIC_TEST_ONLY；Fake Provider |

## 未通过生产准入或未能实测的边界

- 当前环境没有 PostgreSQL、initdb、pg_ctl、psql、Docker 或 Podman；PostgreSQL RLS / readonly-A/B / negative-write 引擎行为未实证。
- G3 仅证明无损不透明搬运，不代表 102 个字段的业务语义映射已经确认；所有 102 行 review 仍 OPEN / owner PENDING。
- G7 只有冻结离线回放；Shadow/Canary 未准入。
- 未接入真实 Provider、生产 KMS/PKI、真实外部副作用和多主机分布式故障环境。
- 生产部署、DR、容量/性能、安全渗透和运维验收尚未完成。
- `scripts/verify_dev17_release.py` 整体串行复核在本次运行窗口内超时；其组成检查已分别执行并记录如上，不能将该总控脚本标为 PASS。

## 结论

DEV-0.17 是可复现的合成基线候选，不是生产 GA。其已有 SQLite / Fake Provider / fencing / idempotency / readback / Saga / Outbox 设计与测试值得继承，但不得把它们外推为 PostgreSQL、多主机或真实 Provider 的经验性证明。NGM 应保留旧基线只读，并以独立语义内核、明确协议边界和可替换持久化/Provider 适配器逐步集成。
