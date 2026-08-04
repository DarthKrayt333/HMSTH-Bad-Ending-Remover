# Changelog

All notable changes to HMSTH Bad Ending Remover are documented here.

## [1.0.0] - 2026

### Initial Release

**Main Features:**
- ✅ **1-Year Cap Removal** - Play unlimited years, no more forced ending
- ✅ Year 2 Winter 30 bad ending permanently removed
- ✅ Winter → Spring season transition crash fixed

**File Format Support:**
- Full ELF file support with proper ELF header parsing
- Full ISO file support (2048 byte sectors)
- Full BIN file support (2352 byte sectors with sector-aware I/O)
- Multi-method SLUS_202.51 detection
- Works with any file size and SLUS location

**Tool Features:**
- Automatic backup creation before patching
- Analyze function to preview patch locations
- Verify function to confirm patches applied
- Restore function to undo patches
- Dark theme GUI with custom icon
- Real-time activity log

**Technical Details:**
- Proper ELF header parsing (fixes 0x80 offset bug found in older tools)
- Sector-aware I/O for 2352 byte BIN files
- Signature-based SLUS detection fallback
- Multi-point verification to prevent false positives

**Patches Applied:**
- 0x0017800C = 0x1000002B (Skip 1-year cap / bad ending gate)
- 0x00178040 = 0x00000000 (NOP cutscene call)
- 0x001A1CE4 = 0x30420003 (Season wrap #1)
- 0x001A1E24 = 0x30420003 (Season wrap #2)