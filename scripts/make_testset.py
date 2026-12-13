"""Write the labelled test set that ships with the extractor.

Every thread is a hand-written customer conversation - not a re-print of the
extractor's own patterns - so the score in ``docs/score-report.md`` measures
generality rather than self-consistency.  The mails deliberately mix:

* narrative requirements with the value far from the item name;
* multi-round threads with quoted history, ``-----Original Message-----``
  blocks and signatures;
* later mails that change an earlier value, and mails that leave a value open
  (TBD / 待定 / as per drawing);
* an explicit override ("per this email", "ignore the drawing", 图纸作废);
* commercial paragraphs that must not become requirements;
* full-width Chinese text, the micro sign, ``+/-``, inches, mils, fractions,
  HTML-only bodies, ISO-8859-1 quoted-printable, ``.msg``, plain-text exports,
  a broken file and one very large mail.

``labels.json`` in each folder is the human annotation: the items a careful
engineer would list, the final value in force, and the status.

    python3 scripts/make_testset.py
"""

from __future__ import annotations

import json
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

from msgfile import build_msg

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / "tests" / "fixtures"


def mail(
    file: str,
    date: str,
    sender: str,
    subject: str,
    body: str,
    kind: str = "plain",
    charset: str = "utf-8",
) -> dict[str, str]:
    return {
        "file": file,
        "date": date,
        "sender": sender,
        "subject": subject,
        "body": body,
        "kind": kind,
        "charset": charset,
    }


CARTER = "John Carter <john.carter@example-buyer.com>"
WATTS = "Emily Watts <emily.watts@example-buyer.com>"
ORTIZ = "Daniel Ortiz <daniel.ortiz@example-buyer.com>"
TANAKA = "Aiko Tanaka <aiko.tanaka@example-buyer.com>"
BIANCHI = "Marco Bianchi <marco.bianchi@example-buyer.com>"
NAIR = "Priya Nair <priya.nair@example-buyer.com>"
LEE = "Grace Lee <grace.lee@example-buyer.com>"
REED = "Tom Reed <tom.reed@example-buyer.com>"
MEYER = "Lucas Meyer <lucas.meyer@example-buyer.com>"
KIM = "Sarah Kim <sarah.kim@example-buyer.com>"
ROSSI = "Elena Rossi <elena.rossi@example-fab.com>"
ZHAO = "赵敏 <zhao.min@example-buyer.com>"
WANG = "王倩 <wang.qian@example-buyer.com>"

LARGE_MAIL_BOILERPLATE = [
    f"Section {index}. The supplier shall keep the general terms of this agreement, including packing, "
    "labelling, traceability and document retention, on file for every lot shipped under this order."
    for index in range(1, 301)
]

