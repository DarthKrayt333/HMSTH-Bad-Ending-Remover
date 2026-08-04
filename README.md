# HMSTH Bad Ending Remover

**Harvest Moon: Save The Homeland (PS2) - Bad Ending Removal, 1-Year Cap Removal & Season Fix**

![Version](https://img.shields.io/badge/version-1.0.0-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)
![Game](https://img.shields.io/badge/game-SLUS--20251-orange.svg)

Standalone tool that **permanently removes the 1-year cap** and Year 2 Winter 30 
bad ending from Harvest Moon: Save The Homeland (SLUS-20251), plus fixes the 
associated Winter → Spring season transition crash.

**Play infinitely across unlimited years. No PNACH file needed. No runtime tools. 
Patch once, farm forever!**

## What This Does

The original game has a **1-year cap** - players are forced into a "bad ending" 
on Year 2 Winter 30 where they get kicked off the homeland, permanently ending 
the game. This tool patches the game file directly to:

- ✅ **Remove the 1-year cap** completely
- ✅ **Remove the bad ending trigger** permanently  
- ✅ **Fix the Winter → Spring season transition crash**

Now you can farm through Year 2, Year 3, Year 10, Year 100 - as long as you want!

<img width="945" height="847" alt="image01" src="https://github.com/user-attachments/assets/438e2693-5380-4786-a451-47947df28d99" />

## Features

- ✅ **1-Year Cap Removed** - Play unlimited years!
- ✅ **Permanent bad ending removal** - Year 2 Winter 30 trigger disabled
- ✅ **Season wrap fix** - Winter → Spring transitions work without crashes
- ✅ **ELF support** - Standalone SLUS_202.51 files
- ✅ **ISO support** - Standard PS2 ISO (2048 byte sectors)
- ✅ **BIN support** - Raw CD dumps (2352 byte sectors with sector-aware I/O)
- ✅ **Auto-detects file format** - Just click the right button
- ✅ **Multi-method SLUS detection** - Works on any ISO variant
- ✅ **Automatic backups** - Original file saved as `.bak`
- ✅ **Verify function** - Confirm patches were applied
- ✅ **Restore backup** - Undo patches with one click
- ✅ **Works with any file size** - No size or offset restrictions

## Quick Start

### For Regular Users

1. Download `HMSTH_ELF_ISO_BIN_Patcher.exe` from the [Releases page](../../releases)
2. Run the EXE
3. Click the button matching your file type:
   - **SLUS_202.51 (ELF)** - blue button for standalone ELF files
   - **ISO File** - green button for standard ISO images
   - **BIN File** - orange button for raw BIN dumps
4. Select your game file
5. Click **ANALYZE FILE** to verify it is HMSTH USA
6. Click **APPLY PATCHES**
7. Load the patched file in PCSX2 - infinite years unlocked!

### For Developers

```bash
git clone https://github.com/DarthKrayt333/HMSTH-Bad-Ending-Remover.git
cd HMSTH-Bad-Ending-Remover
python HMSTH_ELF_ISO_Patcher.py
```

## Supported File Formats

| Format | Description | Supported |
|--------|-------------|-----------|
| **ELF** | Standalone SLUS_202.51 file | ✅ Yes |
| **ISO** | Standard PS2 ISO (2048 byte sectors) | ✅ Yes |
| **BIN** | Raw CD dump (2352 byte sectors) | ✅ Yes |

## What Gets Patched

**1-Year Cap & Bad Ending Removal:**
```
0x0017800C = 0x1000002B  // Skip Y2W30 bad-end gate (bne -> beq always taken)
0x00178040 = 0x00000000  // NOP bad-end cutscene call (safety)
```

**Season Wrap Fix (prevents Winter → Spring TLB Miss crash):**
```
0x001A1CE4 = 0x30420003  // Season wrap in sleep first rollover (andi r2,r2,3)
0x001A1E24 = 0x30420003  // Season wrap in Winter->Spring path (andi r2,r2,3)
```

## Requirements

- **Windows 10/11** (for running the EXE)
- **PCSX2** emulator (for playing the modded game)
- **Python 3.8+** (only if running from source code)

## Building From Source

Install PyInstaller:
```bash
pip install pyinstaller
```

Build the EXE:
```bash
pyinstaller --onefile --windowed --icon=icon.ico --add-data "icon.ico;." --name "HMSTH_ELF_ISO_BIN_Patcher" HMSTH_ELF_ISO_Patcher.py
```

Your EXE will be in the `dist/` folder.

## How It Works

### The 1-Year Cap Bypass
The original game has hardcoded logic that triggers a "bad ending" when 
Year 2 Winter 30 is reached, permanently ending the game. This tool patches 
the branch instruction that checks for this condition, converting it from 
`bne` (branch not equal) to `beq zero,zero` (always branch), effectively 
skipping the bad ending trigger forever.

### ELF Header Parsing
The tool uses proper ELF header parsing to calculate correct file offsets 
for PS2 memory addresses. This is critical because the standard PS2 ELF 
has a 0x80 byte header that shifts all code offsets - a common source of 
bugs in older patching tools.

### ISO Support
For ISO files, the tool locates SLUS_202.51 using ISO9660 directory parsing 
with a signature-scan fallback method.

### BIN Support (2352 byte sectors)
For BIN files with 2352-byte sectors, the tool accounts for sector overhead 
(sync bytes + header + ECC) and performs sector-aware reads/writes to 
correctly patch data that spans sector boundaries.

## Compatibility

- **Game:** Harvest Moon: Save The Homeland (SLUS-20251) USA version
- **Emulator:** PCSX2 (tested on latest nightly builds)
- **Real Hardware:** Patched files should work on real PS2 as well

## Related Projects

Interested in more HMSTH modding? Check out my other project:

- **[HMSTHModdingTool](https://github.com/DarthKrayt333/HMSTHModdingTool)** - Complete modding toolkit for HMSTH with HDA archive extraction, 3D model/texture support, text editing, and more!

## Known Issues

- BIN files with 2352 byte sectors may need conversion to ISO if PCSX2 
  has issues loading them (the tool warns about this before patching)
- Currently only tested on USA version (SLUS-20251)

## FAQ

**Q: How many years can I play now?**  
A: Unlimited! The 1-year cap is completely removed. Play as many years as you want.

**Q: Do I need to keep this tool running while playing?**  
A: No! This is a permanent file patch. Patch once, play forever.

**Q: Will this affect my save files?**  
A: No, saves are unaffected. Old and new saves both work.

**Q: Does this require a PNACH file?**  
A: No! This is a standalone permanent patch. No PNACH needed.

**Q: Can I use this on a real PS2?**  
A: Yes, the patched ISO/BIN should work when burned to disc.

**Q: What if I want to undo the patch?**  
A: Click "Restore Backup" - your original file is preserved as `.bak`.

**Q: Is this safe? Will it break my game?**  
A: The tool creates an automatic backup before patching. If anything goes 
wrong, you can restore the original with one click.

**Q: What about the other regions (EU, JP)?**  
A: Currently only USA (SLUS-20251) is supported. EU/JP versions have 
different memory addresses.

**Q: Will events past Year 2 still work?**  
A: Yes! All game systems (farming, cooking, events, marriage, festivals) 
continue working normally. You are just no longer forced out on Year 2 Winter 30.

## Credits

- **DarthKrayt333** - Patch discovery, tool development, ELF/ISO/BIN support
- Original patch research done via PCSX2 debugger and PINE

## License

MIT License - See [LICENSE](LICENSE) for details.

## Disclaimer

This tool is for **legally-owned copies** of Harvest Moon: Save The Homeland only.
Do not use with pirated games. The tool modifies the game file directly - 
always keep a backup (the tool creates one automatically).

## Support

- **Report bugs:** [Issues page](../../issues)
- **Request features:** [Discussions](../../discussions)
- **Follow updates:** Watch this repo!

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for version history.

---

**Farm forever! Made with ❤️ for the Harvest Moon community**
