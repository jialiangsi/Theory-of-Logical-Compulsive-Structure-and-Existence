# 原始资料哈希与取得记录

| ID | 文件 | SHA-256 | 字节数 | 备注 |
|---|---|---|---:|---|
| SRC-001 | 《爱与存在——逻辑迫使性结构存在论 》V1.0.pdf | `4af04ff6765d027ee069b873b492168e10f767622ee96a07190c36817c42a5a4` | 14,186,596 | Library 原始 PDF；未改写 |
| SRC-002 | LCSE_Middleware_V5.0_GA_BASELINE_CANDIDATE_DEV_0.17.0.zip | `ed9a3dee59c8cb40c2f24c74d8f6786f1def3b236af067ea0deac9e0b436c60a` | 18,362,924 | Library 原始 ZIP；277 条目；归档完整性通过 |
| SRC-010 | “逻辑结构运算体系”的核心本质解构——修订整合版.pdf（SRC-002 内嵌） | `30f9802ae46b87e30abb5a1cc9af0831c512a129725016802af6ac262ac76e9f` | 979,933 | 从 DEV-0.17 ZIP vendor/reference_sources 提取；原件未改写 |
| SRC-011 | LCSE 逻辑迫使性 AI 中间件流程机制与工程实现设计V2.0.pdf（SRC-002 内嵌） | `7abadc458f0aaac7e8dd72006e972fed6aa7faeac9cda601d62b9e94aeb47b73` | 946,130 | 从 DEV-0.17 ZIP vendor/reference_sources 提取；原件未改写 |

说明：
- 哈希用于识别本次取得的原始文件，不代表文件内容正确。
- 原始二进制资料目前保留在 ChatGPT Library；本仓库先登记其来源、哈希和审计结果，不把原始 PDF/ZIP 作为文本文件伪装提交。
- 后续如需将大型原始附件纳入 Git 版本控制，应先评估 Git LFS、仓库体积、许可和可访问性，再决定；不在未评估时直接提交大型二进制。
