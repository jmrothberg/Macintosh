import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('copy_disks', Path(__file__).resolve().parents[1] / 'scripts/copy_disks.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class CopyDisksTests(unittest.TestCase):
    def test_preserves_saves_and_adds_flat_images(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / 'source.dsk'
            data = bytearray(409600); data[1024:1026] = b'\xd2\xd7'
            source.write_bytes(data)
            card = root / 'card'; card.mkdir()
            saved = card / 'boot.dsk'; saved.write_bytes(b'valuable saved disk')
            entries = [{'id': 'boot', 'label': 'Write & Paint'}, {'id': 'game', 'label': 'Game'}]
            with patch.object(m, 'disk_path', return_value=source):
                first = m.copy_disks(card, entries, 'boot')
                second = m.copy_disks(card, entries, 'boot')
            self.assertEqual(saved.read_bytes(), b'valuable saved disk')
            self.assertEqual([x[1] for x in first], ['kept existing', 'added'])
            self.assertTrue(all(x[1] == 'kept existing' for x in second))
            self.assertEqual(len(list(card.iterdir())), 2)
            self.assertEqual((card / first[1][0]).read_bytes(), data)

    def test_invalid_input_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); source = root / 'bad'; source.write_bytes(b'bad')
            card = root / 'card'; card.mkdir()
            with patch.object(m, 'disk_path', return_value=source):
                with self.assertRaises(ValueError):
                    m.copy_disks(card, [{'id':'boot','label':'Boot'}], 'boot')
            self.assertEqual(list(card.iterdir()), [])
