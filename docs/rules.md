# 要求项清单与判定规则（pcb-mail v2）

本文件是交付物的一部分：工程部据此知道工具认哪些要求、怎么写值、什么时候标 `needs_review`。

## 1. 要求项目录（12 项）

| key | 中文 | 触发词（英文/中文） | 取值形状 | 规范写法 |
| --- | --- | --- | --- | --- |
| `board_thickness` | 板厚 | board thickness, thickness, 板厚, 厚度 | 数值 + mm/mil/um/in/"/毫米/微米 | `1.6 mm`、`62 mil`、`0.062 "` |
| `copper_weight` | 铜厚 | copper weight/thickness/foil, 铜厚, 铜箔, 外层铜 | 数值或分数 + oz/um/mil/微米 | `1 oz`、`1/2 oz`、`35 um` |
| `layer_count` | 层数 | layer count, N layers, 4-layer, 层数, 4层 | 1~2 位整数或 one…sixteen | `6` |
| `surface_finish` | 表面处理 | surface finish/plating, 表面处理, 焊盘处理 | ENIG/HASL/HASL-LF/OSP/沉金/沉银/沉锡/硬金/ENEPIG | `ENIG`、`HASL-LF` |
| `solder_mask_color` | 阻焊颜色 | solder mask (color), 阻焊(颜色), 绿油, 防焊 | 颜色词 | `green`、`matte black` |
| `legend_color` | 字符颜色 | legend, silkscreen, 字符(颜色) | 颜色词 | `white` |
| `impedance` | 阻抗 | impedance, 阻抗 | 20~999 + ohm/Ω/欧 + 可选 ±x% | `50 ohm ±10%` |
| `tolerance` | 公差 | tolerance, 公差 | ± 数值 + mm/mil/um/% | `±0.1 mm` |
| `acceptance_standard` | 验收标准 | acceptance (standard), 验收标准, IPC | IPC-A-600/IPC-6012/UL 94/ISO/GB-T + Class | `IPC-A-600 Class 2` |
| `base_material` | 板材 | material, laminate, 板材, 基材 | FR-4/S1000-2M/IT-180A/Rogers/BT/铝基板/聚酰亚胺 + 可选 Tg | `FR-4 Tg170` |
| `via_plug` | 过孔处理 | via plug/fill/tenting, 过孔, 塞孔, 盖油 | plugged/filled/tented/resin filled/塞孔/盖油/不塞孔 | `plugged and tented`、`resin filled` |
| `electrical_test` | 电气测试 | electrical test, e-test, flying probe, 飞针, 测试架 | 100%/flying probe/fixture/netlist | `100% flying probe` |

值的规范化（`quote` 永远是客户原句，这里只是把 `value` 统一，便于比对）：

- 数字：`2.0 → 2`、`1.60 → 1.6`、`1,6 → 1.6`（欧洲小数逗号）；分数 `1/2` 原样保留。
- 单位：`MM → mm`、`mils → mil`、`µm/μm/微米 → um`、`毫米 → mm`、`英寸 → in`。
- 公差：`+/-`、`+-`、`± 0,1` 统一为 `±0.1 mm`；紧跟在尺寸值后的公差并入该值（`1.6 mm ±10%`）。
- 表面处理：`沉金/化学镍金/immersion gold → ENIG`，`无铅喷锡 → HASL-LF`，`喷锡 → HASL`，`沉银 → immersion silver`，`硬金/镀金 → hard gold`。
- 颜色：`哑光黑/哑黑 → matte black`，`绿/绿色 → green`，其余同理。
- 板材：`FR4 → FR-4`，`S1000-2 → S1000-2M`，紧邻的 Tg 并入（`FR-4 Tg170`）。

## 2. 什么算一条要求

1. 句子里必须同时有「要求项名称」和「取值形状」；只提到 thickness 不产生条目（`We discussed the thickness last time` → 无条目）。
2. 项目名与取值可以在同一句的任意位置，中间允许长叙述（`The finished board thickness after lamination and pressing must be 1.60 mm`）。
3. 一句里列举多个取值（`1 oz outer, 0.5 oz inner`）各记一条；只接受由连接词/逗号引出的后续取值，且遇到另一个项目名就停，避免把「字符颜色」的值算进「阻焊颜色」。
4. 商业内容（单价、数量、MOQ、交期、付款、发票、运费、报价）不提取；整段只有商业内容时写入 `skipped_commercial` 并给原因。
5. 值写在项目名之前（`4 layers`、`HASL-LF surface finish`）也认。

## 3. 多轮往来

1. 邮件按 Date 头排序（无 Date 时按文件名里的 `YYYY-MM-DD`），段落保留 1 起编号。
2. 引用历史（`>`、`On … wrote:`、`-----Original Message-----`、`发件人：`）与签名块在解析前剥掉，不算新说法；签名之后若还有新要求段落，照样保留。
3. 同一项目取最后一封的具体值为有效值；与之前不同就写 `change_log`（`from`/`to`/各自出处/原句/`explicit` 是否带变更措辞）。
4. 最后一封写 TBD / 待定 / 按图纸：保留上一个具体值，状态 `needs_review`，`pending` 放该句原句；没有更早的具体值时 `value` 为 `TBD`。
5. 同一封邮件里出现两个不同取值、且没有「改为/changed to/from A to B」这类措辞：`needs_review`，`note` 写明两个值和出处，不替客户决定。
6. 只有取值没有项目名的短句（`Correction: 1.6 mm`）：若上一句恰好只涉及一个项目，归属给它并标 `needs_review`（归属是推断，交人工确认）。

## 4. 覆盖与重述

1. 「per this email」「this email supersedes…」「以本邮件为准」「忽略之前的邮件」等写法 → `overrides[{supersedes: "earlier mails", quote, source}]`。
2. 「ignore the drawing」「drawing is void」「图纸作废」「不按图纸」等写法 → `overrides[{supersedes: "drawing", quote, source}]`；同一段里即使写在下一句，也会记到该段的要求上。
3. `overrides.quote` 保留客户说这句话的原句，`source` 指出第几封第几段。
4. 没有写明依据的不同说法：保留最后一条并记录 `change_log`，交工程部核对；工具不替客户决定以谁为准。

## 5. 状态

- `confirmed`：值与单位完整、无模糊表述、没有同封邮件内的冲突。
- `needs_review`：值为 TBD/待定/按图纸；句子带 maybe / about / if possible / 约 / 尽量；同一封邮件内两个不同取值且无变更措辞；取值只靠上一句推断。

## 6. 输出

```json
{"thread": "...", "mails": [...], "requirements": [...], "skipped_commercial": [...],
 "stats": {...}, "warnings": [...]}
```

每条 requirement：`item`、`label`、`value`、`status`、`quote`、`source{file, mail_number, paragraph, char_start, char_end}`、`overrides[]`、`change_log[]`、`pending`、`note`、`all_statements[]`。

`all_statements` 保留该项目的每一次出现（值、状态、原句、出处），便于人工复核「最后有效值」是怎么来的。

## 7. 复现与自检

```sh
sh scripts/test.sh                                             # ruff + mypy + pytest + 评分 + 冒烟
python3 -m pcb_mail.cli --input tests/fixtures/t04-multi-change --out /tmp/out.json
python3 scripts/score_testset.py --fixtures tests/fixtures      # 漏检 0 / 错检 0 / 误提 0
```
