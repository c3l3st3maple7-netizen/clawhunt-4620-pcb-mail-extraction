# 复现（pcb-4620）

三层复现：不联网、不依赖邮件服务器、不依赖任何模型密钥。

## 0. 环境

- Python 3.11 或 3.12（CI 两个版本都跑）
- 运行时只用标准库（`email`、`re`、`html`、`struct`、`json`、`dataclasses`）
- 开发工具：`ruff`、`mypy`、`pytest`（见 `requirements-dev.txt`）
- 不需要数据库、GPU、外部 API、邮箱账号

## 1. 安装

```sh
python -m pip install -e .
python -m pip install -r requirements-dev.txt
pcb-mail --version           # pcb-mail 2.0.0 (pcb-mail/2)
```

不安装也能跑：`python -m pcb_mail.cli …`。

## 2. 门禁（一条命令）

```sh
sh scripts/test.sh
```

内部依次执行：

```sh
python3 -m ruff check .
python3 -m mypy
python3 -m pytest -q
python3 scripts/score_testset.py --fixtures tests/fixtures --md docs/score-report.md
python3 -m pcb_mail.cli --input tests/fixtures/t01-thickness-change --out /tmp/pcb-mail-sample.json
```

期望：`ruff 0`、`mypy 0`、`62 passed`、评分退出码 0、`/tmp/pcb-mail-sample.json` 有 8 条要求。

## 3. 离线样例（不联网）

```sh
python3 scripts/make_testset.py                 # 重新生成 13 线程 67 封测试集（含 .msg 夹具）
python3 scripts/score_testset.py --fixtures tests/fixtures --md docs/score-report.md
python3 -m pcb_mail.cli --input tests/fixtures/t04-multi-change --out /tmp/multi.json
python3 -m pcb_mail.cli --input tests/fixtures --batch --out /tmp/all.json
```

期望评分：`missing: 0`、`wrong_confirmed: 0`、`false_positives: 0`、
`needs_review_ratio: 0.042`、`mails: 67`、`english_share: 0.866`。

## 4. 真实邮件路径

把客户的 `.eml`（或导出的 `.txt`、Outlook `.msg`）放进一个目录，一条命令输出 JSON：

```sh
pcb-mail --input ~/mail/PO-8841/ --out po-8841.json
```

- 线程顺序按 Date 头；纯文本用首行 `Date:` 或文件名 `YYYY-MM-DD` 前缀。
- 解析不了的单个文件写进 `warnings`，不影响其它邮件。
- 文件编码按 `Content-Type` 的 charset 解码，失败时按回退链尝试。

## 5. 换一份资料抽查（验收第 7 条）

```sh
mkdir -p /tmp/spot/t14
cp *.eml /tmp/spot/t14/
# 按 docs/annotation.md 写 /tmp/spot/t14/labels.json
python3 scripts/score_testset.py --fixtures /tmp/spot/t14
```

评分脚本输出同样 5 个数（漏检、错检、状态不一致、变更不足、误提），任一非 0 以非 0 退出。
