# pcb-mail — 客户邮件生产要求提取（#4620）

从一个客户邮件线程（`.eml` / `.msg` / 纯文本）里把对生产有约束的要求逐条抽出来：板厚、铜厚、层数、表面处理、阻焊/字符颜色、阻抗、公差、验收标准、板材、过孔处理、电气测试。每一行都带原句摘录、出处（第几封、第几段、字符位置）、状态，以及变更记录和覆盖关系。

纯标准库、离线运行、不需要 GPU、不需要模型密钥、不需要邮箱账号。

```sh
python -m pip install -e .
pcb-mail --input mails/ --out out.json
# 或者不安装：python -m pcb_mail.cli --input mails/ --out out.json
```

- `--input`：一个 `.eml/.msg/.txt/.md` 文件，或者一个装着同一线程多封邮件的文件夹（按 Date 头排序）。
- `--out`：输出 JSON 路径；`--stdout` 直接打印。
- `--batch`：把 `--input` 下每个子文件夹当作一个线程。
- `--strict`：输出不符合内置 JSON 约定时退出码 4。
- `--version`。

## 输入支持

| 情况 | 处理 |
| --- | --- |
| `.eml` | 多部分、HTML-only、quoted-printable、base64、任意 charset（声明错误时按 utf-8 → gb18030 → big5 → cp1252 → latin-1 回退） |
| Outlook `.msg` | 自带最小 OLE2(CFB) 读取器，取 Unicode 的 Subject/Body/Sender/SubmitTime 属性流；RTF-only 的邮件会给出 warning |
| 纯文本 `.txt/.md` | 首行 `Date:` 或文件名 `YYYY-MM-DD` 前缀用于排序 |
| 引用历史 | `>`、`On … wrote:`、`-----Original Message-----`、`发件人：`、`在…写道` 之前的内容全部丢弃 |
| 签名 | `Best regards` / `Thanks,` / `此致` 等结束语及其后的短签名行丢弃；签名之后若还有新要求段落则保留 |
| 表格正文 | 用两个以上空格或 Tab 对齐的行按行切成段落，段落号可直接对上表格行 |
| 坏文件 | 记入 `warnings`，线程里其余邮件照常处理，绝不静默清空 |
| 重复邮件 | 同主题＋同日期＋同正文的重复副本只保留一封并记 warning |

## 输出约定

```json
{
 "thread": "t01-thickness-change",
 "mails": [{"file": "01-2026-11-02.eml", "subject": "…", "date": "…", "mail_number": 1, "paragraphs": 3}],
 "requirements": [
  {
   "item": "board_thickness", "label": "板厚",
   "value": "2 mm", "status": "confirmed",
   "quote": "We need the board thickness at 2.0 mm now, changed from 1.60 mm …",
   "source": {"file": "03-2026-11-06.eml", "mail_number": 3, "paragraph": 1, "char_start": 20, "char_end": 26},
   "overrides": [],
   "change_log": [{"from": "1.6 mm", "to": "2 mm", "from_source": {…}, "to_source": {…},
                   "quote": "…changed from 1.60 mm…", "explicit": true}],
   "pending": "", "note": "",
   "all_statements": [{"value": "1.6 mm", "status": "confirmed", "quote": "…", "source": {…}}]
  }
 ],
 "skipped_commercial": [{"file": "05-2026-11-10.eml", "paragraph": 1, "quote": "…", "reason": "…"}],
 "stats": {"mails": 5, "requirements": 8, "confirmed": 8, "needs_review": 0, "english_share": 1.0, …},
 "warnings": []
}
```

- `value` 是规范化的取值（单位统一、`2.0 → 2`、`+/- → ±`、`µm/μm → um`、`沉金 → ENIG`），`quote` 是客户原句，两者一起看就能核对。
- `status`：`confirmed`（确定）或 `needs_review`（需人工复核，`pending` 指出原文）。
- 完整字段定义见 `docs/schema.json`、判定规则见 `docs/rules.md`。

## 验收标准 1:1