THREADS: list[dict[str, Any]] = [
    {
        "name": "t01-thickness-change",
        "notes": "Narrative sentences, a later change with 'changed from', a drawing override, motor-wording commercial tail.",
        "mails": [
            mail(
                "01-2026-11-02.eml",
                "Mon, 2 Nov 2026 09:12:00 +0000",
                CARTER,
                "PO-8841 LED driver board - build requirements",
                """Hi team,

Thanks for the call this morning. Please find the build requirements for PO-8841 below.

The finished board thickness after lamination and pressing must be 1.60 mm, and the outline stays as sent. We want this order built on FR-4 with Tg 170 laminate, same as the previous two lots.

Stack-up is 6 layers. Copper is 1 oz on the outer layers.

Unit price 2.40 USD per piece for 500 pcs, lead time 15 working days after PO confirmation.

Best regards,
John Carter
Procurement, Example Buyer Ltd.
+1 408 555 0142
""",
            ),
            mail(
                "02-2026-11-04.eml",
                "Wed, 4 Nov 2026 10:02:00 +0000",
                CARTER,
                "Re: PO-8841 LED driver board - build requirements",
                """John,

Following up on the stack-up question from our call: 6 layers with 1 oz copper on all layers, and the overall thickness stays at 1.6 mm.

Please confirm you can hold the 1.6 mm with the press we discussed.

Thanks,
John Carter
Procurement, Example Buyer Ltd.
""",
            ),
            mail(
                "03-2026-11-06.eml",
                "Fri, 6 Nov 2026 08:40:00 +0000",
                CARTER,
                "Re: PO-8841 - thickness change",
                """Team,

We need the board thickness at 2.0 mm now, changed from 1.60 mm - the enclosure changed after the mechanical review. Nothing else on the stack-up moves.

Also please change the surface finish to ENIG with 3-5 microinch gold. Ignore the HASL note on the drawing for this order; per this email.

John
""",
            ),
            mail(
                "04-2026-11-09.eml",
                "Mon, 9 Nov 2026 15:20:00 +0000",
                CARTER,
                "Re: PO-8841 - two more points",
                """Two more points from engineering:

Solder mask should be matte black, and the legend white.

Impedance on the USB pair must be 90 ohm +/- 10%.

John
""",
            ),
            mail(
                "05-2026-11-10.eml",
                "Tue, 10 Nov 2026 11:05:00 +0000",
                CARTER,
                "Re: PO-8841 - pricing for next batch",
                """Please confirm the unit price 2.55 USD and lead time 18 days for the next batch. Our invoice will follow after the delivery date is confirmed.

Thanks,
John
""",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "board_thickness", "value": "2 mm", "status": "confirmed", "changes": 1},
                {"item": "copper_weight", "value": "1 oz", "status": "confirmed"},
                {"item": "layer_count", "value": "6", "status": "confirmed"},
                {"item": "surface_finish", "value": "ENIG", "status": "confirmed", "overrides": 1},
                {"item": "solder_mask_color", "value": "matte black", "status": "confirmed"},
                {"item": "legend_color", "value": "white", "status": "confirmed"},
                {"item": "impedance", "value": "90 ohm ±10%", "status": "confirmed"},
                {"item": "base_material", "value": "FR-4 Tg170", "status": "confirmed"},
            ],
            "not_requirements": ["2.40", "2.55", "15 working days", "18 days", "500 pcs", "invoice"],
        },
    },
    {
        "name": "t02-fullwidth-zh",
        "notes": "Full-width digits and letters, Chinese punctuation, an override sentence, an open tolerance.",
        "mails": [
            mail(
                "01-2026-11-03.eml",
                "Tue, 3 Nov 2026 10:20:00 +0800",
                WANG,
                "询价单 PC-20261103 生产要求",
                """您好，

本单生产要求如下：板厚１.６ｍｍ，层数４层，铜厚１ｏｚ，表面处理：无铅喷锡。

外形公差按图纸，报价另附。

王倩
""",
            ),
            mail(
                "02-2026-11-05.eml",
                "Thu, 5 Nov 2026 09:05:00 +0800",
                WANG,
                "Re: 询价单 PC-20261103 生产要求",
                """补充两点：阻焊颜色改为哑光黑，字符颜色白色。

谢谢
王倩
""",
            ),
            mail(
                "03-2026-11-09.eml",
                "Mon, 9 Nov 2026 14:30:00 +0800",
                WANG,
                "Re: 询价单 PC-20261103 生产要求",
                """验收标准按 IPC-A-600 Class 2 执行；阻抗 50 欧 ±10%。

王倩
""",
            ),
            mail(
                "04-2026-11-11.eml",
                "Wed, 11 Nov 2026 08:15:00 +0800",
                WANG,
                "Re: 询价单 PC-20261103 板厚变更",
                """更正：板厚以本邮件为准，改为２.０ ｍｍ；图纸上标注的 1.6mm 作废。

王倩
""",
            ),
            mail(
                "05-2026-11-12.eml",
                "Thu, 12 Nov 2026 09:40:00 +0800",
                WANG,
                "Re: 询价单 PC-20261103 报价",
                """单价２.５０元，数量５００片，交期１５天，含税。

王倩
""",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "board_thickness", "value": "2 mm", "status": "confirmed", "changes": 1, "overrides": 1},
                {"item": "layer_count", "value": "4", "status": "confirmed"},
                {"item": "copper_weight", "value": "1 oz", "status": "confirmed"},
                {"item": "surface_finish", "value": "HASL-LF", "status": "confirmed"},
                {"item": "solder_mask_color", "value": "matte black", "status": "confirmed"},
                {"item": "legend_color", "value": "white", "status": "confirmed"},
                {"item": "acceptance_standard", "value": "IPC-A-600 Class 2", "status": "confirmed"},
                {"item": "impedance", "value": "50 ohm ±10%", "status": "confirmed"},
                {"item": "tolerance", "value": None, "status": "needs_review"},
            ],
            "not_requirements": ["２.５０", "５００片", "１５天", "报价"],
        },
    },
    {
        "name": "t03-table-body",
        "notes": "Requirement table pasted into the mail body; corrections; via and electrical test wording.",
        "mails": [
            mail(
                "01-2026-11-02.eml",
                "Mon, 2 Nov 2026 08:00:00 +0000",
                WATTS,
                "RFQ 22-1140 sensor board stack-up",
                """Hi,

Here is the requirement list for the new sensor board.

Item            Requirement
Board thickness 1.6 mm
Copper          1 oz
Layers          6
Surface finish  ENIG
Solder mask     blue
Legend          white

Please quote accordingly.
""",
            ),
            mail(
                "02-2026-11-04.eml",
                "Wed, 4 Nov 2026 09:30:00 +0000",
                WATTS,
                "Re: RFQ 22-1140 sensor board stack-up",
                """One correction: the tolerance on the outline is ±0.2 mm, not what the drawing says.

Emily
""",
            ),
            mail(
                "03-2026-11-06.eml",
                "Fri, 6 Nov 2026 11:10:00 +0000",
                WATTS,
                "Re: RFQ 22-1140 test requirements",
                """Electrical test: 100% flying probe, and please send the test netlist before first article.

Emily Watts
Northwind Electronics
""",
            ),
            mail(
                "04-2026-11-09.eml",
                "Mon, 9 Nov 2026 16:45:00 +0000",
                WATTS,
                "Re: RFQ 22-1140 via treatment",
                """Vias should be plugged and tented.

Emily
""",
            ),
            mail(
                "05-2026-11-10.eml",
                "Tue, 10 Nov 2026 10:00:00 +0000",
                WATTS,
                "Re: RFQ 22-1140 pricing",
                """Unit price 3.10 USD for 250 pcs, lead time 12 days. Please confirm.

Emily
""",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "board_thickness", "value": "1.6 mm", "status": "confirmed"},
                {"item": "copper_weight", "value": "1 oz", "status": "confirmed"},
                {"item": "layer_count", "value": "6", "status": "confirmed"},
                {"item": "surface_finish", "value": "ENIG", "status": "confirmed"},
                {"item": "solder_mask_color", "value": "blue", "status": "confirmed"},
                {"item": "legend_color", "value": "white", "status": "confirmed"},
                {"item": "tolerance", "value": "±0.2 mm", "status": "confirmed"},
                {"item": "electrical_test", "value": "100% flying probe", "status": "confirmed"},
                {"item": "via_plug", "value": "plugged and tented", "status": "confirmed"},
            ],
            "not_requirements": ["3.10", "250 pcs", "12 days"],
        },
    },
    {
        "name": "t04-multi-change",
        "notes": "Three values over time with a TBD hold in between; a requirement left open at the end.",
        "mails": [
            mail(
                "01-2026-11-02.eml",
                "Mon, 2 Nov 2026 07:40:00 +0000",
                ORTIZ,
                "PO-5521 power stage prototype",
                """Board thickness 1.0 mm and 4 layers for the first prototype.

Daniel
""",
            ),
            mail(
                "02-2026-11-04.eml",
                "Wed, 4 Nov 2026 07:40:00 +0000",
                ORTIZ,
                "Re: PO-5521 power stage prototype",
                """Hold the thickness: TBD until the housing is measured.

Daniel
""",
            ),
            mail(
                "03-2026-11-06.eml",
                "Fri, 6 Nov 2026 07:40:00 +0000",
                ORTIZ,
                "Re: PO-5521 power stage prototype",
                """Thickness is now 1.2 mm. Please update the stack-up.

Daniel
""",
            ),
            mail(
                "04-2026-11-09.eml",
                "Mon, 9 Nov 2026 07:40:00 +0000",
                ORTIZ,
                "Re: PO-5521 power stage prototype",
                """Correction on the thickness: 1.6 mm for all panels.

Daniel
""",
            ),
            mail(
                "05-2026-11-11.eml",
                "Wed, 11 Nov 2026 07:40:00 +0000",
                ORTIZ,
                "Re: PO-5521 solder mask",
                """Solder mask as per drawing.

Daniel
""",
            ),
            mail(
                "06-2026-11-12.eml",
                "Thu, 12 Nov 2026 07:40:00 +0000",
                ORTIZ,
                "Re: PO-5521 pricing",
                """Unit price 4.20 USD for 100 pcs, lead time 21 days.

Daniel
""",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "board_thickness", "value": "1.6 mm", "status": "confirmed", "changes": 2},
                {"item": "layer_count", "value": "4", "status": "confirmed"},
                {"item": "solder_mask_color", "value": None, "status": "needs_review"},
            ],
            "not_requirements": ["4.20", "100 pcs", "21 days"],
        },
    },
    {
        "name": "t05-html-only",
        "notes": "HTML-only mails with &nbsp; and &amp; entities and a <br> signature block.",
        "mails": [
            mail(
                "01-2026-11-02.eml",
                "Mon, 2 Nov 2026 09:00:00 +0900",
                TANAKA,
                "Sakura sensor rev B",
                """<html><body>
<p>Hi team,</p>
<p>Board thickness&nbsp;1.6&nbsp;mm please. Our R&amp;D confirmed the stack today.</p>
<p>Surface finish: ENIG.</p>
<p>Thanks,<br>Aiko Tanaka<br>Sakura Denshi</p>
</body></html>""",
                kind="html",
            ),
            mail(
                "02-2026-11-03.eml",
                "Tue, 3 Nov 2026 09:00:00 +0900",
                TANAKA,
                "Re: Sakura sensor rev B",
                """Solder mask: green.

Aiko
""",
            ),
            mail(
                "03-2026-11-04.eml",
                "Wed, 4 Nov 2026 09:00:00 +0900",
                TANAKA,
                "Re: Sakura sensor rev B",
                """Legend color: black.

Aiko
""",
            ),
            mail(
                "04-2026-11-05.eml",
                "Thu, 5 Nov 2026 09:00:00 +0900",
                TANAKA,
                "Re: Sakura sensor rev B",
                """Please confirm: layer count 8.

Aiko
""",
            ),
            mail(
                "05-2026-11-06.eml",
                "Fri, 6 Nov 2026 09:00:00 +0900",
                TANAKA,
                "Re: Sakura sensor rev B pricing",
                """Unit price 2.80 USD for 1000 pcs.

Aiko
""",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "board_thickness", "value": "1.6 mm", "status": "confirmed"},
                {"item": "surface_finish", "value": "ENIG", "status": "confirmed"},
                {"item": "solder_mask_color", "value": "green", "status": "confirmed"},
                {"item": "legend_color", "value": "black", "status": "confirmed"},
                {"item": "layer_count", "value": "8", "status": "confirmed"},
            ],
            "not_requirements": ["2.80", "1000 pcs"],
        },
    },
    {
        "name": "t06-latin1-qp",
        "notes": "ISO-8859-1 + quoted-printable bodies: the plus-minus sign arrives as =B1.",
        "mails": [
            mail(
                "01-2026-11-02.eml",
                "Mon, 2 Nov 2026 08:30:00 +0100",
                BIANCHI,
                "Bianchi PCB - order 8891",
                """Board thickness 1.6 mm. Tolerance ±0.15 mm on the outline.

Marco
""",
                charset="iso-8859-1",
            ),
            mail(
                "02-2026-11-03.eml",
                "Tue, 3 Nov 2026 08:30:00 +0100",
                BIANCHI,
                "Re: Bianchi PCB - order 8891",
                """Impedance 100 ohm ±5% on the differential pairs.

Marco
""",
                charset="iso-8859-1",
            ),
            mail(
                "03-2026-11-04.eml",
                "Wed, 4 Nov 2026 08:30:00 +0100",
                BIANCHI,
                "Re: Bianchi PCB - order 8891",
                """Surface finish ENIG.

Marco
""",
            ),
            mail(
                "04-2026-11-05.eml",
                "Thu, 5 Nov 2026 08:30:00 +0100",
                BIANCHI,
                "Re: Bianchi PCB - order 8891",
                """Base material FR-4.

Marco
""",
            ),
            mail(
                "05-2026-11-06.eml",
                "Fri, 6 Nov 2026 08:30:00 +0100",
                BIANCHI,
                "Re: Bianchi PCB - order 8891 quote",
                """Quote: 1.95 EUR per piece, 300 pcs, 10 days.

Marco
""",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "board_thickness", "value": "1.6 mm", "status": "confirmed"},
                {"item": "tolerance", "value": "±0.15 mm", "status": "confirmed"},
                {"item": "impedance", "value": "100 ohm ±5%", "status": "confirmed"},
                {"item": "surface_finish", "value": "ENIG", "status": "confirmed"},
                {"item": "base_material", "value": "FR-4", "status": "confirmed"},
            ],
            "not_requirements": ["1.95", "300 pcs", "10 days"],
        },
    },
    {
        "name": "t07-same-mail-conflict",
        "notes": "Two different copper values in one mail with no change marker: flagged, not guessed. 'from A to B'.",
        "mails": [
            mail(
                "01-2026-11-02.eml",
                "Mon, 2 Nov 2026 12:00:00 +0530",
                NAIR,
                "Nair Systems - layer build",
                """Copper weight 1 oz on the outer layers.

Inner layers should be 0.5 oz copper.

Priya
""",
            ),
            mail(
                "02-2026-11-03.eml",
                "Tue, 3 Nov 2026 12:00:00 +0530",
                NAIR,
                "Re: Nair Systems - layer build",
                """Board thickness 1.6 mm; 4 layers.

Priya
""",
            ),
            mail(
                "03-2026-11-04.eml",
                "Wed, 4 Nov 2026 12:00:00 +0530",
                NAIR,
                "Re: Nair Systems - finish change",
                """Please change the surface finish from HASL to ENIG.

Priya
""",
            ),
            mail(
                "04-2026-11-05.eml",
                "Thu, 5 Nov 2026 12:00:00 +0530",
                NAIR,
                "Re: Nair Systems - dimensions",
                """Tolerance ±0.1 mm; solder mask green.

Priya
""",
            ),
            mail(
                "05-2026-11-06.eml",
                "Fri, 6 Nov 2026 12:00:00 +0530",
                NAIR,
                "Re: Nair Systems - quote",
                """Unit price 2.65 USD, 600 pcs, 16 days.

Priya
""",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "copper_weight", "value": None, "status": "needs_review"},
                {"item": "board_thickness", "value": "1.6 mm", "status": "confirmed"},
                {"item": "layer_count", "value": "4", "status": "confirmed"},
                {"item": "surface_finish", "value": "ENIG", "status": "confirmed"},
                {"item": "tolerance", "value": "±0.1 mm", "status": "confirmed"},
                {"item": "solder_mask_color", "value": "green", "status": "confirmed"},
            ],
            "not_requirements": ["2.65", "600 pcs", "16 days"],
        },
    },
    {
        "name": "t08-plain-text",
        "notes": "Plain-text exports with a Date header line, a quoted '-----Original Message-----' block.",
        "mails": [
            mail(
                "01-2026-11-02.txt",
                "Mon, 2 Nov 2026 09:00:00 +0000",
                LEE,
                "Lee Medical PO 7719",
                """Date: Mon, 2 Nov 2026 09:00:00 +0000

Board thickness 2.0 mm
Layers 8
Please start the tooling as soon as possible.
""",
                kind="txt",
            ),
            mail(
                "02-2026-11-04.txt",
                "Wed, 4 Nov 2026 09:00:00 +0000",
                LEE,
                "Re: Lee Medical PO 7719",
                """Date: Wed, 4 Nov 2026 09:00:00 +0000

HASL-LF surface finish please.
""",
                kind="txt",
            ),
            mail(
                "03-2026-11-06.eml",
                "Fri, 6 Nov 2026 09:00:00 +0000",
                LEE,
                "Re: Lee Medical PO 7719",
                """Thickness stays 2.0 mm after the review.

Best regards,
Grace Lee
Lee Medical

-----Original Message-----
From: Grace Lee <grace.lee@example-buyer.com>
Sent: Wednesday, 4 November 2026 09:00
To: engineering@example-pcb.com
Subject: RE: Lee Medical PO 7719

Board thickness 1.6 mm.
""",
            ),
            mail(
                "04-2026-11-09.eml",
                "Mon, 9 Nov 2026 09:00:00 +0000",
                LEE,
                "Re: Lee Medical PO 7719",
                """Base material S1000-2M.

Grace
""",
            ),
            mail(
                "05-2026-11-10.txt",
                "Tue, 10 Nov 2026 09:00:00 +0000",
                LEE,
                "Re: Lee Medical PO 7719 price",
                """Date: Tue, 10 Nov 2026 09:00:00 +0000

Unit price 2.10 USD, lead time 20 days.
""",
                kind="txt",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "board_thickness", "value": "2 mm", "status": "confirmed"},
                {"item": "layer_count", "value": "8", "status": "confirmed"},
                {"item": "surface_finish", "value": "HASL-LF", "status": "confirmed"},
                {"item": "base_material", "value": "S1000-2M", "status": "confirmed"},
            ],
            "not_requirements": ["2.10", "20 days"],
        },
    },
    {
        "name": "t09-commercial-only",
        "notes": "No requirement at all: a bare mention of thickness must stay out of the output.",
        "mails": [
            mail(
                "01-2026-11-02.eml",
                "Mon, 2 Nov 2026 10:00:00 +0000",
                REED,
                "Reed Instruments samples",
                """Thanks for the samples. We discussed the thickness last time and will come back to it once the mechanical team signs off.

Tom
""",
            ),
            mail(
                "02-2026-11-03.eml",
                "Tue, 3 Nov 2026 10:00:00 +0000",
                REED,
                "Re: Reed Instruments samples",
                """Unit price 3.40 USD for 400 pcs, lead time 14 days.

Tom
""",
            ),
            mail(
                "03-2026-11-04.eml",
                "Wed, 4 Nov 2026 10:00:00 +0000",
                REED,
                "Re: Reed Instruments samples",
                """Payment 30% advance, balance after shipment.

Tom
""",
            ),
            mail(
                "04-2026-11-05.eml",
                "Thu, 5 Nov 2026 10:00:00 +0000",
                REED,
                "Re: Reed Instruments samples",
                """Please find the purchase order attached. The invoice follows.

Tom
""",
            ),
            mail(
                "05-2026-11-06.eml",
                "Fri, 6 Nov 2026 10:00:00 +0000",
                REED,
                "Re: Reed Instruments samples",
                """Thanks and best regards,
Tom
""",
            ),
        ],
        "labels": {
            "requirements": [],
            "not_requirements": ["3.40", "400 pcs", "14 days", "30%", "invoice"],
        },
    },
    {
        "name": "t10-msg-and-broken",
        "notes": "Two real .msg files, one unreadable file that must not stop the thread, plain and .eml mails.",
        "mails": [
            mail(
                "01-2026-11-02.msg",
                "Mon, 2 Nov 2026 09:00:00 +0100",
                MEYER,
                "Meyer Automation - flex-rigid",
                """Board thickness 1.2 mm for the flex-rigid.
""",
                kind="msg",
            ),
            mail(
                "02-2026-11-03.msg",
                "Tue, 3 Nov 2026 09:00:00 +0100",
                MEYER,
                "Re: Meyer Automation - flex-rigid",
                """Surface finish OSP.
""",
                kind="msg",
            ),
            {
                "file": "03-2026-11-04.eml",
                "date": "Wed, 4 Nov 2026 09:00:00 +0100",
                "sender": MEYER,
                "subject": "Re: Meyer Automation - flex-rigid",
                "body": "",
                "kind": "broken",
                "charset": "utf-8",
            },
            mail(
                "04-2026-11-05.eml",
                "Thu, 5 Nov 2026 09:00:00 +0100",
                MEYER,
                "Re: Meyer Automation - flex-rigid",
                """Solder mask red.

Lucas
""",
            ),
            mail(
                "05-2026-11-06.txt",
                "Fri, 6 Nov 2026 09:00:00 +0100",
                MEYER,
                "Re: Meyer Automation - quote",
                """Date: Fri, 6 Nov 2026 09:00:00 +0100

Quote 2.20 USD, 200 pcs, 9 days.
""",
                kind="txt",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "board_thickness", "value": "1.2 mm", "status": "confirmed"},
                {"item": "surface_finish", "value": "OSP", "status": "confirmed"},
                {"item": "solder_mask_color", "value": "red", "status": "confirmed"},
            ],
            "not_requirements": ["2.20", "200 pcs", "9 days"],
        },
    },
    {
        "name": "t11-large-mail",
        "notes": "One mail with 300 boilerplate clauses and a requirement buried in a long narrative paragraph.",
        "mails": [
            {
                "file": "01-2026-11-02.eml",
                "date": "Mon, 2 Nov 2026 09:00:00 +0000",
                "sender": KIM,
                "subject": "PO 8842 CAN gateway - full terms",
                "body": "\n\n".join(
                    [
                        "Hi team,",
                        "Attached are the full terms for PO 8842.",
                        "For the CAN gateway board the impedance of 50 ohm ±10% on the CAN pair has to be held across the whole panel, because the harness is long and we cannot re-tune it in the field, so please keep the stack-up we agreed and confirm with your CAM team before release.",
                        *LARGE_MAIL_BOILERPLATE,
                        "Thanks,\nSarah Kim\nHanguk Circuits",
                    ]
                ),
                "kind": "plain",
                "charset": "utf-8",
            },
            mail(
                "02-2026-11-03.eml",
                "Tue, 3 Nov 2026 09:00:00 +0000",
                KIM,
                "Re: PO 8842 CAN gateway",
                """Board thickness 1.6 mm.

Sarah
""",
            ),
            mail(
                "03-2026-11-04.eml",
                "Wed, 4 Nov 2026 09:00:00 +0000",
                KIM,
                "Re: PO 8842 CAN gateway",
                """Layers 4.

Sarah
""",
            ),
            mail(
                "04-2026-11-05.eml",
                "Thu, 5 Nov 2026 09:00:00 +0000",
                KIM,
                "Re: PO 8842 CAN gateway quote",
                """Unit price 5.10 USD, 150 pcs, 25 days.

Sarah
""",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "impedance", "value": "50 ohm ±10%", "status": "confirmed"},
                {"item": "board_thickness", "value": "1.6 mm", "status": "confirmed"},
                {"item": "layer_count", "value": "4", "status": "confirmed"},
            ],
            "not_requirements": ["5.10", "150 pcs", "25 days"],
        },
    },
    {
        "name": "t12-unit-variants",
        "notes": "Inches, a fraction of an ounce, mils, the ohm sign, IPC-6012 and via-in-pad wording.",
        "mails": [
            mail(
                "01-2026-11-02.eml",
                "Mon, 2 Nov 2026 09:00:00 +0100",
                ROSSI,
                "Rossi flex board",
                """Board thickness 0.062".

Elena
""",
            ),
            mail(
                "02-2026-11-03.eml",
                "Tue, 3 Nov 2026 09:00:00 +0100",
                ROSSI,
                "Re: Rossi flex board",
                """Copper 1/2 oz.

Elena
""",
            ),
            mail(
                "03-2026-11-04.eml",
                "Wed, 4 Nov 2026 09:00:00 +0100",
                ROSSI,
                "Re: Rossi flex board",
                """Tolerance ±4 mil.

Elena
""",
            ),
            mail(
                "04-2026-11-05.eml",
                "Thu, 5 Nov 2026 09:00:00 +0100",
                ROSSI,
                "Re: Rossi flex board",
                """Impedance 50 Ω ±10%.

Elena
""",
            ),
            mail(
                "05-2026-11-06.eml",
                "Fri, 6 Nov 2026 09:00:00 +0100",
                ROSSI,
                "Re: Rossi flex board",
                """Acceptance: IPC-6012 Class 3.

Elena
""",
            ),
            mail(
                "06-2026-11-09.eml",
                "Mon, 9 Nov 2026 09:00:00 +0100",
                ROSSI,
                "Re: Rossi flex board",
                """Via in pad filled with resin.

Elena
""",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "board_thickness", "value": '0.062 "', "status": "confirmed"},
                {"item": "copper_weight", "value": "1/2 oz", "status": "confirmed"},
                {"item": "tolerance", "value": "±4 mil", "status": "confirmed"},
                {"item": "impedance", "value": "50 ohm ±10%", "status": "confirmed"},
                {"item": "acceptance_standard", "value": "IPC-6012 Class 3", "status": "confirmed"},
                {"item": "via_plug", "value": "resin filled", "status": "confirmed"},
            ],
            "not_requirements": [],
        },
    },
    {
        "name": "t13-zh-en-mixed",
        "notes": "Chinese units (毫米/微米) and mixed-language mails in one thread.",
        "mails": [
            mail(
                "01-2026-11-03.eml",
                "Tue, 3 Nov 2026 09:30:00 +0800",
                ZHAO,
                "PO-6620 生产要求",
                """板厚1.6毫米，铜厚35微米，层数6层。

赵敏
""",
            ),
            mail(
                "02-2026-11-04.eml",
                "Wed, 4 Nov 2026 09:30:00 +0800",
                ZHAO,
                "Re: PO-6620 生产要求",
                """表面处理：沉金；阻焊颜色：绿色；字符颜色：白色。

赵敏
""",
            ),
            mail(
                "03-2026-11-05.eml",
                "Thu, 5 Nov 2026 09:30:00 +0800",
                ZHAO,
                "Re: PO-6620 process",
                """Vias must be resin filled. Electrical test 100%.

Zhao
""",
            ),
            mail(
                "04-2026-11-06.eml",
                "Fri, 6 Nov 2026 09:30:00 +0800",
                ZHAO,
                "Re: PO-6620 验收",
                """验收标准 IPC-A-600 Class 2；阻抗 90 欧 ±10%。

赵敏
""",
            ),
            mail(
                "05-2026-11-09.eml",
                "Mon, 9 Nov 2026 09:30:00 +0800",
                ZHAO,
                "Re: PO-6620 outline",
                """Tolerance ±0.1 mm on the profile.

Zhao
""",
            ),
            mail(
                "06-2026-11-10.eml",
                "Tue, 10 Nov 2026 09:30:00 +0800",
                ZHAO,
                "Re: PO-6620 报价",
                """单价３.２元，交期１０天，数量３００片。

赵敏
""",
            ),
        ],
        "labels": {
            "requirements": [
                {"item": "board_thickness", "value": "1.6 mm", "status": "confirmed"},
                {"item": "copper_weight", "value": "35 um", "status": "confirmed"},
                {"item": "layer_count", "value": "6", "status": "confirmed"},
                {"item": "surface_finish", "value": "ENIG", "status": "confirmed"},
                {"item": "solder_mask_color", "value": "green", "status": "confirmed"},
                {"item": "legend_color", "value": "white", "status": "confirmed"},
                {"item": "via_plug", "value": "resin filled", "status": "confirmed"},
                {"item": "electrical_test", "value": "100%", "status": "confirmed"},
                {"item": "acceptance_standard", "value": "IPC-A-600 Class 2", "status": "confirmed"},
                {"item": "impedance", "value": "90 ohm ±10%", "status": "confirmed"},
                {"item": "tolerance", "value": "±0.1 mm", "status": "confirmed"},
            ],
            "not_requirements": ["３.２", "１０天", "３００片"],
        },
    },
]


