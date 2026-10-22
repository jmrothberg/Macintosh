import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('prepare_microsd', Path(__file__).resolve().parents[1] / 'scripts/prepare_microsd.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class PrepareMicroSDTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.source = self.root / 'source.dsk'
        data = bytearray((i * 37) & 255 for i in range(409600))
        data[:2] = b'LK'
        data[1024:1026] = bytes.fromhex('d2d7')
        self.data = bytes(data)
        self.source.write_bytes(self.data)
        self.output = self.root / 'package'

    def test_exact_copy_and_manifest(self):
        result = MODULE.prepare(self.source, self.output)
        self.assertEqual(result.read_bytes(), self.data)
        self.assertEqual(self.source.read_bytes(), self.data)
        digest = hashlib.sha256(self.data).hexdigest()
        manifest = json.loads((self.output / 'manifest.json').read_text())
        self.assertEqual(manifest['sha256'], digest)
        self.assertIsNone(manifest['start_lba'])
        self.assertEqual(result.name, 'BOOT.DSK')
        self.assertEqual(manifest['card_format'], 'FAT32')
        self.assertEqual(manifest['sectors'], 800)
        self.assertFalse(manifest['hardware_ready'])
        self.assertEqual((self.output / 'SHA256SUMS').read_text(), f'{digest}  BOOT.DSK\n')

    def test_raw_mode(self):
        result = MODULE.prepare(self.source, self.output, raw=True)
        self.assertEqual(result.name, 'macintosh-card.img')
        self.assertEqual(result.read_bytes(), self.data)

    def test_refuses_existing_output(self):
        self.output.mkdir()
        sentinel = self.output / 'macintosh-card.img'
        sentinel.write_bytes(b'valuable data')
        with self.assertRaises(FileExistsError):
            MODULE.prepare(self.source, self.output)
        self.assertEqual(sentinel.read_bytes(), b'valuable data')

    def test_rejects_wrong_formats_before_creating_output(self):
        variants = [self.data[:-1], self.data + bytes(84), bytes(409600), b'XX' + self.data[2:], self.data[:1024] + b'BD' + self.data[1026:]]
        for data in variants:
            with self.subTest(size=len(data), header=data[:2]):
                self.source.write_bytes(data)
                with self.assertRaises(ValueError):
                    MODULE.prepare(self.source, self.output)
                self.assertFalse(self.output.exists())

    def test_rejects_non_file(self):
        with self.assertRaises(ValueError):
            MODULE.prepare(self.root, self.output)
        self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
