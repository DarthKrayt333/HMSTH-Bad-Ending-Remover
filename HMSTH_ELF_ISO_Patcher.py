#!/usr/bin/env python3
"""
HMSTH Bad Ending Remover v1.1.0
By DarthKrayt333
Standalone patcher for Harvest Moon: Save The Homeland (PS2/SLUS-20251).
Removes: 1-year cap, bad ending, Winter->Spring transition crash,
the Spring 1 (hour 0-5) scene/loader bug and freeze after waiting
through midnight on Winter 30 without sleeping, and the forced 5 AM
auto-sleep (with the day music fix: no wrong music, no lag at 6 AM).
Full support: ELF, ISO (2048), BIN (2352 with sector-aware I/O)
Custom icon integration for window/taskbar/exe
"""
import os
import sys
import struct
import shutil
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from datetime import datetime

VERSION = "1.1.0"

PATCHES = [
    (0x0017800C,
     struct.pack("<I", 0x1000002B),
     "Remove 1-year cap / Skip Y2W30 bad-end gate"),
    (0x00178040,
     struct.pack("<I", 0x00000000),
     "NOP bad-end cutscene call (safety)"),
    (0x001A1CE4,
     struct.pack("<I", 0x30420003),
     "Season wrap #1: sleep first rollover"),
    (0x001A1E24,
     struct.pack("<I", 0x30420003),
     "Season wrap #2: sleep Winter->Spring path"),
]


def _w(addr, old, new, *alts):
    """Table entry: (addr, accepted old words, new word).
    Each old word may be the original code or an earlier build."""
    olds = tuple(struct.pack("<I", v) for v in (old,) + alts)
    return (addr, olds, struct.pack("<I", new))


def table_status(patcher, table, guards=()):
    """Returns (todo, done, bad): addresses holding old code, addresses
    already holding the new code, and (addr, current_bytes) for anything
    else. Guard words that differ are reported in bad."""
    todo, done, bad = [], [], []

    def rd(addr):
        cur = patcher.read_ps2(addr, 4)
        if cur is None or len(cur) != 4:
            return None
        return bytes(cur)

    for addr, val in guards:
        cur = rd(addr)
        if cur != struct.pack("<I", val):
            bad.append((addr, cur))
    for addr, olds, new_b in table:
        cur = rd(addr)
        if cur == new_b:
            done.append(addr)
        elif cur is not None and cur in olds:
            todo.append(addr)
        else:
            bad.append((addr, cur))
    return todo, done, bad


# ==============================================================
# SPRING 1 MIDNIGHT FIX (93 words)
# At day 1 / hour < 6 the game looks up the PREVIOUS season as
# (season - 1) = -1 on Spring 1.
#  A) 11 loader sites: the previous season is clamped to Spring
#     (R - (R != 0)).
#  B) 60-word block at 0x150314: if the spring entity has an empty
#     record (this froze the game), the winter entity is used.
#  C) 11 words kept from the earlier fix.
# Each word is only written when it holds the original code, the
# earlier fix or the new code; if any word holds something else,
# the whole fix is skipped.
# ==============================================================
# site, R (season reg), D (dest reg),
# original +4, original +8, earlier fix +4, earlier fix +8
_SPRING_SITES = [
    (0x14D240, 2, 17, 0x304200FF, 0x2451FFFF, 0x24420003, 0x30510003),
    (0x14D278, 4,  2, 0x308200FF, 0x2442FFFF, 0x24820003, 0x30420003),
    (0x14D298, 2, 17, 0x304200FF, 0x2451FFFF, 0x24420003, 0x30510003),
    (0x14D2BC, 2, 17, 0x304200FF, 0x2451FFFF, 0x24420003, 0x30510003),
    (0x14D740, 2,  2, 0x304400FF, 0x2482FFFF, 0x24440003, 0x30820003),
    (0x14D7C4, 2,  2, 0x304300FF, 0x2462FFFF, 0x24430003, 0x30620003),
    (0x14D8C8, 2,  2, 0x304400FF, 0x2482FFFF, 0x24440003, 0x30820003),
    (0x14D94C, 3,  2, 0x306200FF, 0x2442FFFF, 0x24620003, 0x30420003),
    (0x14EC2C, 2,  2, 0x304200FF, 0x2442FFFF, 0x24420003, 0x30420003),
    (0x1B6298, 2,  2, 0x304200FF, 0x2442FFFF, 0x24420003, 0x30420003),
    (0x1B631C, 2,  2, 0x304200FF, 0x2442FFFF, 0x24420003, 0x30420003),
]

SPRING_B_ADDR = 0x00150314

SPRING_B_OLD = [
    0x9022A2F7, 0x304300FF, 0x24020003, 0x14620038,
    0x00000000, 0x3C010086, 0x9022A2F6, 0x304300FF,
    0x24020001, 0x14620011, 0x00000000, 0x3C010086,
    0x9022A2F5, 0x304200FF, 0x28410006, 0x1020000B,
    0x00000000, 0x93A20060, 0x304300FF, 0x3C020024,
    0x244226B0, 0x00431021, 0x90420000, 0x304200FF,
    0x3050FFFF, 0x1000002A, 0x00000000, 0x93A20060,
    0x304300FF, 0x2402000A, 0x14620005, 0x00000000,
    0x24020056, 0x3050FFFF, 0x10000021, 0x00000000,
    0x93A20060, 0x304300FF, 0x2402000B, 0x10620006,
    0x00000000, 0x93A20060, 0x304300FF, 0x2402000C,
    0x14620005, 0x00000000, 0x24020057, 0x3050FFFF,
    0x10000013, 0x00000000, 0x93A20060, 0x304300FF,
    0x3C020024, 0x244226B0, 0x00431021, 0x90420000,
    0x304200FF, 0x3050FFFF, 0x10000009, 0x00000000,
]

