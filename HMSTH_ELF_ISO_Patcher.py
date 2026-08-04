#!/usr/bin/env python3
"""
HMSTH Bad Ending Remover v1.0.0 - FINAL
By DarthKrayt333

Standalone patcher for Harvest Moon: Save The Homeland (PS2/SLUS-20251).
Removes: 1-year cap, bad ending, and Winter->Spring transition crash.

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

VERSION = "1.0.0"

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


# ==============================================================
# ICON HELPER
# ==============================================================
def get_icon_path():
    """
    Find icon.ico whether running as .py script or bundled .exe.
    Returns full path to icon.ico or None if not found.
    """
    # If running as PyInstaller bundled EXE
    if hasattr(sys, '_MEIPASS'):
        path = os.path.join(sys._MEIPASS, 'icon.ico')
        if os.path.exists(path):
            return path
    
    # If running as Python script - look next to the script
    if hasattr(sys, 'frozen'):
        # Frozen but not PyInstaller
        script_dir = os.path.dirname(sys.executable)
    else:
        script_dir = os.path.dirname(os.path.abspath(__file__))
    
    path = os.path.join(script_dir, 'icon.ico')
    if os.path.exists(path):
        return path
    
    # Also check current working directory as fallback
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
    
    def write_logical(self, file_path, sector_start_lba, logical_offset, data):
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
        with open(self.file_path, "rb") as f:
            self.data = f.read()
        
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
            return self.data[elf_offset:elf_offset+size]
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
            self.data = self.data[:elf_offset] + data + self.data[elf_offset+len(data):]
            return elf_offset
        else:
            self.fmt.write_logical(self.file_path, self.slus_lba, elf_offset, data)
            with open(self.file_path, "rb") as f:
                self.data = f.read()
            return self.fmt.logical_to_physical(self.slus_lba, elf_offset)


# ==============================================================
# GUI
# ==============================================================
class PatcherApp:
    def __init__(self, root):
        self.root = root
        self.root.title(f"HMSTH Patcher v{VERSION} - by DarthKrayt333")
        self.root.geometry("950x820")
        self.root.configure(bg="#1e1e1e")
        
        # Load and apply custom icon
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
        # Header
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
                text="Remove 1-year cap + bad ending + season fix (ELF/ISO/BIN)",
                font=("Arial", 9, "italic"),
                bg="#2d2d2d", fg="#66BB6A").pack(pady=(2, 5))
        
        # File selection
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
        
        # Patches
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
        
        # Options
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
        
        # Action buttons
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
        
        # Log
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
        self.log_msg("Removes: 1-year cap, bad ending, and Winter->Spring crash")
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
            
            self.log_msg("")
            self.log_msg("[OK] Analysis complete.")
            return True
        
        except Exception as e:
            self.log_msg(f"[ERROR] {e}")
            import traceback
            self.log_msg(traceback.format_exc())
            return False
    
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
            messagebox.showerror("No Backup", f"No backup file")
            return
        
        if messagebox.askyesno("Restore", f"Restore from backup?"):
            try:
                shutil.copy(backup_path, self.target_file)
                self.log_msg("=" * 70)
                self.log_msg(f"[OK] Restored from backup")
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