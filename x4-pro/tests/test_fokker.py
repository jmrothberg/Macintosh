"""Exercise the X4 Pro core with standalone and paired game disks."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest

READER = Path(__file__).resolve().parents[1]
ROOT = READER.parent
VENDOR = ROOT / "desktop/web-emulator/vendor"


class ReaderGames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        units = ("GLOBGLUE M68KITAB MINEM68K VIAEMDEV IWMEMDEV SCCEMDEV RTCEMDEV "
                 "ROMEMDEV SCSIEMDV SONYEMDV SCRNEMDV MOUSEMDV KBRDEMDV SNDEMDEV PROGMAIN").split()
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        executable = Path(directory.name) / "reader-games"
        subprocess.run([
            "cc", "-O2", "-fno-strict-aliasing", "-DSmallGlobals=1",
            "-I", READER / "src", "-I", VENDOR / "cfg512", "-I", VENDOR / "src",
            READER / "tests/fokker_host.c", READER / "src/mac.c",
            *(VENDOR / "src" / (unit + ".c") for unit in units), "-o", executable,
        ], check=True)
        cls.machine = [executable, ROOT / "roms/Macintosh-128K-28BA61CE.rom",
                       ROOT / "disks/Write & Paint.dsk"]

    def test_cockpit(self):
        frame = subprocess.check_output([
            *self.machine, ROOT / "disks/512K/Fokker Triplane BOOT.dsk",
        ], timeout=30)
        self.assertEqual(len(frame), 21888)
        # Static Performance and Flight Data headings, independent of the moving scenery.
        labels = b"".join(frame[y*64+3:y*64+16] + frame[y*64+48:y*64+62] for y in range(240, 255))
        self.assertEqual(hashlib.sha256(labels).hexdigest(), "41978769aedb3082db07d7c678169ab9ba1838c205e2d20313cce0d602b5cd14")


    def test_paired_boot_and_return_to_finder(self):
        for title in ("Dark Castle", "Deja Vu", "Shadowgate", "Uninvited"):
            with self.subTest(game=title):
                images = ROOT / "disks/512K"
                frame = subprocess.check_output([
                    *self.machine, images / f"{title} BOOT.dsk", images / f"{title} 2.dsk",
                ], timeout=30)
                if title != "Dark Castle":
                    self.assertEqual(len(frame), 21888)
                    continue
                # Enter Fireball 1, return to the Great Hall, lose all lives
                # in Trouble 3, reach Scores of Merit and start a new game.
                fireball = "6d8c38b740a46c3d806050b065252f0f2289d74dad45dcca5cee623823aebbf4"
                labels = [fireball,
                          "8c70e7666d04a55fcf0cbb09e8ad821812ea1ce51bc405c6a3c2ebac8c16f50c",
                          "8bf025c62d05573fcd0e74cf4cacbb1b72e5e50a407e12ec62571d26b66fc4a5",
                          "d2f25c1eafcd18647c9e49da73f361409f0e3ab0aa4e8814ef7a37d6702e4062",
                          fireball]
                self.assertEqual(len(frame), 21888 * len(labels))
                for i, expected in enumerate(labels):
                    image = frame[i*21888:(i+1)*21888]
                    if i == 3:
                        label = b"".join(image[y*64+35:y*64+63] for y in range(18, 65))
                    else:
                        label = b"".join(image[y*64:y*64+14] for y in range(313, 338))
                    self.assertEqual(hashlib.sha256(label).hexdigest(), expected)


if __name__ == "__main__":
    unittest.main()
