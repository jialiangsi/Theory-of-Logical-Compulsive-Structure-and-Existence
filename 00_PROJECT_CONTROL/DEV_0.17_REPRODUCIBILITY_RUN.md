# DEV-0.17 独立复跑记录（M0）

执行日期：2026-12-21（本会话执行环境）
原件：`LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0.zip`
SHA-256：`ed9a3dee59c8cb40c2f24c74d8f6786f1def3b236af067ea0deac9e0b436c60a`

## 环境

- Python：3.13.5
- pytest：9.0.2
- 执行目录：解压后的 `LCSE_V5_Engineering_DEV_0.17`
- 命令：`python scripts/verify_dev17_release.py`

## 结果

- 总体：PASS
- 检查项：14
- 失败：0
- V5 full suite：186 passed / 1 skipped
- V4.1.0 frozen source regression：59 passed
- V41 Adapter Golden：6 passed
- 其余检查通过：ORM 13 tables / 102 fields、synthetic fixture reproducibility、mapping ledger structural audit、G3 opaque scope、G0-G7 release evidence、DEV-0.15/0.16/0.17 replay、V4 archive hash、compileall、synthetic E2E workflow。

## 解释边界

这次复跑证明该归档在本次环境下，其自带验收脚本报告的 14 项检查均通过。它不自动证明：
- PostgreSQL RLS、readonly 角色与负向写入已在真实数据库引擎上实测；
- G3 的 102 个字段已有领域语义映射或 Owner 签署；
- 形式化能力超出声明的有限冻结域；
- Fake Provider 等价于真实外部 Provider；
- 多主机/真实分布式部署的原子性与 fencing 已得到验证；
- Shadow/Canary 已获准入；
- Production GA 已完成。

归档自身 README、VERSION、TEST_RESULTS 和 BUILD_STATUS 均明确声明：`V5.0-GA-BASELINE-CANDIDATE`，`simulated_ga=false`，`production_ga=false`。其中 `/ready` 在 SQLite-only 环境返回 503 是刻意保留的 PostgreSQL readiness 依赖，并非本次验收失败。

## 后续审计

接下来应从“脚本通过”进入源码语义审查：独立 checker 是否真正独立、证明/证据引用是否可伪造、SIR/RuleProtocol 约束覆盖、Permit 生命周期、租户隔离、事务边界、重试与崩溃恢复、fencing 在外部 Provider 的保证方式、Outbox 投递语义及错误路径回滚。