SPRING_B_NEW = [
    0x93A30060, 0x3C010024, 0x242126B0, 0x00230821,
    0x90300000, 0x3C010086, 0x8C22A2F4, 0x00021202,
    0x2448FF00, 0x2D080006, 0x1500001B, 0x00000000,
    0x00024402, 0x24090003, 0x1509002D, 0x00000000,
    0x3048FFFF, 0x2508FF00, 0x2D080006, 0x15000028,
    0x00000000, 0x2408000A, 0x14680005, 0x00000000,
    0x24020056, 0x3050FFFF, 0x10000029, 0x00000000,
    0x2408000B, 0x10680004, 0x00000000, 0x2408000C,
    0x1468001B, 0x00000000, 0x24020057, 0x3050FFFF,
    0x1000001F, 0x00000000, 0x26020001, 0x00024180,
    0x000848C0, 0x01284823, 0x3C010026, 0x8C287650,
    0x01284821, 0x952901A4, 0x3408FFFF, 0x1528000C,
    0x00000000, 0x1000FFE3, 0x00000000, 0x00000000,
    0x00000000, 0x00000000, 0x00000000, 0x00000000,
    0x00000000, 0x00000000, 0x00000000, 0x00000000,
]
assert len(SPRING_B_OLD) == 60 and len(SPRING_B_NEW) == 60

SPRING_FIX = []
for _site, _r, _d, _o1, _o2, _a1, _a2 in _SPRING_SITES:
    SPRING_FIX.append(_w(_site + 4, _o1, 0x0000082B | (_r << 16), _a1))      # sltu at,zero,R
    SPRING_FIX.append(_w(_site + 8, _o2,
                         (_r << 21) | (1 << 16) | (_d << 11) | 0x23, _a2))   # subu D,R,at
SPRING_FIX += [
    _w(0x0014DF7C, 0x2462FFFF, 0x24620003),
    _w(0x0014DF80, 0xA3A2011D, 0x30420003),
    _w(0x0014DF84, 0x2402001E, 0xA3A2011D),
    _w(0x0014DF88, 0xA3A2011E, 0x2402001E),
    _w(0x0014DF90, 0x00000000, 0xA3A2011E),
    _w(0x00150928, 0x2603FFFF, 0x26030003),
    _w(0x0015092C, 0x307000FF, 0x30700003),
    _w(0x001838C4, 0x2602FFFF, 0x26020003),
    _w(0x001838C8, 0x305000FF, 0x30500003),
    _w(0x001AABA8, 0x2482FFFF, 0x24820003),
    _w(0x001AABAC, 0x3C010086, 0x30420003),
]
for _i in range(60):
    SPRING_FIX.append(_w(SPRING_B_ADDR + 4 * _i, SPRING_B_OLD[_i], SPRING_B_NEW[_i]))
assert len(SPRING_FIX) == 93


def spring_status(patcher):
    return table_status(patcher, SPRING_FIX)


# ==============================================================
# NO 5 AM AUTO-SLEEP + BGM FIX (71 words)
#  - 0x161CF4 = 10000038 removes the 5 AM auto-sleep
#  - hook 0x161B64 -> cave 0x161CFC: the day music restarts at 6:00
#  - hook 0x219CC4 -> cave 0x161D90: at scene load (hours 0-5 /
#    evening) builds the daytime music layout
#  - block at 0x25C000 (13 words, originally zero): at 1 AM the
#    scene music is reloaded once (the new day's tracks), so nothing
#    has to load at 6:00 (no lag, right music after a season change)
# The caves live in the dead 5 AM block that the no-sleep branch
# skips. Each word is only written when it holds the expected
# original code (or the earlier 58-word test build); if any word or
# guard holds something else, the whole fix is skipped.
# ==============================================================
BGM_GUARDS = [
    (0x00161B68, 0x304200FF),
    (0x00219CC8, 0x3063FFFF),
    (0x00219CCC, 0x3C010086),
    (0x00219A60, 0x27BDFFB0),
]

BGM_CAVE = 0x00161CFC

# original words from 0x161CFC (52 code words + 0x161DCC/D0/D4)
BGM_CAVE_OLD = [
    0x97828860, 0x3043FFFF, 0x24020013, 0x14620019,
    0x00000000, 0x24040026, 0x0C0863F0, 0x00000000,
    0x24040028, 0x0C0863F0, 0x00000000, 0x24040029,
    0x0C0863F0, 0x00000000, 0x2404002A, 0x0C0863F0,
    0x00000000, 0x2404002B, 0x0C0863F0, 0x00000000,
    0x2404002D, 0x0C0863F0, 0x00000000, 0x2404002E,
    0x0C0863F0, 0x00000000, 0x2404002F, 0x0C0863F0,
    0x00000000, 0x70002628, 0x0C049994, 0x00000000,
    0x70002628, 0x0C0499A8, 0x00000000, 0x3C010086,
    0x9022A2F5, 0xA3828990, 0x3C010086, 0x9022A2F4,
    0xA3828991, 0x9782885C, 0x34420001, 0xA782885C,
    0x24040014, 0x0C0579DC, 0x00000000, 0xA7808860,
    0x0C0584C4, 0x00000000, 0x2404001E, 0x0C059CCC,
    0x00000000, 0x0C0869E0, 0x00000000,
]

# 37-word 6 AM cave + 18-word preload cave (starts at 0x161D90).
# These are the words of the earlier 58-word build.
BGM_CAVE_NEW = [
    0x27BDFFC0, 0xFFBF0000, 0xFFA40008, 0xFFA50010,
    0xFFA60018, 0xFFA70020, 0x3C010086, 0x9022A2F5,
    0x24030006, 0x14430013, 0x8C22F3AC, 0x30420001,
    0x14400010, 0x8C22F3CC, 0x30420001, 0x10400009,
    0x24040002, 0x00002821, 0x0C04BD10, 0x2406001E,
    0x3C010086, 0x8C23F3CC, 0x2402FFFE, 0x00621024,
    0xAC22F3CC, 0x0C086698, 0x93848B94, 0x0C086900,
    0x00000000, 0xDFBF0000, 0xDFA40008, 0xDFA50010,
    0xDFA60018, 0xDFA70020, 0x938289DC, 0x03E00008,
    0x27BD0040,
    0x1220000F, 0x97A40034, 0x3C010086, 0x8C23F3A0,
    0x1083000B, 0x8C22F3AC, 0x8C23F3CC, 0x00431025,
    0x14400007, 0x24050001, 0x0C0864E4, 0x24060004,
    0x97A4003A, 0x24050002, 0x0C0864E4, 0x24060001,
    0x08086732, 0x97A30036,
]
assert len(BGM_CAVE_OLD) == 55 and len(BGM_CAVE_NEW) == 55

