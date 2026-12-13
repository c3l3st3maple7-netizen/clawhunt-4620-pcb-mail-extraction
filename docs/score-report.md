# 测试集评分结果（pcb-mail）

复现：`python3 scripts/score_testset.py --fixtures tests/fixtures --md docs/score-report.md`。

- 线程 13 个 · 邮件 67 封 · 英文占比 86.6%（验收第 2 条：≥50 封、英文 ≥70%）
- 人工标注 72 条 / 输出 72 条（确定 69、需复核 3、占比 4.2%）
- **漏掉的标注条目 0 条 · 标确定却错了 0 条** · 误提 0 条 · 状态不一致 0 条

| 线程 | 邮件 | 标注 | 输出 | 漏检 | 错检 | 误提 | 需复核占比 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| t01-thickness-change | 5 | 8 | 8 | 0 | 0 | 0 | 0% |
| t02-fullwidth-zh | 5 | 9 | 9 | 0 | 0 | 0 | 11% |
| t03-table-body | 5 | 9 | 9 | 0 | 0 | 0 | 0% |
| t04-multi-change | 6 | 3 | 3 | 0 | 0 | 0 | 33% |
| t05-html-only | 5 | 5 | 5 | 0 | 0 | 0 | 0% |
| t06-latin1-qp | 5 | 5 | 5 | 0 | 0 | 0 | 0% |
| t07-same-mail-conflict | 5 | 6 | 6 | 0 | 0 | 0 | 17% |
| t08-plain-text | 5 | 4 | 4 | 0 | 0 | 0 | 0% |
| t09-commercial-only | 5 | 0 | 0 | 0 | 0 | 0 | 0% |
| t10-msg-and-broken | 5 | 3 | 3 | 0 | 0 | 0 | 0% |
| t11-large-mail | 4 | 3 | 3 | 0 | 0 | 0 | 0% |
| t12-unit-variants | 6 | 6 | 6 | 0 | 0 | 0 | 0% |
| t13-zh-en-mixed | 6 | 11 | 11 | 0 | 0 | 0 | 0% |
