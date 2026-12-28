# DECISIONS — gpt-oss-120b 子目录索引

主决策仍写在上级 `../DECISIONS.md`（D0–D9）。

本路线额外记录：

- 2026-12-29：在 box 新建 worktree，不改另外三个 checkout。
- 2026-12-29：决策文件从 cdf919c **复制**，不 merge 整支 benchmark，以保留 baseline 独有提交 74159ce/b17faf8 与 benchmark 的 cdf919c 并行历史。
- 2026-12-29：无合适 GPU/磁盘余量时不下载 120B 权重。