# words of the cave that differ in the final 71-word build
BGM_CAVE_CHANGE = {
    8: 0x08097000,    # 0x161D1C: j 0x25C000 (was li v1,6)
    9: 0x00000000,    # 0x161D20: nop (was bne v0,v1)
    25: 0x00000000,   # 0x161D60: nop (reload now happens at 1 AM)
}

BGM_BLOCK_ADDR = 0x0025C000
BGM_BLOCK = [
    0x24030001, 0x10430007, 0x24030006, 0x10430003,
    0x00000000, 0x0805875C, 0x00000000, 0x08058749,
    0x00000000, 0x0C086698, 0x93848B94, 0x0805875C,
    0x00000000,
]
assert len(BGM_BLOCK) == 13

BGM_FIX = [
    _w(0x00161B64, 0x938289DC, 0x0C05873F),   # hook: 6 AM cave
    _w(0x00161CF4, 0x14620038, 0x10000038),   # no 5 AM auto-sleep
    _w(0x00219CC4, 0x97A30036, 0x08058764),   # hook: preload cave
]
for _i in range(len(BGM_CAVE_NEW)):
    if _i in BGM_CAVE_CHANGE:
        BGM_FIX.append(_w(BGM_CAVE + 4 * _i, BGM_CAVE_OLD[_i],
                          BGM_CAVE_CHANGE[_i], BGM_CAVE_NEW[_i]))
    else:
        BGM_FIX.append(_w(BGM_CAVE + 4 * _i, BGM_CAVE_OLD[_i], BGM_CAVE_NEW[_i]))
for _i in range(len(BGM_BLOCK)):
    BGM_FIX.append(_w(BGM_BLOCK_ADDR + 4 * _i, 0x00000000, BGM_BLOCK[_i]))
assert len(BGM_FIX) == 71


def bgm_status(patcher):
    return table_status(patcher, BGM_FIX, BGM_GUARDS)


# ==============================================================
# ICON HELPER
# ==============================================================
def get_icon_path():
    """
    Find icon.ico whether running as .py script or bundled .exe.
    Returns full path to icon.ico or None if not found.
    """
    if hasattr(sys, '_MEIPASS'):
        path = os.path.join(sys._MEIPASS, 'icon.ico')
        if os.path.exists(path):
            return path
    if hasattr(sys, 'frozen'):
        script_dir = os.path.dirname(sys.executable)
    else:
        script_dir = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(script_dir, 'icon.ico')
    if os.path.exists(path):
        return path
    path = os.path.join(os.getcwd(), 'icon.ico')
    if os.path.exists(path):
        return path
    return None


# ==============================================================
# SECTOR FORMAT
# ==============================================================
class SectorFormat:
    def __init__(self, sector_size, data_size, data_offset):
        self.sector_size = sector_size
        self.data_size = data_size
        self.data_offset = data_offset

    def logical_to_physical(self, sector_start_lba, logical_offset):
        sector_in_file = logical_offset // self.data_size
        offset_in_sector_data = logical_offset % self.data_size
        absolute_lba = sector_start_lba + sector_in_file
        physical_pos = (absolute_lba * self.sector_size) + self.data_offset + offset_in_sector_data
        return physical_pos

    def read_logical(self, disc_data, sector_start_lba, logical_offset, length):
        result = bytearray()
        remaining = length
        current_logical = logical_offset
        while remaining > 0:
            offset_in_sector = current_logical % self.data_size
            can_read = min(remaining, self.data_size - offset_in_sector)
            physical_pos = self.logical_to_physical(sector_start_lba, current_logical)
            if physical_pos + can_read > len(disc_data):
                break
            result.extend(disc_data[physical_pos:physical_pos + can_read])
            current_logical += can_read
            remaining -= can_read
        return bytes(result)

    def write_logical(self, file_path, sector_start_lba, logical_offset, data, mirror=None):
        remaining = len(data)
        current_logical = logical_offset
        data_pos = 0
        with open(file_path, "r+b") as f:
            while remaining > 0:
                offset_in_sector = current_logical % self.data_size
                can_write = min(remaining, self.data_size - offset_in_sector)
                physical_pos = self.logical_to_physical(sector_start_lba, current_logical)
                f.seek(physical_pos)
                f.write(data[data_pos:data_pos + can_write])
                # keep the in-memory copy in sync (no re-read of the whole disc)
                if mirror is not None and physical_pos + can_write <= len(mirror):
                    mirror[physical_pos:physical_pos + can_write] = data[data_pos:data_pos + can_write]
                current_logical += can_write
                data_pos += can_write
                remaining -= can_write


FORMAT_2048 = SectorFormat(sector_size=2048, data_size=2048, data_offset=0)
FORMAT_2352_MODE1 = SectorFormat(sector_size=2352, data_size=2048, data_offset=16)
FORMAT_2352_MODE2 = SectorFormat(sector_size=2352, data_size=2048, data_offset=24)


def detect_disc_format(data):
    formats_to_test = [
        (FORMAT_2048, 16 * 2048),
        (FORMAT_2352_MODE2, 16 * 2352),
        (FORMAT_2352_MODE1, 16 * 2352),
    ]
    for fmt, sector_start in formats_to_test:
        check_pos = sector_start + fmt.data_offset + 1
        if check_pos + 5 <= len(data):
            if data[check_pos:check_pos+5] == b"CD001":
                return fmt
    sync_pattern = bytes([0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF,
                          0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x00])
    if data[:12] == sync_pattern:
        return FORMAT_2352_MODE2
    return FORMAT_2048


