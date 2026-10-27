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
            old = card / 'OLDGAME.DSK'; old.write_bytes(b'old duplicate')
            entries = [{'id': 'boot', 'label': 'Write & Paint'}, {'id': 'game', 'label': 'Game'}]
            with patch.object(m, 'disk_path', return_value=source):
                first = m.copy_disks(card, entries, 'boot')
                second = m.copy_disks(card, entries, 'boot')
            self.assertEqual(saved.read_bytes(), b'valuable saved disk')
            self.assertEqual([x[1] for x in first], ['kept existing', 'added', 'removed'])
            self.assertTrue(all(x[1] == 'kept existing' for x in second))
            self.assertEqual(len(list(card.iterdir())), 2)
            self.assertFalse(old.exists())
            self.assertEqual((card / first[1][0]).read_bytes(), m.set_volume_name(data, 'Game'))

    def test_invalid_input_writes_nothing(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); source = root / 'bad'; source.write_bytes(b'bad')
            card = root / 'card'; card.mkdir()
            with patch.object(m, 'disk_path', return_value=source):
                with self.assertRaises(ValueError):
                    m.copy_disks(card, [{'id':'boot','label':'Boot'}], 'boot')
            self.assertEqual(list(card.iterdir()), [])

    def _mfs_image(self, path, marker=0):
        data = bytearray(409600); data[1024:1026] = b'\xd2\xd7'; data[2000] = marker
        path.write_bytes(data)

    def test_boot_choice_keeps_the_system_disk(self):
        entries = [{'id': 'sys', 'label': 'System'},
                   {'id': 'frog', 'label': 'SIERRA', 'boot': True},
                   {'id': 'harrier', 'label': 'Harrier', 'boot': True}]
        default, deferred = m.boot_choice(entries)
        self.assertEqual(default, 'sys')
        self.assertEqual([entry['id'] for entry in deferred], ['frog', 'harrier'])
        self.assertEqual(m.boot_choice(entries, 'harrier')[0], 'harrier')
        with self.assertRaises(ValueError):
            m.boot_choice(entries, 'missing')

    def test_boot_only_game_keeps_system_as_boot_dsk(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); card = root / 'card'; card.mkdir()
            source = root / 'source.dsk'; self._mfs_image(source)
            entries = [{'id': 'sys', 'label': 'System'},
                       {'id': 'frog', 'label': 'SIERRA', 'boot': True}]
            with patch.object(m, 'disk_path', return_value=source):
                result = m.copy_disks(card, entries)
            self.assertIn(('BOOT.DSK', 'added', 'System'), result)
            self.assertEqual((card / 'BOOT.DSK').read_bytes(), m.set_volume_name(source.read_bytes(), 'System'))
            sierra = 'Z' + m.hashlib.sha256(b'frog').hexdigest()[:7].upper() + '.DSK'
            self.assertIn((sierra, 'added', 'SIERRA'), result)
            self.assertEqual((card / sierra).read_bytes(), m.set_volume_name(source.read_bytes(), 'SIERRA'))

    def test_boot_dsk_switches_between_library_disks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); card = root / 'card'; card.mkdir()
            sources = {'frog': root / 'frog.dsk', 'harrier': root / 'harrier.dsk'}
            self._mfs_image(sources['frog'], 1); self._mfs_image(sources['harrier'], 2)
            entries = [{'id': 'frog', 'label': 'SIERRA', 'boot': True},
                       {'id': 'harrier', 'label': 'Harrier', 'boot': True}]
            with patch.object(m, 'disk_path', side_effect=lambda key: sources[key]):
                m.copy_disks(card, entries, 'frog')
                second = m.copy_disks(card, entries, 'harrier')
            self.assertEqual((card / 'BOOT.DSK').read_bytes(), m.set_volume_name(sources['harrier'].read_bytes(), 'Harrier'))
            self.assertIn(('BOOT.DSK', 'replaced', 'Harrier'), second)
            # The previous boot disk stays on the card under its hash name.
            frog_name = 'Z' + m.hashlib.sha256(b'frog').hexdigest()[:7].upper() + '.DSK'
            self.assertIn((frog_name, 'added', 'SIERRA'), second)

    def test_library_default_stays_the_startup_disk(self):
        preferred = m.library()[0]
        entries = [{'id': 'frog', 'label': 'SIERRA', 'boot': True},
                   {'id': preferred, 'label': 'Write & Paint'}]
        default, deferred = m.boot_choice(entries)
        self.assertEqual(default, preferred)
        self.assertEqual([entry['id'] for entry in deferred], ['frog'])

    def test_old_boot_hash_name_is_renamed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); card = root / 'card'; card.mkdir()
            source = root / 'source.dsk'; self._mfs_image(source)
            entries = [{'id': 'sys', 'label': 'System'},
                       {'id': 'frog', 'label': 'SIERRA', 'boot': True}]
            with patch.object(m, 'disk_path', return_value=source):
                m.copy_disks(card, entries)
                sierra = 'Z' + m.hashlib.sha256(b'frog').hexdigest()[:7].upper() + '.DSK'
                legacy = m.hashlib.sha256(b'frog').hexdigest()[:8].upper() + '.DSK'
                (card / sierra).rename(card / legacy)
                second = m.copy_disks(card, entries)
            self.assertIn((sierra, 'renamed', 'SIERRA'), second)
            self.assertFalse((card / legacy).exists())
            self.assertTrue((card / sierra).is_file())

    def test_foreign_boot_dsk_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); card = root / 'card'; card.mkdir()
            source = root / 'source.dsk'; self._mfs_image(source)
            (card / 'BOOT.DSK').write_bytes(b'my own saved disk')
            with patch.object(m, 'disk_path', return_value=source):
                blocked = m.copy_disks(card, [{'id': 'frog', 'label': 'SIERRA', 'boot': True}])
                kept = m.copy_disks(card, [{'id': 'sys', 'label': 'System'}], 'sys')
            self.assertEqual((card / 'BOOT.DSK').read_bytes(), b'my own saved disk')
            self.assertEqual([x[1] for x in blocked], ['blocked'])
            self.assertEqual([x[1] for x in kept], ['kept existing'])

    def test_lsblk_selects_usb_fat32_only(self):
        data = {'blockdevices': [
            {'name': 'nvme0n1', 'tran': 'nvme', 'rm': False, 'type': 'disk', 'children': [
                {'name': 'nvme0n1p1', 'fstype': 'vfat', 'mountpoint': '/boot/efi', 'type': 'part', 'size': '1G'}]},
            {'name': 'sda', 'tran': 'usb', 'rm': True, 'type': 'disk', 'children': [
                {'name': 'sda1', 'fstype': 'vfat', 'label': 'MAC', 'mountpoint': '/media/jonathan/MAC', 'type': 'part', 'size': '32G'},
                {'name': 'sda2', 'fstype': 'ext4', 'mountpoint': '/media/jonathan/LINUX', 'type': 'part', 'size': '32G'}]}]}
        cards = m.cards_from_lsblk(data)
        self.assertEqual([str(card['path']) for card in cards], ['/media/jonathan/MAC'])

    def test_one_card_is_the_default(self):
        card = {'path': Path('/media/jonathan/MAC'), 'label': 'MAC', 'size': '32G'}
        self.assertEqual(m.choose_card([card]), card['path'])

    def test_several_cards_require_a_choice(self):
        cards = [
            {'path': Path('/media/jonathan/ONE'), 'label': 'ONE', 'size': '8G'},
            {'path': Path('/media/jonathan/TWO'), 'label': '', 'size': '16G'}]
        with self.assertRaises(ValueError) as raised:
            m.choose_card(cards)
        self.assertIn('/media/jonathan/TWO', str(raised.exception))
        self.assertEqual(m.choose_card(cards, lambda found: found[1]['path']), cards[1]['path'])

    def test_no_card_explains_what_to_mount(self):
        with self.assertRaises(ValueError) as raised:
            m.choose_card([])
        self.assertIn('FAT32', str(raised.exception))

    def _drives(self):
        return {'blockdevices': [
            {'name': 'nvme0n1', 'path': '/dev/nvme0n1', 'tran': 'nvme', 'rm': False, 'type': 'disk', 'size': '512110190592',
             'children': [
                 {'name': 'nvme0n1p1', 'path': '/dev/nvme0n1p1', 'fstype': 'vfat', 'mountpoint': '/boot/efi', 'type': 'part', 'size': '1G'}]},
            {'name': 'sda', 'path': '/dev/sda', 'tran': 'usb', 'rm': True, 'type': 'disk', 'size': '0B'},
            {'name': 'sdb', 'path': '/dev/sdb', 'tran': 'usb', 'rm': True, 'type': 'disk', 'size': '125069950976',
             'children': [
                 {'name': 'sdb1', 'path': '/dev/sdb1', 'fstype': 'exfat', 'mountpoint': '/run/media/jonathan/AD3C-A459',
                  'type': 'part', 'size': '125068902400'}]}]}

    def test_empty_card_is_the_format_candidate(self):
        cards = m.empty_cards_from_lsblk(self._drives(), lambda path: 0)
        self.assertEqual([card['device'] for card in cards], ['/dev/sdb1'])

    def test_card_with_files_is_not_formatted(self):
        self.assertEqual(m.empty_cards_from_lsblk(self._drives(), lambda path: 2), [])

    def test_blank_disk_is_a_format_candidate(self):
        data = {'blockdevices': [
            {'name': 'sdc', 'path': '/dev/sdc', 'tran': 'usb', 'rm': True, 'type': 'disk', 'size': '8000000000'}]}
        cards = m.empty_cards_from_lsblk(data, lambda path: 0)
        self.assertEqual(cards[0]['kind'], 'disk')
        self.assertEqual(cards[0]['device'], '/dev/sdc')

    def test_fat32_card_is_not_formatted(self):
        data = {'blockdevices': [
            {'name': 'sda', 'tran': 'usb', 'rm': True, 'type': 'disk', 'size': '32G', 'children': [
                {'name': 'sda1', 'fstype': 'vfat', 'label': 'MAC', 'mountpoint': '/media/jonathan/MAC', 'type': 'part', 'size': '32G'}]}]}
        self.assertEqual(m.empty_cards_from_lsblk(data, lambda path: 0), [])
        self.assertEqual([str(card['path']) for card in m.cards_from_lsblk(data)], ['/media/jonathan/MAC'])
