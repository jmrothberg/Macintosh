import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('copy_disks', Path(__file__).resolve().parents[1] / 'scripts/copy_disks.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class CopyDisksTests(unittest.TestCase):
    def _menu_image(self, path):
        """Tiny FAT32 partition: one long-name boot disk, a volume label, two ordinary disks."""
        spc, reserved, fat_sectors = 8, 1, 1
        data = reserved + fat_sectors
        image = bytearray((data + 4 * spc) * 512)
        image[11:13] = (512).to_bytes(2, 'little')
        image[13] = spc
        image[14:16] = (reserved).to_bytes(2, 'little')
        image[16] = 1
        image[36:40] = (fat_sectors).to_bytes(4, 'little')
        image[44:48] = (2).to_bytes(4, 'little')
        image[510:512] = b'\x55\xaa'
        def fat(cluster, value):
            offset = reserved * 512 + cluster * 4
            image[offset:offset + 4] = value.to_bytes(4, 'little')
        fat(0, 0x0FFFFFF8)
        fat(1, 0x0FFFFFFF)
        for cluster in (2, 3, 4, 5):
            fat(cluster, 0x0FFFFFFF)
        def name_sector(cluster, label):
            offset = (data + (cluster - 2) * spc + 2) * 512
            image[offset:offset + 2] = b'\xd2\xd7'
            raw = label.encode()
            image[offset + 36] = len(raw)
            image[offset + 37:offset + 37 + len(raw)] = raw
        def entry(stem, cluster):
            raw = bytearray(32)
            raw[0:8] = stem.encode().ljust(8)
            raw[8:11] = b'DSK'
            raw[11] = 0x20
            raw[26:28] = cluster.to_bytes(2, 'little')
            raw[28:32] = (409600).to_bytes(4, 'little')
            return bytes(raw)
        label = bytearray(32)
        label[0:11] = b'MACINTOSH  '
        label[11] = 0x08
        long_name = bytearray(32)
        long_name[0] = 0x41
        long_name[11] = 0x0F
        directory = b''.join([
            bytes(long_name) + entry('ZEBRA', 3),
            bytes(label),
            entry('ALPHA', 4),
            entry('MIDDL', 5),
            bytes(32),
        ])
        image[data * 512:data * 512 + len(directory)] = directory
        name_sector(3, 'Frogger')
        name_sector(4, 'Zork')
        name_sector(5, 'Adventure')
        path.write_bytes(image)

    def test_reorder_puts_boot_disks_after_ordinary_ones(self):
        import os
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'card.img'
            self._menu_image(path)
            m.reorder_menu_directory(path)
            dev = os.open(path, os.O_RDONLY)
            try:
                geo = m._fat32_geometry(os.pread(dev, 512, 0))
                data, _sectors = m._read_root(dev, geo)
                atoms, _end = m._directory_atoms(data)
                names = [m._volume_name(dev, geo, blob[-1]) for kind, blob in atoms if kind == 'dsk']
                disks = [blob for kind, blob in atoms if kind == 'dsk']
            finally:
                os.close(dev)
            self.assertEqual(names, ['Adventure', 'Zork', 'Frogger'])
            self.assertEqual(len(disks[-1]), 2)
            self.assertEqual(disks[-1][0][11], 0x0F)
            self.assertTrue(any(blob[-1][11] == 0x08 for _kind, blob in atoms))
            before = path.read_bytes()
            m.reorder_menu_directory(path)
            self.assertEqual(path.read_bytes(), before)

    def test_card_pairs_sort_by_the_startup_disk_name(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            def image(name, label):
                data = bytearray(1100)
                data[1024:1026] = b'\xd2\xd7'
                raw = label.encode()
                data[1060] = len(raw)
                data[1061:1061 + len(raw)] = raw
                (root / name).write_bytes(data)
            # Hash order is Shadowgate then Dark Castle. Name order is the reverse.
            image('ZAAAAAAA.DSK', 'Shadowgate')
            image('YAAAAAAA.DSK', 'Shadowgate 2')
            image('ZZZZZZZZ.DSK', 'Dark Castle')
            image('YZZZZZZZ.DSK', 'Dark Castle 2')
            image('GAME.DSK', 'Zork')
            import io
            from contextlib import redirect_stdout
            out = io.StringIO()
            with redirect_stdout(out):
                m.order_card_files(root)
            listed = [line.split('  ', 1)[1] for line in out.getvalue().splitlines() if line.startswith(('disk  ', 'boot  '))]
            self.assertEqual(listed, ['Zork', 'Dark Castle', 'Dark Castle 2', 'Shadowgate', 'Shadowgate 2'])

    def test_report_lists_ordinary_disks_before_boot_disks(self):
        rows = [
            ('Z1.DSK', 'kept existing', 'Frogger BOOT'),
            ('BOOT.DSK', 'kept existing', 'Write & Paint'),
            ('A.DSK', 'kept existing', 'Zork 1'),
            ('B.DSK', 'kept existing', 'Airborne BOOT'),
            ('C.DSK', 'kept existing', 'Adventure'),
            # Hash order would put the ZAAAAAAA pair first. Name order puts Dark Castle first.
            ('ZAAAAAAA.DSK', 'added', 'Shadowgate BOOT'),
            ('YAAAAAAA.DSK', 'added', 'Shadowgate 2'),
            ('ZZZZZZZZ.DSK', 'added', 'Dark Castle BOOT'),
            ('YZZZZZZZ.DSK', 'added', 'Dark Castle 2'),
        ]
        labels = [label for _name, _action, label in m.report_order(rows)]
        self.assertEqual(labels, ['Adventure', 'Write & Paint', 'Zork 1', 'Airborne BOOT',
                                  'Dark Castle BOOT', 'Dark Castle 2', 'Frogger BOOT',
                                  'Shadowgate BOOT', 'Shadowgate 2'])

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

    def test_partner_is_the_next_file_after_its_boot_disk(self):
        entries = [
            {'id': 'sys', 'label': 'System'},
            {'id': 'shadow', 'label': 'Shadowgate BOOT', 'boot': True, 'companion': 'shadow2'},
            {'id': 'shadow2', 'label': 'Shadowgate 2'},
            {'id': 'fokker', 'label': 'Fokker Triplane BOOT', 'boot': True},
        ]
        self.assertEqual([entry['id'] for entry in m.menu_file_order(entries)],
                         ['sys', 'shadow', 'shadow2', 'fokker'])
        boot = m.card_filename(entries[1], 'sys', entries)
        partner = m.card_filename(entries[2], 'sys', entries)
        self.assertEqual(boot[0], 'Z')
        self.assertEqual(partner[0], 'Y')
        self.assertEqual(partner[1:8], boot[1:8])
        self.assertEqual(m.card_filename(entries[3], 'sys', entries)[0], 'Z')

    def test_numbered_pair_keeps_the_name_the_game_asks_for(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); card = root / 'card'; card.mkdir()
            source = root / 'source.dsk'
            data = bytearray(409600); data[1024:1026] = b'\xd2\xd7'
            raw = 'Shadowgate 1'.encode('mac_roman')
            data[1060] = len(raw); data[1061:1061 + len(raw)] = raw
            source.write_bytes(data)
            with patch.object(m, 'disk_path', return_value=source):
                m.copy_disks(card, [{'id': 'sys', 'label': 'System'},
                                    {'id': 'shadow', 'label': 'Shadowgate BOOT', 'boot': True}])
            name = 'Z' + m.hashlib.sha256(b'shadow').hexdigest()[:7].upper() + '.DSK'
            self.assertEqual(m.volume_text((card / name).read_bytes()), 'Shadowgate 1')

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
