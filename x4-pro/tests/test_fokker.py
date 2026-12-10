"""Boot the reader core, open Fokker in Finder and recognize its cockpit labels."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest

READER = Path(__file__).resolve().parents[1]
ROOT = READER.parent
VENDOR = ROOT / "desktop/web-emulator/vendor"


class FokkerLaunch(unittest.TestCase):
    def test_cockpit(self):
        units = ("GLOBGLUE M68KITAB MINEM68K VIAEMDEV IWMEMDEV SCCEMDEV RTCEMDEV "
                 "ROMEMDEV SCSIEMDV SONYEMDV SCRNEMDV MOUSEMDV KBRDEMDV SNDEMDEV PROGMAIN").split()
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "fokker"
            subprocess.run([
                "cc", "-O2", "-fno-strict-aliasing", "-DSmallGlobals=1",
                "-I", READER / "src", "-I", VENDOR / "cfg512", "-I", VENDOR / "src",
                READER / "tests/fokker_host.c", READER / "src/mac.c",
                *(VENDOR / "src" / (unit + ".c") for unit in units), "-o", executable,
            ], check=True)
            frame = subprocess.check_output([
                executable, ROOT / "roms/Macintosh-128K-28BA61CE.rom",
                ROOT / "disks/Write & Paint.dsk", ROOT / "disks/512K/Fokker Triplane BOOT.dsk",
            ], timeout=30)
        self.assertEqual(len(frame), 21888)
        # Static Performance and Flight Data headings, independent of the moving scenery.
        labels = b"".join(frame[y*64+3:y*64+16] + frame[y*64+48:y*64+62] for y in range(240, 255))
        self.assertEqual(hashlib.sha256(labels).hexdigest(), "41978769aedb3082db07d7c678169ab9ba1838c205e2d20313cce0d602b5cd14")


if __name__ == "__main__":
    unittest.main()