def write_mail(folder: Path, spec: dict[str, str]) -> None:
    path = folder / spec["file"]
    kind = spec["kind"]
    if kind == "txt":
        path.write_text(spec["body"], encoding="utf-8", newline="\r\n")
        return
    if kind == "broken":
        path.write_bytes(b"\x00\x01\x02NOT-A-MAIL\xff\xfe\x00binary junk\x00" * 40)
        return
    if kind == "msg":
        moment = parsedate_to_datetime(spec["date"])
        path.write_bytes(build_msg(spec["subject"], spec["sender"], spec["body"], moment))
        return

    message = EmailMessage()
    message["From"] = spec["sender"]
    message["To"] = "engineering@example-pcb.com"
    message["Subject"] = spec["subject"]
    message["Date"] = spec["date"]
    message["Message-ID"] = f"<{path.stem}@example-buyer.com>"
    if kind == "html":
        message.set_content(spec["body"], subtype="html", charset="utf-8")
    else:
        message.set_content(spec["body"], charset=spec["charset"])
    path.write_bytes(message.as_bytes())


def main() -> None:
    threads = 0
    mails = 0
    for thread in THREADS:
        folder = OUT / str(thread["name"])
        folder.mkdir(parents=True, exist_ok=True)
        for spec in thread["mails"]:
            write_mail(folder, spec)
            mails += 1
        labels = {"thread": thread["name"], "notes": thread["notes"], **thread["labels"]}
        (folder / "labels.json").write_text(json.dumps(labels, ensure_ascii=False, indent=1), encoding="utf-8")
        threads += 1
    print(f"threads: {threads}, mails: {mails}")


if __name__ == "__main__":
    main()
