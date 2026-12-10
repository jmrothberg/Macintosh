import importlib.util
from pathlib import Path
import tempfile
import unittest

from scripts.copy_disks import copy_disks

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("x4_transfer", ROOT / "x4-pro/copy_disks.py")
transfer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transfer)


class SharedDiskTests(unittest.TestCase):
    def test_usb_destinations_match_actual_fpga_card_staging(self):
        entries = transfer.browser_disks()
        default = transfer.library()[0]
        with tempfile.TemporaryDirectory() as directory:
            copy_disks(directory)
            card = {path.name for path in Path(directory).glob("*.DSK")}
        mapped = {transfer.target_name(ROOT / entry["image"], entries, default) for entry in entries}
        self.assertEqual(mapped, card)
        for name in card:
            self.assertEqual(transfer.target_name(Path(name), entries, default), name)

    def test_directory_order_for_fpga_automatic_second_drive(self):
        transfer.check_pairs(["BOOT.DSK", "Z1234567.DSK", "Y1234567.DSK", "Z7654321.DSK"])
        with self.assertRaises(ValueError):
            transfer.check_pairs(["Z1234567.DSK", "BOOT.DSK", "Y1234567.DSK"])
        with self.assertRaises(ValueError):
            transfer.check_pairs(["Z7654321.DSK", "BOOT.DSK"])
