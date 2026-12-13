"""Catalogue of production requirements, with the value shape each one carries.

Why a catalogue and not one big regular expression: an item name and its value
are often far apart ("the finished board thickness after lamination and
pressing must not exceed 1.60 mm") and a rigid gap turns that into a silent
miss.  Each entry below says how to *recognise the item name* (``keyword``),
which earlier words disqualify that hit (``guard``), and how to *recognise a
value* (``value``), plus how to render the value in canonical form.

A bare mention of an item ("thickness is important") produces nothing; if the
value is still open (TBD / 待定 / as per drawing) the hit is reported as
``needs_review`` with a ``TBD`` value so the engineer sees the sentence.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from .normalize import canonical_number, canonical_tolerance, canonical_unit

NUM = r"[0-9]{1,4}(?:[.,][0-9]+)?"
LEN_UNIT = r"mm|mils?|um|in(?:ch(?:es)?)?|毫米|微米|密耳|英寸|\""
TOL = rf"(?:±|\+/-|\+-)\s*{NUM}\s*(?:%|mm|mils?|um|毫米|微米|\")?"


@dataclass(frozen=True)
class ItemSpec:
    key: str
    label: str
    keyword: re.Pattern[str]
    value: re.Pattern[str]
    canon: Callable[[re.Match[str]], str]
    guard: re.Pattern[str] | None = None
    before: int = 34
    after: int = 84
    open_allowed: bool = True


def _num(raw: str) -> str:
    return canonical_number(raw)


def _canon_length(match: re.Match[str]) -> str:
    text = f"{_num(match.group('num'))} {canonical_unit(match.group('unit'))}"
    tolerance = match.groupdict().get("tol")
    if tolerance:
        text += f" {canonical_tolerance(tolerance)}"
    return text


def _canon_weight(match: re.Match[str]) -> str:
    return f"{_num(match.group('num'))} {canonical_unit(match.group('unit'))}"


def _canon_layers(match: re.Match[str]) -> str:
    digits = match.groupdict().get("num")
    word = match.groupdict().get("word")
    if digits:
        return str(int(digits))
    return str(WORD_NUMBERS[(word or "").lower()])


def _canon_impedance(match: re.Match[str]) -> str:
    text = f"{_num(match.group('num'))} ohm"
    tolerance = match.groupdict().get("tol")
    if tolerance:
        text += f" ±{_num(tolerance)}%"
    return text


def _finish(text: str) -> str:
    low = re.sub(r"\s+", " ", text.strip().lower())
    if "无铅喷锡" in low:
        return "HASL-LF"
    if low in {"喷锡", "有铅喷锡"}:
        return "HASL"
    if low.startswith("hasl"):
        if re.search(r"lf|lead[- ]?free|no[- ]?lead", low):
            return "HASL-LF"
        return "HASL"
    if low in {"enig", "沉金", "化学镍金", "immersion gold"}:
        return "ENIG"
    if low in {"enepig", "化学镍钯金"}:
        return "ENEPIG"
    if low in {"osp", "有机保焊膜"}:
        return "OSP"
    if low in {"硬金", "hard gold", "gold fingers", "gold finger", "镀金"}:
        return "hard gold"
    if low in {"沉银", "immersion silver"}:
        return "immersion silver"
    if low in {"沉锡", "immersion tin"}:
        return "immersion tin"
    return low


_COLOURS: dict[str, str] = {
    "matte black": "matte black",
    "matteblack": "matte black",
    "哑光黑": "matte black",
    "哑黑": "matte black",
    "磨砂黑": "matte black",
    "green": "green",
    "绿": "green",
    "绿色": "green",
    "黑": "black",
    "黑色": "black",
    "black": "black",
    "white": "white",
    "白": "white",
    "白色": "white",
    "blue": "blue",
    "蓝": "blue",
    "蓝色": "blue",
    "red": "red",
    "红": "red",
    "红色": "red",
    "yellow": "yellow",
    "黄": "yellow",
    "黄色": "yellow",
    "purple": "purple",
    "紫": "purple",
    "紫色": "purple",
}


def _canon_colour(match: re.Match[str]) -> str:
    raw = re.sub(r"\s+", " ", match.group("colour").strip().lower())
    return _COLOURS.get(raw, raw)


def _canon_material(match: re.Match[str]) -> str:
    raw = re.sub(r"\s+", " ", match.group("mat").strip())
    low = raw.lower()
    if re.fullmatch(r"fr-?4", low):
        material = "FR-4"
    elif re.fullmatch(r"s1000-?2m?", low):
        material = "S1000-2M"
    elif re.fullmatch(r"it-?180a?", low):
        material = "IT-180A"
    elif low.startswith("rogers"):
        material = "Rogers " + raw.split()[-1]
    elif low in {"aluminum", "aluminium", "铝基板", "铝"}:
        material = "aluminum"
    elif low in {"bt", "bt epoxy"}:
        material = "BT epoxy"
    elif low in {"polyimide", "聚酰亚胺", "pi"}:
        material = "polyimide"
    else:
        material = raw
    tg = match.groupdict().get("tg")
    if tg:
        material += f" Tg{int(tg)}"
    return material


def _canon_standard(match: re.Match[str]) -> str:
    raw = re.sub(r"\s+", " ", match.group("std").strip())
    raw = re.sub(r"^IPC\s*[- ]?\s*A\s*[- ]?\s*", "IPC-A-", raw, flags=re.IGNORECASE)
    raw = re.sub(r"^IPC\s*[- ]?\s*(?=[0-9])", "IPC-", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\bipc\b", "IPC", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\bclass\b", "Class", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\bul\b", "UL", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\biso\b", "ISO", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\bgbt\b|\bgb/t\b", "GB/T", raw, flags=re.IGNORECASE)
    raw = re.sub(r"Class\s*([0-9])", lambda m: f"Class {m.group(1)}", raw)
    return raw


def _canon_via(match: re.Match[str]) -> str:
    low = re.sub(r"\s+", " ", match.group("via").strip().lower())
    if "tented" in low and ("plug" in low or "fill" in low):
        return "plugged and tented"
    if "resin" in low or "树脂" in low:
        return "resin filled"
    if "not" in low or "non" in low or "不" in low:
        return "not plugged"
    if "tent" in low or "盖油" in low:
        return "tented"
    if "plug" in low or "fill" in low or "塞" in low:
        return "plugged"
    return low


def _canon_test(match: re.Match[str]) -> str:
    text = re.sub(r"\s+", " ", match.group(0).strip().lower())
    probe = "flying probe" in text or "飞针" in text
    if "100" in text and probe:
        return "100% flying probe"
    if probe:
        return "flying probe"
    if "fixture" in text or "测试架" in text:
        return "fixture"
    return "100%"


def _canon_layers_zh(match: re.Match[str]) -> str:
    return str(int(match.group("num")))


WORD_NUMBERS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "fourteen": 14,
    "sixteen": 16,
}

COLOUR_WORDS = (
    "matte\\s*black|matteblack|哑光黑|哑黑|磨砂黑|green|绿(?:色)?|black|黑(?:色)?|white|白(?:色)?|"
    "blue|蓝(?:色)?|red|红(?:色)?|yellow|黄(?:色)?|purple|紫(?:色)?"
)

FINISH_WORDS = (
    "ENIG|ENEPIG|沉金|化学镍金|化学镍钯金|immersion\\s+gold|"
    "HASL(?:\\s*[- ]?\\s*(?:LF|lead[- ]?free|no[- ]?lead))?|无铅喷锡|喷锡|"
    "OSP|有机保焊膜|hard\\s+gold|gold\\s+fingers?|硬金|镀金|"
    "immersion\\s+silver|沉银|immersion\\s+tin|沉锡"
)

MATERIAL_WORDS = (
    "FR-?4|S1000-?2M?|IT-?180A?|Rogers\\s*[0-9]{4}[A-Za-z]*|Taconic|"
    "BT\\s*epoxy|BT|polyimide|聚酰亚胺|铝基板|aluminum|aluminium"
)

ITEMS: tuple[ItemSpec, ...] = (
    ItemSpec(
        key="board_thickness",
        label="板厚",
        keyword=re.compile(r"board\s*thick(?:ness)?|thickness|thick|板厚|板子?厚度|厚度", re.IGNORECASE),
        guard=re.compile(
            r"(copper|plating|plated|finish|solder\s*mask|silk|legend|gold|nickel|stencil|"
            r"dielectric|prepreg|copper\s+foil|铜|镀层|阻焊|字符)\s*$",
            re.IGNORECASE,
        ),
        value=re.compile(rf"(?P<num>{NUM})\s*(?P<unit>{LEN_UNIT})(?:\s*(?P<tol>{TOL}))?", re.IGNORECASE),
        canon=_canon_length,
    ),
    ItemSpec(
        key="copper_weight",
        label="铜厚",
        keyword=re.compile(
            r"copper\s*(?:weight|thickness|foil)|finished\s+copper|outer\s+layer\s+copper|"
            r"inner\s+layer\s+copper|copper|铜厚|铜箔(?:厚度)?|外层铜|内层铜",
            re.IGNORECASE,
        ),
        value=re.compile(rf"(?P<num>{NUM}|[0-9]/[0-9])\s*(?P<unit>oz|um|mil|微米|密耳)(?![A-Za-z])", re.IGNORECASE),
        canon=_canon_weight,
        after=40,
    ),
    ItemSpec(
        key="layer_count",
        label="层数",
        keyword=re.compile(r"layer\s*(?:count|number)|layers?|层数|层", re.IGNORECASE),
        guard=re.compile(
            r"(copper|outer|inner|plating|solder|surface|top|bottom|外层|内层|镀|涂|面)\s*$", re.IGNORECASE
        ),
        value=re.compile(
            rf"(?:(?P<num>(?<![0-9.])[0-9]{{1,2}}(?![0-9]|\.\d)(?!\s*(?:oz|um|mil|mm|%|in\b|\")))|"
            rf"(?P<word>{'|'.join(WORD_NUMBERS)})(?!\s*(?:pcs|pieces|panels?|days?|weeks?|months?|lots?|hours?)))",
            re.IGNORECASE,
        ),
        canon=_canon_layers,
        before=24,
        after=16,
        open_allowed=False,
    ),
    ItemSpec(
        key="surface_finish",
        label="表面处理",
        keyword=re.compile(
            r"surface\s*(?:finish|treatment|plating)|finish|plating|表面处理|表面工艺|表面镀层|"
            r"焊盘(?:处理|镀层)|pad\s*finish",
            re.IGNORECASE,
        ),
        value=re.compile(rf"(?P<finish>{FINISH_WORDS})", re.IGNORECASE),
        canon=lambda m: _finish(m.group("finish")),
    ),
    ItemSpec(
        key="solder_mask_color",
        label="阻焊颜色",
        keyword=re.compile(
            r"solder\s*mask(?:\s*colou?r)?|阻焊(?:颜色|色)?|阻焊油|绿油|防焊(?:颜色|色|油)?", re.IGNORECASE
        ),
        value=re.compile(rf"(?P<colour>{COLOUR_WORDS})", re.IGNORECASE),
        canon=_canon_colour,
    ),
    ItemSpec(
        key="legend_color",
        label="字符颜色",
        keyword=re.compile(
            r"legend(?:\s*colou?r)?|silkscreen(?:\s*colou?r)?|silk\s*print(?:\s*colou?r)?|字符(?:颜色|色|油)?",
            re.IGNORECASE,
        ),
        value=re.compile(rf"(?P<colour>{COLOUR_WORDS})", re.IGNORECASE),
        canon=_canon_colour,
    ),
    ItemSpec(
        key="impedance",
        label="阻抗",
        keyword=re.compile(r"impedance|阻抗|特性阻抗|差(?:分)?阻", re.IGNORECASE),
        value=re.compile(
            r"(?P<num>[0-9]{2,3}(?:\.[0-9]+)?)\s*(?:ohm|ohms|Ω|欧姆|欧)\s*(?:(?:±|\+/-|\+-)\s*(?P<tol>[0-9]+(?:\.[0-9]+)?)\s*%)?",
            re.IGNORECASE,
        ),
        canon=_canon_impedance,
    ),
    ItemSpec(
        key="tolerance",
        label="公差",
        keyword=re.compile(r"tolerance|公差|尺寸公差|外形公差", re.IGNORECASE),
        value=re.compile(rf"(?P<tol>(?:±|\+/-|\+-)\s*{NUM}\s*(?:%|mm|mils?|um|\")?)", re.IGNORECASE),
        canon=lambda m: canonical_tolerance(m.group("tol")),
    ),
    ItemSpec(
        key="acceptance_standard",
        label="验收标准",
        keyword=re.compile(
            r"acceptance(?:\s*(?:standard|criteria|criterion))?|验收标准|验收|检验标准|class\s*[0-9]",
            re.IGNORECASE,
        ),
        value=re.compile(
            r"(?P<std>IPC\s*[- ]?\s*A?\s*[- ]?\s*[0-9]{3,4}[A-Za-z]?(?:\s*[- ]?\s*class\s*[0-9])?|"
            r"IPC\s*[- ]?\s*class\s*[0-9]|UL\s*94\s*[A-Za-z0-9-]*|ISO\s*[0-9]{4,5}(?::[0-9]{4})?|GB/?T\s*[0-9.]+)",
            re.IGNORECASE,
        ),
        canon=_canon_standard,
    ),
    ItemSpec(
        key="base_material",
        label="板材",
        keyword=re.compile(
            r"base\s*material|material|laminate|core\s*material|substrate|板材|基材|材料|板料",
            re.IGNORECASE,
        ),
        value=re.compile(
            rf"(?P<mat>{MATERIAL_WORDS})(?:\s*[,;]?\s*(?:with\s+)?Tg\s*(?P<tg>[0-9]{{2,3}}))?",
            re.IGNORECASE,
        ),
        canon=_canon_material,
    ),
    ItemSpec(
        key="via_plug",
        label="过孔处理",
        keyword=re.compile(
            r"via\s*plug|via\s*fill|via[- ]in[- ]pad|via\s*tenting|tenting|vias?\b|过孔|塞孔|盖油|导通孔",
            re.IGNORECASE,
        ),
        value=re.compile(
            r"(?P<via>plugged(?:\s*and\s*tented)?|filled(?:\s*with\s*resin)?|resin[- ]filled|"
            r"tented|non[- ]?tented|not\s+plugged|树脂塞孔|塞孔|盖油|不塞孔)",
            re.IGNORECASE,
        ),
        canon=_canon_via,
    ),
    ItemSpec(
        key="electrical_test",
        label="电气测试",
        keyword=re.compile(
            r"electrical\s*(?:test|testing)|e-?test|flying\s*probe|test\s*fixture|飞针|测试架|电测",
            re.IGNORECASE,
        ),
        value=re.compile(
            r"(100\s*%\s*(?:flying\s*probe|test)?|flying\s*probe(?:\s*test)?|test\s*fixture|fixture|netlist|飞针测试)",
            re.IGNORECASE,
        ),
        canon=_canon_test,
    ),
)

ITEM_BY_KEY: dict[str, ItemSpec] = {item.key: item for item in ITEMS}
ITEM_LABELS: dict[str, str] = {item.key: item.label for item in ITEMS}

# A sentence that says the value is not fixed yet is reported, not dropped.
OPEN_VALUE = re.compile(
    r"\bTBD\b|to\s+be\s+(?:confirmed|determined|decided|defined|advised)|"
    r"待定|待确认|待定夺|另行(?:通知|确认)|尚未(?:确定|决定)|"
    r"as\s+per\s+(?:the\s+)?drawing|per\s+(?:the\s+)?drawing|见图纸|按图纸|依图纸|"
    r"not\s+(?:yet\s+)?(?:decided|fixed|confirmed)|pending\s+(?:approval|confirmation|customer)",
    re.IGNORECASE,
)

# The value is there but hedged; report it and let a human confirm.
HEDGE = re.compile(
    r"\b(?:maybe|perhaps|approx(?:imately)?|around|roughly|about|if\s+possible|"
    r"prefer(?:red|ably)?|suggest(?:ed)?|either|whichever|TBC)\b|约|大约|大概|尽量|最好|左右|或者|待|"
    r"\b(?:not\s+sure|need\s+to\s+confirm|to\s+confirm)\b",
    re.IGNORECASE,
)

# A later mail explicitly marking that it changes the earlier statement.
CHANGE_MARKER = re.compile(
    r"chang(?:e|ed|ing)\s+(?:it\s+)?to|changed\s+from|now\s+(?:needs?|should|use|is)|is\s+now|"
    r"instead\s+of|rather\s+than|revis(?:e|ed|ing)\s+to|updat(?:e|ed|ing)\s+to|correct(?:ed|ion)?\s+to|"
    r"adjust(?:ed|ing)?\s+to|switch(?:ed)?\s+to|replac(?:e|ed)\s+(?:with|by)|"
    r"改为|改成|调整为|更正为|更新为|修正为|换成|不再|"
    r"\b(?:no\s+longer|not\s+anymore)\b|correction",
    re.IGNORECASE,
)

# A sentence that claims authority over another place ("per this email").
OVERRIDE_EMAIL = re.compile(
    r"per\s+this\s+e-?mail|this\s+e-?mail\s+(?:is|shall\s+be|takes?)\s+(?:the\s+)?"
    r"(?:reference|precedence|authoritative|final)|"
    r"(?:supersede|override)s?\s+(?:all\s+)?(?:previous|earlier|prior)|"
    r"ignore\s+(?:all\s+)?(?:the\s+)?(?:previous|earlier|prior)\s+e-?mails?|"
    r"以(?:本|此)邮件为准|以此为准|以本邮件为(?:最终|准)|"
    r"忽略(?:之前|先前|前面|以前)的邮件|不再参照(?:之前|先前)的邮件",
    re.IGNORECASE,
)

OVERRIDE_DRAWING = re.compile(
    r"ignore[^.;。；]{0,60}drawing|drawing[^.;。；]{0,30}(?:void|superseded|not\s+applicable|obsolete)|"
    r"not\s+(?:per|according\s+to)\s+(?:the\s+)?drawing|instead\s+of\s+(?:the\s+)?drawing|"
    r"图纸[^。；]{0,20}(?:作废|无效|不算|不适用)|忽略图纸|不按图纸|图纸上的?[^。；]{0,10}(?:忽略|不看)",
    re.IGNORECASE,
)

# Money, quantity and schedule are not production requirements.
COMMERCIAL = re.compile(
    r"unit\s*price|price(?:\s*(?:is|:|=))|quotation|quote|usd|us\$|\$|€|rmb|"
    r"报价|单价|数量|quantity\s*[:=]|pcs|pieces|lead\s*time|delivery\s*date|交期|交货|"
    r"payment|invoice|发票|付款|订单金额|ship(?:ping)?\s*date|运费|freight|moq",
    re.IGNORECASE,
)
