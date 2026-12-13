"""Read an Outlook ``.msg`` file without third-party libraries.

A ``.msg`` is an OLE2 compound file (CFB) whose streams are named after MAPI
property ids, e.g. ``__substg1.0_1000001F`` is the Unicode body.  The ticket
lists ``.msg`` as an accepted input next to ``.eml`` and plain text, so a
minimal read-only CFB parser ships here: header, FAT, mini FAT, directory and
the handful of property streams that carry subject, sender, date and body.

Only reading is implemented, and every structural surprise raises
``MsgError`` so the loader can record a warning rather than crash.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
END_OF_CHAIN = 0xFFFFFFFE
FREE_SECT = 0xFFFFFFFF
MAX_SECTORS = 1_000_000

PROP_SUBJECT = "0037"
PROP_BODY = "1000"
PROP_SENDER = "0C1F"
PROP_DATE = "0E06"
PROP_HTML = "1013"
PROP_HEADERS = "007D"


class MsgError(ValueError):
    """The file is not a readable OLE2 message."""


@dataclass
class DirEntry:
    name: str
    kind: int
    left: int
    right: int
    child: int
    start: int
    size: int


@dataclass
class MsgMessage:
    subject: str
    sender: str
    date: str
    body: str
    html: str = ""
    headers: str = ""


def _u32(data: bytes, offset: int) -> int:
    return int(struct.unpack_from("<I", data, offset)[0])


def _dir_entry(raw: bytes) -> DirEntry:
    name_len = struct.unpack_from("<H", raw, 0x40)[0]
    name = raw[: max(0, name_len - 2)].decode("utf-16-le", errors="replace")
    return DirEntry(
        name=name,
        kind=raw[0x42],
        left=_u32(raw, 0x44),
        right=_u32(raw, 0x48),
        child=_u32(raw, 0x4C),
        start=_u32(raw, 0x74),
        size=_u32(raw, 0x78),
    )


class _Compound:
    def __init__(self, data: bytes) -> None:
        if len(data) < 512 or data[:8] != MAGIC:
            raise MsgError("not an OLE2 compound document")
        self.data = data
        shift = struct.unpack_from("<H", data, 0x1E)[0]
        if shift not in (9, 12):
            raise MsgError(f"unsupported sector shift {shift}")
        self.sector_size = 1 << shift
        self.mini_size = 1 << struct.unpack_from("<H", data, 0x20)[0]
        self.offset = self.sector_size
        self.cutoff = _u32(data, 0x38)
        self.fat = self._read_fat()
        self.mini_fat = self._read_mini_fat()
        self.entries = self._read_directory()
        self.root = next((entry for entry in self.entries if entry.kind == 5), None)
        self.mini_stream = b""
        if self.root is not None and self.root.size:
            self.mini_stream = self._read_chain(self.root.start, self.root.size)

    def _sector(self, number: int) -> bytes:
        if number >= MAX_SECTORS:
            raise MsgError("sector number out of range")
        start = self.offset + number * self.sector_size
        chunk = self.data[start : start + self.sector_size]
        if len(chunk) < self.sector_size:
            raise MsgError("truncated file")
        return chunk

    def _read_fat(self) -> list[int]:
        per_sector = self.sector_size // 4
        fat_sectors = [_u32(self.data, 0x4C + index * 4) for index in range(109)]
        difat = _u32(self.data, 0x44)
        guard = 0
        while difat not in (END_OF_CHAIN, FREE_SECT) and guard < MAX_SECTORS:
            block = self._sector(difat)
            fat_sectors.extend(_u32(block, index * 4) for index in range(per_sector - 1))
            difat = _u32(block, (per_sector - 1) * 4)
            guard += 1
        fat: list[int] = []
        for number in fat_sectors:
            if number in (FREE_SECT, END_OF_CHAIN):
                continue
            block = self._sector(number)
            fat.extend(_u32(block, index * 4) for index in range(per_sector))
        if not fat:
            raise MsgError("empty allocation table")
        return fat

    def _read_mini_fat(self) -> list[int]:
        start = _u32(self.data, 0x3C)
        count = _u32(self.data, 0x40)
        if start in (END_OF_CHAIN, FREE_SECT) or count == 0:
            return []
        raw = self._read_chain(start, count * self.sector_size)
        return [_u32(raw, index * 4) for index in range(len(raw) // 4)]

    def _chain(self, start: int, table: list[int]) -> list[int]:
        chain: list[int] = []
        number = start
        while number not in (END_OF_CHAIN, FREE_SECT):
            if number >= len(table) or len(chain) > MAX_SECTORS:
                raise MsgError("broken sector chain")
            chain.append(number)
            number = table[number]
        return chain

    def _read_chain(self, start: int, size: int) -> bytes:
        if start in (END_OF_CHAIN, FREE_SECT):
            return b""
        parts = [self._sector(number) for number in self._chain(start, self.fat)]
        return b"".join(parts)[:size]

    def _read_directory(self) -> list[DirEntry]:
        start = _u32(self.data, 0x30)
        raw = self._read_chain(start, self.sector_size * 128)
        entries = []
        for index in range(len(raw) // 128):
            chunk = raw[index * 128 : (index + 1) * 128]
            if chunk and chunk[0x42] in (1, 2, 5):
                entries.append(_dir_entry(chunk))
        return entries

    def stream(self, name: str) -> bytes:
        for entry in self.entries:
            if entry.name != name or entry.kind != 2:
                continue
            if entry.size < self.cutoff:
                chain = self._chain(entry.start, self.mini_fat)
                chunks = []
                for number in chain:
                    begin = number * self.mini_size
                    chunks.append(self.mini_stream[begin : begin + self.mini_size])
                return b"".join(chunks)[: entry.size]
            return self._read_chain(entry.start, entry.size)
        return b""


def _decode_property(raw: bytes, prop_type: str) -> str:
    if not raw:
        return ""
    if prop_type == "001F":
        return raw.decode("utf-16-le", errors="replace").rstrip("\x00")
    if prop_type == "001E":
        for charset in ("cp1252", "gb18030", "utf-8"):
            try:
                return raw.decode(charset).rstrip("\x00")
            except UnicodeDecodeError:
                continue
        return raw.decode("latin-1", errors="replace").rstrip("\x00")
    return ""


def _filetime(raw: bytes) -> str:
    if len(raw) < 8:
        return ""
    ticks = struct.unpack_from("<Q", raw, 0)[0]
    if not ticks:
        return convention_default_date()
    moment = datetime(1601, 1, 1, tzinfo=UTC) + timedelta(microseconds=ticks // 10)
    return moment.strftime("%a, %d %b %Y %H:%M:%S +0000")


def convention_default_date() -> str:
    return ""


def _find(compound: _Compound, prop: str, types: tuple[str, ...]) -> str:
    for prop_type in types:
        raw = compound.stream(f"__substg1.0_{prop}{prop_type}")
        if raw:
            decoded = _decode_property(raw, prop_type)
            if decoded:
                return decoded
    return ""


def read_msg(data: bytes) -> MsgMessage:
    compound = _Compound(data)
    body = _find(compound, "1000", ("001F", "001E"))
    html = _find(compound, PROP_HTML, ("001F", "001E"))
    if not body and not html:
        raise MsgError("no message body property in this .msg")
    return MsgMessage(
        subject=_find(compound, PROP_SUBJECT, ("001F", "001E")),
        sender=_find(compound, PROP_SENDER, ("001F", "001E")),
        date=_filetime(compound.stream(f"__substg1.0_{PROP_DATE}0040")),
        body=body,
        html=html,
        headers=_find(compound, PROP_HEADERS, ("001F", "001E")),
    )


def is_msg(data: bytes) -> bool:
    return data[:8] == MAGIC
