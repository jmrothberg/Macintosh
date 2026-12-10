"""Compile the same Mini vMac machine core as the project's 512K browser build."""
from pathlib import Path

Import("env")
root = Path(env["PROJECT_DIR"]).parent
vendor = root / "desktop/web-emulator/vendor"
units = """GLOBGLUE M68KITAB MINEM68K VIAEMDEV IWMEMDEV SCCEMDEV RTCEMDEV
ROMEMDEV SCSIEMDV SONYEMDV SCRNEMDV MOUSEMDV KBRDEMDV SNDEMDEV PROGMAIN""".split()
env.Append(CPPPATH=[str(vendor / "cfg512"), str(vendor / "src")])
env.BuildSources("$BUILD_DIR/mac", str(vendor / "src"),
                 src_filter=["+<" + unit + ".c>" for unit in units])
env.Depends("$BUILD_DIR/src/media.S.o", str(root / "roms/Macintosh-128K-28BA61CE.rom"))

import sys
sys.path.insert(0,str(root / "x4-pro"))
from pack_library import generate
generated = root / "x4-pro/.pio/catalog"
generate(generated)
env.Append(CPPPATH=[str(generated)])
env.Depends("$BUILD_DIR/src/media.S.o", [str(generated / "chunks.bin"), str(generated / "map.bin")])