# ==============================================================
# ELF PARSER
# ==============================================================
class ELFParser:
    def __init__(self, elf_data):
        self.data = elf_data
        self.segments = []
        self.is_elf = False
        self.parse()

    def parse(self):
        if len(self.data) < 4 or self.data[:4] != b"\x7fELF":
            return
        self.is_elf = True
        e_phoff = struct.unpack("<I", self.data[0x1C:0x20])[0]
        e_phentsize = struct.unpack("<H", self.data[0x2A:0x2C])[0]
        e_phnum = struct.unpack("<H", self.data[0x2C:0x2E])[0]
        for i in range(e_phnum):
            ph_start = e_phoff + i * e_phentsize
            if ph_start + 24 > len(self.data):
                break
            p_type = struct.unpack("<I", self.data[ph_start:ph_start+4])[0]
            p_offset = struct.unpack("<I", self.data[ph_start+4:ph_start+8])[0]
            p_vaddr = struct.unpack("<I", self.data[ph_start+8:ph_start+12])[0]
            p_filesz = struct.unpack("<I", self.data[ph_start+16:ph_start+20])[0]
            p_memsz = struct.unpack("<I", self.data[ph_start+20:ph_start+24])[0]
            if p_type == 1:
                self.segments.append({
                    'file_offset': p_offset,
                    'vaddr': p_vaddr,
                    'filesz': p_filesz,
                    'memsz': p_memsz,
                })

    def ps2_to_elf_offset(self, ps2_addr):
        for seg in self.segments:
            if seg['vaddr'] <= ps2_addr < seg['vaddr'] + seg['filesz']:
                return seg['file_offset'] + (ps2_addr - seg['vaddr'])
        return None

    def get_segment_info(self):
        info = []
        for i, seg in enumerate(self.segments):
            info.append(
                f"Segment {i}: file_offset=0x{seg['file_offset']:X}, "
                f"vaddr=0x{seg['vaddr']:08X}, "
                f"filesz={seg['filesz']}, memsz={seg['memsz']}"
            )
        return info


