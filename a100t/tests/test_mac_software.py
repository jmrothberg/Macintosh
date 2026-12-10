"""Discovery must pick up new game disks without exposing arbitrary files."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import mac_software

class GameDiscovery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root/'software').mkdir()
        (self.root/'disks').mkdir(parents=True)
        (self.root/'software/library.json').write_text(json.dumps({'default':'boot','disks':[]}))
        self.patch = patch.object(mac_software,'ROOT',self.root)
        self.patch.start()
    def tearDown(self):
        self.patch.stop(); self.tmp.cleanup()
    def disk(self,name='New Game.dsk'):
        data=bytearray(409600);data[1024:1026]=bytes.fromhex('d2d7');data[1060:1069]=b'\x08New Game'
        # Slice assignment must preserve the exact floppy size.
        data=bytes(data).ljust(409600,b'\0')
        p=self.root/'disks'/name;p.write_bytes(data);return p
    def test_added_disk_is_discovered_without_catalog_edit(self):
        self.assertEqual(mac_software.installed_disks(),[])
        p=self.disk();e=mac_software.installed_disks()[0]
        self.assertEqual(e['label'],'New Game');self.assertFalse(e['tested_128k'])
        self.assertEqual(mac_software.disk_path(e['id']),p)
    def test_bad_size_and_non_mfs_ignored(self):
        (self.root/'disks/bad.dsk').write_bytes(b'not a disk')
        self.assertEqual(mac_software.installed_disks(),[])
    def test_catalog_entry_not_duplicated(self):
        p=self.disk();(self.root/'software/catalog-games.json').write_text(json.dumps({'disks':[{'id':'known','label':'Known','image':'disks/'+p.name}]}))
        self.assertEqual(len(mac_software.installed_disks()),1)
    def test_external_symlink_not_served(self):
        p=self.disk();outside=self.root/'outside.dsk';p.rename(outside);p.symlink_to(outside)
        self.assertEqual(mac_software.installed_disks(),[])
    def test_catalog_path_escape_rejected(self):
        (self.root/'software/catalog-games.json').write_text(json.dumps({'disks':[{'id':'bad','image':'../outside.dsk'}]}))
        with self.assertRaises(ValueError):mac_software.library()
    def test_subdirectory_and_build_input_are_not_mounted(self):
        source = self.disk('games-128k.dsk')
        folder = self.root/'disks/working'
        folder.mkdir()
        (folder/'extra.dsk').write_bytes(source.read_bytes())
        self.assertEqual(mac_software.installed_disks(), [])
    def test_macpaint_startup_copy_is_not_a_second_disk(self):
        source = self.disk('Write.dsk')
        (self.root/'disks'/'Write-macpaint.dsk').write_bytes(source.read_bytes())
        self.assertEqual(len(mac_software.installed_disks()), 1)
    def test_disk_512k_is_browser_only(self):
        folder=self.root/'disks/512K'; folder.mkdir()
        data=bytearray(409600); data[1024:1026]=bytes.fromhex('d2d7'); data[1060:1072]=b'\x0bDark Castle'
        (folder/'dark-castle.dsk').write_bytes(bytes(data))
        self.assertEqual(mac_software.installed_disks(), [])
        extra=mac_software.browser_disks()
        self.assertEqual(len(extra), 1)
        self.assertEqual(extra[0]['label'], 'Dark Castle')
        self.assertTrue(extra[0]['browser_only'])
        self.assertFalse(extra[0].get('boot'))
    def test_numbered_512k_pair_boots_the_first_disk(self):
        folder=self.root/'DISK_512K'; folder.mkdir()
        def image(name, label):
            data=bytearray(409600); data[1024:1026]=bytes.fromhex('d2d7')
            raw=label.encode(); data[1060]=len(raw); data[1061:1061+len(raw)]=raw
            (folder/name).write_bytes(bytes(data))
        image('dark-castle.dsk','Dark Castle 1'); image('dark-castle-2.dsk','Dark Castle 2')
        extra={e['label']:e for e in mac_software.browser_disks()}
        self.assertTrue(extra['Dark Castle BOOT']['boot'])
        self.assertEqual(extra['Dark Castle BOOT']['companion'], extra['Dark Castle 2']['id'])
        self.assertNotIn('boot', extra['Dark Castle 2'])
        self.assertEqual(mac_software.installed_disks(), [])
    def test_slug_collisions_have_distinct_ids(self):
        self.disk('a b.dsk');self.disk('a-b.dsk')
        self.assertEqual(len({e['id'] for e in mac_software.installed_disks()}),2)

if __name__=='__main__':unittest.main()
