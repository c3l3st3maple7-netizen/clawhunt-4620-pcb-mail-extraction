"""Build a minimal but spec-shaped Outlook ``.msg`` file for the test set.

The delivered extractor reads ``.msg`` with its own OLE2 parser, and a test
needs a file to point it at.  This writer produces a version-3 compound file
with the MAPI Unicode property streams the reader looks for
(``__substg1.0_0037001F`` subject, ``__substg1.0_1000001F`` body,
``__substg1.0_0C1F001F`` sender, ``__substg1.0_0E060040`` submit time) held in
the root mini stream.  It is a test helper, not part of the extractor.
"""

from __future__ import annotations

import struct
from datetime import UTC, datetime

SECTOR = 512
MINI = 64
END = 0xFFFFFFFE
FREE = 0xFFFFFFFF
FATSECT = 0xFFFFFFFD


def _utf16(text: str) -> bytes:
    return text.encode("utf-16-le") + b"\x00\x00"


def _filetime(moment: datetime) -> bytes:
    base = datetime(1601, 1, 1, tzinfo=UTC)
    ticks = int((moment - base).total_seconds() * 10_000_000)
    return struct.pack("<Q", ticks)


def build_msg(subject: str, sender: str, body: str, moment: datetime) -> bytes:
    streams: list[tuple[str, bytes]] = [
        ("__substg1.0_0037001F", _utf16(subject)),
        ("__substg1.0_0C1F001F", _utf16(sender)),
        ("__substg1.0_1000001F", _utf16(body)),
        ("__substg1.0_0E060040", _filetime(moment)),
    ]

    mini = bytearray()
    starts: list[int] = []
    mini_fat: list[int] = []
    for _name, payload in streams:
        start = len(mini) // MINI
        starts.append(start)
        chunks = (len(payload) + MINI - 1) // MINI
        for index in range(chunks):
            mini_fat.append(start + index + 1 if index + 1 < chunks else END)
        mini.extend(payload)
        mini.extend(b"\x00" * (chunks * MINI - len(payload)))
    mini_sectors = len(mini) // MINI

    dir_entries = 1 + len(streams)
    dir_sectors = (dir_entries * 128 + SECTOR - 1) // SECTOR
    mini_fat_sectors = max(1, (mini_sectors * 4 + SECTOR - 1) // SECTOR)
    mini_data_sectors = (len(mini) + SECTOR - 1) // SECTOR

    dir_start = 1
    mini_fat_start = dir_start + dir_sectors
    mini_data_start = mini_fat_start + mini_fat_sectors
    total = mini_data_start + mini_data_sectors

    fat: list[int] = [FATSECT]
    for index in range(dir_start, dir_start + dir_sectors):
        fat.append(index + 1 if index + 1 < dir_start + dir_sectors else END)
    for index in range(mini_fat_start, mini_fat_start + mini_fat_sectors):
        fat.append(index + 1 if index + 1 < mini_fat_start + mini_fat_sectors else END)
    for index in range(mini_data_start, total):
        fat.append(index + 1 if index + 1 < total else END)
    while len(fat) < SECTOR // 4:
        fat.append(FREE)

    header = bytearray(SECTOR)
    header[0:8] = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
    struct.pack_into("<H", header, 0x18, 0x003E)
    struct.pack_into("<H", header, 0x1A, 0x0003)
    struct.pack_into("<H", header, 0x1C, 0xFFFE)
    struct.pack_into("<H", header, 0x1E, 9)
    struct.pack_into("<H", header, 0x20, 6)
    struct.pack_into("<I", header, 0x2C, 1)
    struct.pack_into("<I", header, 0x30, dir_start)
    struct.pack_into("<I", header, 0x38, 4096)
    struct.pack_into("<I", header, 0x3C, mini_fat_start)
    struct.pack_into("<I", header, 0x40, mini_fat_sectors)
    struct.pack_into("<I", header, 0x44, END)
    struct.pack_into("<I", header, 0x48, 0)
    for index in range(1, 109):
        struct.pack_into("<I", header, 0x48 + index * 4, FREE)

    def entry(name: str, kind: int, child: int, right: int, start: int, size: int) -> bytes:
        raw = bytearray(128)
        encoded = name.encode("utf-16-le") + b"\x00\x00"
        raw[0 : len(encoded)] = encoded
        struct.pack_into("<H", raw, 0x40, len(encoded))
        raw[0x42] = kind
        raw[0x43] = 1
        struct.pack_into("<I", raw, 0x44, FREE)
        struct.pack_into("<I", raw, 0x48, right)
        struct.pack_into("<I", raw, 0x4C, child)
        struct.pack_into("<I", raw, 0x74, start)
        struct.pack_into("<I", raw, 0x78, size)
        return bytes(raw)

    directory = bytearray()
    directory += entry("Root Entry", 5, 1, FREE, mini_data_start, len(mini))
    for index, (name, payload) in enumerate(streams):
        right = 2 + index if index + 1 < len(streams) else FREE
        directory += entry(name, 2, FREE, right, starts[index], len(payload))
    directory += b"\x00" * (dir_sectors * SECTOR - len(directory))

    mini_fat_raw = bytearray()
    for value in mini_fat:
        mini_fat_raw += struct.pack("<I", value)
    mini_fat_raw += b"\xff" * (mini_fat_sectors * SECTOR - len(mini_fat_raw))

    fat_raw = bytearray()
    for value in fat[: SECTOR // 4]:
        fat_raw += struct.pack("<I", value)

    body_data = bytes(mini) + b"\x00" * (mini_data_sectors * SECTOR - len(mini))
    blob = bytes(header) + bytes(fat_raw) + bytes(directory) + bytes(mini_fat_raw) + body_data
    if total != len(blob) // SECTOR - 1:
        raise AssertionError("sector accounting mismatch")
    return blob