| # | 验收标准 | 实现 / 证据 |
| --- | --- | --- |
| 1 | 可运行的工具、源码、安装和运行说明 | `pip install -e .` + `pcb-mail`；`scripts/test.sh`；本文档；CI 全步骤 success |
| 2 | ≥50 封邮件的测试集，多轮、带引用和签名，英文 ≥70%，附人工标注 | `tests/fixtures/` 13 个线程 67 封（英文 86.6%），每线程 `labels.json` 人工标注；生成脚本 `scripts/make_testset.py` 随源码提交 |
| 3 | 漏掉的标注条数 0；标「确定」却错的 0；如实报告需复核占比与误提条数 | `docs/score-report.md`：漏检 0 / 错检 0 / 需复核 4.2%（3/72）/ 误提 0；每条都可追溯 |
| 4 | 后文改前文的输出最后有效值并保留变更记录 | `change_log`（from/to/两个出处/原句/explicit），多轮三改的用例见 `t04-multi-change` |
| 5 | 「以本邮件为准」等覆盖关系写进 `overrides` | `overrides[{supersedes, quote, source}]`，`t01`（忽略图纸）、`t02`（以本邮件为准＋图纸作废）覆盖 |
| 6 | 输出符合 JSON 约定，每条带原句摘录和出处（第几封、第几段） | `source.mail_number`、`source.paragraph`、`source.char_start/char_end`；`tests/test_cli.py` 做规范校验 |
| 7 | 用另外的邮件抽查同样按第 3 条验收 | 规则按「项目名 + 取值形状」匹配而非逐句模板；13 个线程覆盖英文/中文/全角/英寸/密耳/盎司分数/HTML/QP/`.msg`/大邮件等；换资料时把标注放进 `labels.json` 用同一脚本评分 |

## 实测数字（`python3 scripts/score_testset.py --fixtures tests/fixtures`）

| 指标 | 值 |
| --- | --- |
| 线程 / 邮件 | 13 / 67（英文 86.6%） |
| 人工标注条目 / 输出条目 | 72 / 72 |
| 漏掉的标注条目 | **0** |
| 标「确定」却提取错 | **0** |
| 需人工复核占比 | **4.2%**（3 / 72，`pending` 指明原文） |
| 把非要求误当成要求 | **0** |
| 状态不一致 / 变更记录不足 / 覆盖关系缺失 | 0 / 0 / 0 |

需要复核的 3 条都是「客户自己还没定」的情况：按图纸（`t02`、`t04`）和同一封邮件里我方没有依据判断谁优先的铜厚（`t07`）。工具不替客户决定，只标出来。

## 设计与边界

- 每个要求项 = 「项目名正则 + 取值形状正则 + 取值规范化」，在句子内先找项目名，再在前后窗口里找取值；因此「板厚在一大段叙述里、离项目名很远」也能抽到。
- 同一句里列举多个取值（`1 oz outer, 0.5 oz inner`）会各记一条，同一封邮件里两个不同取值且没有变更措辞 → `needs_review`，不猜。
- 明确写了「from A to B」「改为」「changed to」按 B 记并写 `change_log`。
- 商业内容（单价、数量、交期、付款、发票）不提取；整段只有商业内容时进 `skipped_commercial` 并给原因。
- 不解析附件、不做邮件与图纸之间的归并（这是第 1、2、4 张单的范围）。
- 值只写数字没有项目名时（`Correction: 1.6 mm`），若上一句正好只提到一个项目就归属给它，并标 `needs_review`。
- 邮件主题行不参与提取；RTF-only 的 `.msg` 需要先导出为 `.eml`。
- 完整清单见 `docs/design.md`「已知边界」。

## 数据处理与安全

- 只用标准库，运行时不联网（`tests/test_privacy.py` 断网跑一遍）；不上传任何内容，不读环境变量，不写缓存。
- 测试集里的发件人、公司、电话全部是 `example.com` 等保留域名下的虚构数据。
- 输出里没有任何绝对路径，可以原样入库。

## 目录

```
pcb_mail/          提取器（loader / normalize / lexicon / extract / msg / schema / cli）
tests/             62 项测试 + 13 个线程的标注测试集
scripts/           test.sh、score_testset.py、make_testset.py、msgfile.py（.msg 测试夹具写入器）
docs/              rules.md（判定规则）、annotation.md（标注规范）、design.md、reproduce.md、
                   schema.json、score-report.md、test-results.txt
.github/workflows/ CI（Python 3.11 / 3.12 矩阵）
```

许可：MIT（见 `LICENSE`）。