# ==============================================================
# DISC LOCATOR
# ==============================================================
class DiscLocator:
    def __init__(self, data, sector_format):
        self.data = data
        self.fmt = sector_format
        self.slus_lba = None
        self.slus_size = None

    def find_slus(self):
        result = self._try_iso9660()
        if result is not None:
            self.slus_lba, self.slus_size = result
            return True, "iso9660"
        result = self._try_sector_scan()
        if result is not None:
            self.slus_lba = result
            return True, "sector_scan"
        return False, None

    def _read_sector_data(self, lba, offset_in_sector=0, length=None):
        if length is None:
            length = self.fmt.data_size - offset_in_sector
        physical_pos = (lba * self.fmt.sector_size) + self.fmt.data_offset + offset_in_sector
        if physical_pos + length > len(self.data):
            return None
        return self.data[physical_pos:physical_pos + length]

    def _try_iso9660(self):
        try:
            pvd = self._read_sector_data(16)
            if pvd is None or pvd[0] != 1 or pvd[1:6] != b"CD001":
                return None
            root_record = pvd[156:190]
            root_lba = struct.unpack("<I", root_record[2:6])[0]
            root_size = struct.unpack("<I", root_record[10:14])[0]
            root_data = bytearray()
            sectors_to_read = (root_size + 2047) // 2048
            for i in range(sectors_to_read):
                sec = self._read_sector_data(root_lba + i)
                if sec is None:
                    break
                root_data.extend(sec)
            root_data = bytes(root_data[:root_size])
            offset = 0
            while offset < len(root_data):
                entry_len = root_data[offset]
                if entry_len == 0:
                    offset = ((offset // 2048) + 1) * 2048
                    if offset >= len(root_data):
                        break
                    continue
                if offset + entry_len > len(root_data):
                    break
                entry = root_data[offset:offset+entry_len]
                if len(entry) < 33:
                    offset += entry_len
                    continue
                name_len = entry[32]
                if name_len > 0 and 33 + name_len <= len(entry):
                    name = entry[33:33+name_len].decode('ascii', errors='ignore')
                    if ';' in name:
                        name = name.split(';')[0]
                    if ('SLUS_202.51' in name.upper() or
                        'SLUS_20251' in name.upper() or
                        'SLUS-20251' in name.upper()):
                        file_lba = struct.unpack("<I", entry[2:6])[0]
                        file_size = struct.unpack("<I", entry[10:14])[0]
                        return (file_lba, file_size)
                offset += entry_len
            return None
        except:
            return None

    def _try_sector_scan(self):
        total_sectors = len(self.data) // self.fmt.sector_size
        for lba in range(total_sectors):
            sector_data = self._read_sector_data(lba, 0, 32)
            if sector_data and sector_data[:4] == b"\x7fELF":
                if len(sector_data) >= 0x1C:
                    e_machine = struct.unpack("<H", sector_data[0x12:0x14])[0]
                    e_entry = struct.unpack("<I", sector_data[0x18:0x1C])[0]
                    if e_machine == 0x08 and 0x00100000 <= e_entry <= 0x00200000:
                        return lba
        return None

    def extract_slus_bytes(self, max_size=2_000_000):
        if self.slus_lba is None:
            return None
        size = self.slus_size if self.slus_size else max_size
        return self.fmt.read_logical(self.data, self.slus_lba, 0, size)


# ==============================================================
# UNIFIED PATCHER
# ==============================================================
class Patcher:
    def __init__(self, file_path):
        self.file_path = file_path
        self.data = None
        self.file_type = "unknown"
        self.fmt = None
        self.slus_lba = 0
        self.elf_parser = None
        self.is_disc = False

    def load(self):
        # bytearray so writes can be mirrored in memory without re-reading
        size = os.path.getsize(self.file_path)
        self.data = bytearray(size)
        with open(self.file_path, "rb") as f:
            f.readinto(self.data)
        if self.data[:4] == b"\x7fELF":
            self.file_type = "ELF"
            self.is_disc = False
            self.elf_parser = ELFParser(self.data)
            return True, "ELF file detected"
        self.is_disc = True
        self.fmt = detect_disc_format(self.data)
        if self.fmt.sector_size == 2048:
            self.file_type = "ISO (2048 byte sectors)"
        elif self.fmt.data_offset == 24:
            self.file_type = "BIN (2352 byte sectors, Mode 2 Form 1)"
        else:
            self.file_type = "BIN (2352 byte sectors, Mode 1)"
        locator = DiscLocator(self.data, self.fmt)
        found, method = locator.find_slus()
        if not found:
            return False, f"SLUS_202.51 not found in {self.file_type}"
        self.slus_lba = locator.slus_lba
        slus_bytes = locator.extract_slus_bytes()
        if not slus_bytes or slus_bytes[:4] != b"\x7fELF":
            return False, f"SLUS at LBA {self.slus_lba} but content is not ELF"
        self.elf_parser = ELFParser(slus_bytes)
        return True, (
            f"{self.file_type} detected. "
            f"SLUS at LBA {self.slus_lba} (physical offset 0x{self.slus_lba * self.fmt.sector_size:X}, "
            f"method: {method})"
        )

    def get_physical_offset(self, ps2_addr):
        if not self.elf_parser or not self.elf_parser.is_elf:
            return None
        elf_offset = self.elf_parser.ps2_to_elf_offset(ps2_addr)
        if elf_offset is None:
            return None
        if not self.is_disc:
            return elf_offset
        else:
            return self.fmt.logical_to_physical(self.slus_lba, elf_offset)

    def read_ps2(self, ps2_addr, size):
        if not self.elf_parser or not self.elf_parser.is_elf:
            return None
        elf_offset = self.elf_parser.ps2_to_elf_offset(ps2_addr)
        if elf_offset is None:
            return None
        if not self.is_disc:
            return bytes(self.data[elf_offset:elf_offset+size])
        else:
            return self.fmt.read_logical(self.data, self.slus_lba, elf_offset, size)

    def write_ps2(self, ps2_addr, data):
        if not self.elf_parser or not self.elf_parser.is_elf:
            raise Exception("ELF parser not initialized")
        elf_offset = self.elf_parser.ps2_to_elf_offset(ps2_addr)
        if elf_offset is None:
            raise Exception(f"PS2 address 0x{ps2_addr:08X} not mapped to file")
        if not self.is_disc:
            with open(self.file_path, "r+b") as f:
                f.seek(elf_offset)
                f.write(data)
            self.data[elf_offset:elf_offset+len(data)] = data
            return elf_offset
        else:
            # writes the file and updates self.data in place
            self.fmt.write_logical(self.file_path, self.slus_lba, elf_offset, data, self.data)
            return self.fmt.logical_to_physical(self.slus_lba, elf_offset)


# ==============================================================
# GUI
# ==============================================================
class PatcherApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"HMSTH Patcher v{VERSION} - by DarthKrayt333")
        self.root.geometry("950x920")
        self.root.configure(bg="#1e1e1e")
        self.icon_path = get_icon_path()
        if self.icon_path:
            try:
                self.root.iconbitmap(self.icon_path)
            except Exception as e:
                print(f"Could not set icon: {e}")
        self.target_file = None
        self.patcher = None
        self.setup_ui()

    def setup_ui(self):
        header = tk.Frame(self.root, bg="#2d2d2d", height=120)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text="HMSTH Bad Ending Remover",
                font=("Arial", 18, "bold"),
                bg="#2d2d2d", fg="#4CAF50").pack(pady=2)
        tk.Label(header, text="ELF/ISO/BIN Patcher",
                font=("Arial", 10),
                bg="#2d2d2d", fg="#4CAF50").pack()
        tk.Label(header, text=f"HMSTH Bad Ending Remover v{VERSION} - by DarthKrayt333",
                 font=("Arial", 9),
                 bg="#2d2d2d", fg="#888888").pack()
        tk.Label(header,
                text="Remove 1-year cap + bad ending + season fix + Spring 1 midnight fix "
                     "+ no 5 AM auto-sleep / 6 AM music fix (ELF/ISO/BIN)",
                font=("Arial", 9, "italic"),
                bg="#2d2d2d", fg="#66BB6A").pack(pady=(2, 5))

        file_frame = tk.LabelFrame(self.root, text=" Target File ",
                                    bg="#1e1e1e", fg="white",
                                    font=("Arial", 10, "bold"))
        file_frame.pack(fill="x", padx=10, pady=10)
        self.file_lbl = tk.Label(file_frame, text="No file selected",
                                  bg="#1e1e1e", fg="#888888",
                                  font=("Consolas", 9), anchor="w",
                                  wraplength=900, justify="left")
        self.file_lbl.pack(fill="x", padx=10, pady=8)
        btn_frame_1 = tk.Frame(file_frame, bg="#1e1e1e")
        btn_frame_1.pack(fill="x", padx=10, pady=(5, 2))
        tk.Label(btn_frame_1, text="Select file type:",
                 bg="#1e1e1e", fg="white",
                 font=("Arial", 9, "bold")).pack(side="left", padx=(0, 10))
        tk.Button(btn_frame_1, text="SLUS_202.51 (ELF)",
                  bg="#2196F3", fg="white",
                  font=("Arial", 10, "bold"),
                  command=self.select_elf,
                  width=20, height=1,
                  relief="raised", bd=2).pack(side="left", padx=3)
        tk.Button(btn_frame_1, text="ISO File",
                  bg="#4CAF50", fg="white",
                  font=("Arial", 10, "bold"),
                  command=self.select_iso,
                  width=15, height=1,
                  relief="raised", bd=2).pack(side="left", padx=3)
        tk.Button(btn_frame_1, text="BIN File",
                  bg="#FF5722", fg="white",
                  font=("Arial", 10, "bold"),
                  command=self.select_bin,
                  width=15, height=1,
                  relief="raised", bd=2).pack(side="left", padx=3)
        tk.Button(btn_frame_1, text="Any File",
                  bg="#607D8B", fg="white",
                  font=("Arial", 10, "bold"),
                  command=self.select_any,
                  width=15, height=1,
                  relief="raised", bd=2).pack(side="left", padx=3)

        patch_frame = tk.LabelFrame(self.root, text=" Patches ",
                                     bg="#1e1e1e", fg="white",
                                     font=("Arial", 10, "bold"))
        patch_frame.pack(fill="x", padx=10, pady=5)
        self.patch_vars = []
        for addr, new_bytes, desc in PATCHES:
            var = tk.IntVar(value=1)
            self.patch_vars.append(var)
            new_val = struct.unpack("<I", new_bytes)[0]
            cb = tk.Checkbutton(patch_frame,
                                 text=f"  0x{addr:08X} = 0x{new_val:08X}  |  {desc}",
                                 variable=var,
                                 bg="#1e1e1e", fg="white",
                                 selectcolor="#333333",
                                 font=("Consolas", 9),
                                 activebackground="#2d2d2d",
                                 activeforeground="white",
                                 anchor="w")
            cb.pack(fill="x", padx=10, pady=2)
        self.spring_var = tk.IntVar(value=1)
        tk.Checkbutton(patch_frame,
                       text=f"  Spring 1 midnight fix ({len(SPRING_FIX)} words)  |  "
                            f"no scene/loader bug or freeze after waiting through midnight on Winter 30",
                       variable=self.spring_var,
                       bg="#1e1e1e", fg="white",
                       selectcolor="#333333",
                       font=("Consolas", 9),
                       activebackground="#2d2d2d",
                       activeforeground="white",
                       anchor="w").pack(fill="x", padx=10, pady=2)
        self.bgm_var = tk.IntVar(value=1)
        tk.Checkbutton(patch_frame,
                       text=f"  No 5 AM auto-sleep + BGM 6 AM music fix ({len(BGM_FIX)} words)  |  "
                            f"no forced trip home at 5 AM, right music + no lag at 6 AM",
                       variable=self.bgm_var,
                       bg="#1e1e1e", fg="white",
                       selectcolor="#333333",
                       font=("Consolas", 9),
                       activebackground="#2d2d2d",
                       activeforeground="white",
                       anchor="w").pack(fill="x", padx=10, pady=2)

        opt_frame = tk.Frame(self.root, bg="#1e1e1e")
        opt_frame.pack(fill="x", padx=15, pady=5)
        self.backup_var = tk.IntVar(value=1)
        tk.Checkbutton(opt_frame, text="Create backup (.bak) before patching",
                       variable=self.backup_var,
                       bg="#1e1e1e", fg="white",
                       selectcolor="#333333",
                       font=("Arial", 9),
                       activebackground="#1e1e1e",
                       activeforeground="white").pack(anchor="w")

        action_frame = tk.Frame(self.root, bg="#1e1e1e")
        action_frame.pack(fill="x", padx=10, pady=10)
        tk.Button(action_frame, text="ANALYZE FILE",
                  bg="#FF9800", fg="white",
                  font=("Arial", 11, "bold"),
                  command=self.analyze_file,
                  width=15, height=2).pack(side="left", padx=5)
        tk.Button(action_frame, text="APPLY PATCHES",
                  bg="#4CAF50", fg="white",
                  font=("Arial", 11, "bold"),
                  command=self.apply_patches,
                  width=15, height=2).pack(side="left", padx=5)
        tk.Button(action_frame, text="VERIFY PATCHED",
                  bg="#03A9F4", fg="white",
                  font=("Arial", 11, "bold"),
                  command=self.verify_patched,
                  width=15, height=2).pack(side="left", padx=5)
        tk.Button(action_frame, text="RESTORE BACKUP",
                  bg="#F44336", fg="white",
                  font=("Arial", 11, "bold"),
                  command=self.restore_backup,
                  width=15, height=2).pack(side="left", padx=5)

        log_frame = tk.LabelFrame(self.root, text=" Activity Log ",
                                   bg="#1e1e1e", fg="white",
                                   font=("Arial", 10, "bold"))
        log_frame.pack(fill="both", expand=True, padx=10, pady=5)
        self.log = scrolledtext.ScrolledText(log_frame,
                                              bg="#0d0d0d", fg="#00FF00",
                                              font=("Consolas", 9),
                                              height=15)
        self.log.pack(fill="both", expand=True, padx=5, pady=5)
        self.log_msg(f"HMSTH Bad Ending Remover v{VERSION} ready.")
        self.log_msg("Standalone patcher for Harvest Moon: Save The Homeland (PS2)")
        self.log_msg("Removes: 1-year cap, bad ending, Winter->Spring crash,")
        self.log_msg("the Spring 1 (hour 0-5) scene/loader bug and freeze after midnight,")
        self.log_msg("and the forced 5 AM auto-sleep (right music + no lag at 6 AM)")
        self.log_msg("")
        self.log_msg("Click one of the buttons above to select your file type:")
        self.log_msg("  [SLUS_202.51 (ELF)] - blue - for standalone ELF files")
        self.log_msg("  [ISO File]           - green - for standard ISO images")
        self.log_msg("  [BIN File]           - orange - for BIN images (2352 bytes/sector)")
        self.log_msg("  [Any File]           - gray - shows all files")

    def log_msg(self, msg):
        ts = datetime.now().strftime("%H:%M:%S")
        self.log.insert("end", f"[{ts}] {msg}\n")
        self.log.see("end")
        self.root.update()

    def _pick_file(self, title, filetypes):
        path = filedialog.askopenfilename(title=title, filetypes=filetypes)
        if path:
            self.target_file = path
            size = os.path.getsize(path)
            ext = os.path.splitext(path)[1].upper().lstrip('.')
            if not ext:
                ext = "FILE"
            self.file_lbl.config(
                text=f"[{ext}] {path}\n      Size: {size:,} bytes",
                fg="#4CAF50")
            self.log_msg("=" * 70)
            self.log_msg(f"Selected: {os.path.basename(path)}")

    def select_elf(self):
        self._pick_file("Select SLUS_202.51 ELF file",
            [("ELF files", "*.elf *.51"),
             ("SLUS files", "SLUS*"),
             ("All files", "*.*")])

    def select_iso(self):
        self._pick_file("Select ISO file",
            [("ISO files", "*.iso *.ISO"),
             ("All files", "*.*")])

    def select_bin(self):
        self._pick_file("Select BIN file",
            [("BIN files", "*.bin *.BIN"),
             ("All files", "*.*")])

    def select_any(self):
        self._pick_file("Select any file",
            [("All files", "*.*")])

    def analyze_file(self):
        if not self.target_file:
            messagebox.showwarning("No File", "Select a file first")
            return False
        self.log_msg("=" * 70)
        self.log_msg("ANALYZING FILE...")
        try:
            self.patcher = Patcher(self.target_file)
            ok, msg = self.patcher.load()
            self.log_msg(f"  {msg}")
            if not ok:
                messagebox.showerror("Error", msg)
                return False
            self.log_msg("")
            self.log_msg("ELF Program Headers:")
            for info in self.patcher.elf_parser.get_segment_info():
                self.log_msg(f"  {info}")
            self.log_msg("")
            self.log_msg("Patch verification (current values):")
            for ps2_addr, patch_bytes, desc in PATCHES:
                current = self.patcher.read_ps2(ps2_addr, 4)
                phys_off = self.patcher.get_physical_offset(ps2_addr)
                if current is None:
                    self.log_msg(f"  0x{ps2_addr:08X}: READ ERROR")
                else:
                    cur_val = struct.unpack("<I", current)[0]
                    new_val = struct.unpack("<I", patch_bytes)[0]
                    status = " (already patched)" if current == patch_bytes else ""
                    self.log_msg(f"  0x{ps2_addr:08X} -> physical 0x{phys_off:X}")
                    self.log_msg(f"    Current: 0x{cur_val:08X}, Will patch to: 0x{new_val:08X}{status}")
                    self.log_msg(f"    {desc}")
            todo, done, bad = spring_status(self.patcher)
            self.log_msg("")
            self.log_msg(f"Spring 1 midnight fix ({len(SPRING_FIX)} words): "
                         f"already patched {len(done)}, to patch {len(todo)}, mismatch {len(bad)}")
            for addr, cur in bad[:8]:
                cur_txt = cur.hex() if cur is not None else "unreadable"
                self.log_msg(f"  MISMATCH 0x{addr:08X}: found {cur_txt}")
            todo, done, bad = bgm_status(self.patcher)
            self.log_msg("")
            self.log_msg(f"No 5 AM sleep + BGM fix ({len(BGM_FIX)} words): "
                         f"already patched {len(done)}, to patch {len(todo)}, mismatch {len(bad)}")
            for addr, cur in bad[:8]:
                cur_txt = cur.hex() if cur is not None else "unreadable"
                self.log_msg(f"  MISMATCH 0x{addr:08X}: found {cur_txt}")
            if bad:
                self.log_msg("  (another test build of this fix in the file also shows up here:")
                self.log_msg("   start from the original SLUS)")
            self.log_msg("")
            self.log_msg("[OK] Analysis complete.")
            return True
        except Exception as e:
            self.log_msg(f"[ERROR] {e}")
            import traceback
            self.log_msg(traceback.format_exc())
            return False

    def _apply_table(self, name, table, guards, note=None):
        """Returns (ok_count, failed_count). Writes nothing if any word
        (or guard) holds unexpected code."""
        todo, done, bad = table_status(self.patcher, table, guards)
        if bad:
            self.log_msg(f"[FAIL] {name} skipped, nothing written for it.")
            self.log_msg(f"       {len(bad)} word(s) do not match the expected SLUS_202.51 code:")
            for addr, cur in bad[:8]:
                cur_txt = cur.hex() if cur is not None else "unreadable"
                self.log_msg(f"       0x{addr:08X}: found {cur_txt}")
            if len(bad) > 8:
                self.log_msg("       ...")
            if note:
                for line in note:
                    self.log_msg(line)
            return 0, 1
        new_by_addr = {a: n for a, o, n in table}
        written = 0
        failed = 0
        for addr in todo:
            try:
                new_b = new_by_addr[addr]
                self.patcher.write_ps2(addr, new_b)
                if self.patcher.read_ps2(addr, 4) == new_b:
                    written += 1
                else:
                    self.log_msg(f"[FAIL] 0x{addr:08X}: verify failed")
                    failed += 1
            except Exception as e:
                self.log_msg(f"[ERR] 0x{addr:08X}: {e}")
                failed += 1
        self.log_msg(f"[OK] {name}: {written} written, "
                     f"{len(done)} already present (of {len(table)} words)")
        return written + len(done), failed

    def apply_spring_fix(self):
        return self._apply_table("Spring 1 midnight fix", SPRING_FIX, ())

    def apply_bgm_fix(self):
        a, f = self._apply_table(
            "No 5 AM sleep + BGM fix", BGM_FIX, BGM_GUARDS,
            note=["       (another test build of this fix in the file also shows up here:",
                  "        start from the original SLUS)"])
        if f == 0 and a > 0:
            self.log_msg("     5 AM auto-sleep removed (0x00161CF4 = 0x10000038).")
            self.log_msg("     Music reloaded once at 1 AM: right music, no lag at 6 AM.")
        return a, f

    def apply_patches(self):
        if not self.target_file:
            messagebox.showwarning("No File", "Select a file first")
            return
        if not self.analyze_file():
            return
        self.log_msg("=" * 70)
        self.log_msg("APPLYING PATCHES...")
        if self.backup_var.get():
            backup_path = self.target_file + ".bak"
            if not os.path.exists(backup_path):
                self.log_msg("")
                self.log_msg("[*] Creating backup...")
                try:
                    shutil.copy(self.target_file, backup_path)
                    self.log_msg(f"  [OK] {os.path.basename(backup_path)}")
                except Exception as e:
                    self.log_msg(f"  [FAIL] {e}")
                    if not messagebox.askyesno("Backup Failed", "Continue?"):
                        return
            else:
                self.log_msg(f"[*] Backup exists: {os.path.basename(backup_path)}")
        applied = 0
        failed = 0
        try:
            for i, (ps2_addr, patch_bytes, desc) in enumerate(PATCHES):
                if not self.patch_vars[i].get():
                    self.log_msg(f"[SKIP] 0x{ps2_addr:08X}: {desc}")
                    continue
                try:
                    current = self.patcher.read_ps2(ps2_addr, 4)
                    if current is None:
                        self.log_msg(f"[FAIL] 0x{ps2_addr:08X}: address not in file")
                        failed += 1
                        continue
                    phys_off = self.patcher.write_ps2(ps2_addr, patch_bytes)
                    verify = self.patcher.read_ps2(ps2_addr, 4)
                    if verify == patch_bytes:
                        self.log_msg(f"[OK] 0x{ps2_addr:08X} (physical 0x{phys_off:X}): {desc}")
                        self.log_msg(f"     {current.hex()} -> {verify.hex()}")
                        applied += 1
                    else:
                        self.log_msg(f"[FAIL] 0x{ps2_addr:08X}: verify failed")
                        self.log_msg(f"       wrote: {patch_bytes.hex()}, read: {verify.hex()}")
                        failed += 1
                except Exception as e:
                    self.log_msg(f"[ERR] 0x{ps2_addr:08X}: {e}")
                    failed += 1
            if self.spring_var.get():
                a, f = self.apply_spring_fix()
                applied += a
                failed += f
            else:
                self.log_msg("[SKIP] Spring 1 midnight fix")
            if self.bgm_var.get():
                a, f = self.apply_bgm_fix()
                applied += a
                failed += f
            else:
                self.log_msg("[SKIP] No 5 AM sleep + BGM fix")
            self.log_msg("")
            self.log_msg("=" * 70)
            self.log_msg(f"DONE. Applied: {applied}  Failed: {failed}")
            if applied > 0 and failed == 0:
                msg_lines = [f"Applied {applied} patches!"]
                msg_lines.append("")
                msg_lines.append("The file is fully patched standalone.")
                msg_lines.append("No PNACH needed - load directly in PCSX2.")
                if self.patcher.is_disc and self.patcher.fmt.sector_size == 2352:
                    msg_lines.append("")
                    msg_lines.append("Note: BIN file was patched with sector-aware writes.")
                    msg_lines.append("If PCSX2 does not accept the BIN, try converting to ISO.")
                messagebox.showinfo("Success", "\n".join(msg_lines))
            elif failed > 0:
                messagebox.showwarning("Partial",
                    f"Applied: {applied}\nFailed: {failed}")
        except Exception as e:
            self.log_msg(f"[FATAL] {e}")
            import traceback
            self.log_msg(traceback.format_exc())
            messagebox.showerror("Error", str(e))

    def verify_patched(self):
        if not self.target_file:
            messagebox.showwarning("No File", "Select a file first")
            return
        self.log_msg("=" * 70)
        self.log_msg("VERIFYING PATCHES IN FILE...")
        try:
            self.patcher = Patcher(self.target_file)
            ok, msg = self.patcher.load()
            self.log_msg(f"  {msg}")
            if not ok:
                return
            all_patched = True
            for ps2_addr, patch_bytes, desc in PATCHES:
                current = self.patcher.read_ps2(ps2_addr, 4)
                if current == patch_bytes:
                    self.log_msg(f"  [OK]  0x{ps2_addr:08X}: PATCHED ({current.hex()})")
                else:
                    cur_val = struct.unpack("<I", current)[0] if current else 0
                    exp_val = struct.unpack("<I", patch_bytes)[0]
                    self.log_msg(f"  [FAIL] 0x{ps2_addr:08X}: NOT PATCHED")
                    self.log_msg(f"         Current: 0x{cur_val:08X}, Expected: 0x{exp_val:08X}")
                    all_patched = False
            todo, done, bad = spring_status(self.patcher)
            if not todo and not bad:
                self.log_msg(f"  [OK]  Spring 1 midnight fix: all {len(SPRING_FIX)} words present")
            else:
                self.log_msg(f"  [FAIL] Spring 1 midnight fix: {len(done)} of {len(SPRING_FIX)} present, "
                             f"{len(todo)} missing, {len(bad)} mismatch")
                for addr, cur in bad[:8]:
                    cur_txt = cur.hex() if cur is not None else "unreadable"
                    self.log_msg(f"         0x{addr:08X}: found {cur_txt}")
                all_patched = False
            todo, done, bad = bgm_status(self.patcher)
            if not todo and not bad:
                self.log_msg(f"  [OK]  No 5 AM sleep + BGM fix: all {len(BGM_FIX)} words present")
            else:
                self.log_msg(f"  [FAIL] No 5 AM sleep + BGM fix: {len(done)} of {len(BGM_FIX)} present, "
                             f"{len(todo)} missing, {len(bad)} mismatch")
                for addr, cur in bad[:8]:
                    cur_txt = cur.hex() if cur is not None else "unreadable"
                    self.log_msg(f"         0x{addr:08X}: found {cur_txt}")
                all_patched = False
            if all_patched:
                messagebox.showinfo("Verified", "All patches present!")
            else:
                messagebox.showwarning("Not Fully Patched", "Some patches missing")
        except Exception as e:
            self.log_msg(f"[ERROR] {e}")

    def restore_backup(self):
        if not self.target_file:
            messagebox.showwarning("No File", "Select a file first")
            return
        backup_path = self.target_file + ".bak"
        if not os.path.exists(backup_path):
            messagebox.showerror("No Backup", "No backup file")
            return
        if messagebox.askyesno("Restore", "Restore from backup?"):
            try:
                shutil.copy(backup_path, self.target_file)
                self.log_msg("=" * 70)
                self.log_msg("[OK] Restored from backup")
                messagebox.showinfo("Restored", "Original restored")
            except Exception as e:
                self.log_msg(f"[ERR] {e}")
                messagebox.showerror("Error", str(e))


def main():
    root = tk.Tk()
    app = PatcherApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
