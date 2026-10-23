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
        (self.root/'games').mkdir()
        (self.root/'software/library.json').write_text(json.dumps({'default':'boot','disks':[]}))
        self.patch = patch.object(mac_software,'ROOT',self.root)
        self.patch.start()
    def tearDown(self):
        self.patch.stop(); self.tmp.cleanup()
    def disk(self,name='New Game.dsk'):
        data=bytearray(409600);data[1024:1026]=bytes.fromhex('d2d7');data[1060:1069]=b'\x08New Game'
        # Slice assignment must preserve the exact floppy size.
        data=bytes(data).ljust(409600,b'\0')
        p=self.root/'games'/name;p.write_bytes(data);return p
    def test_added_disk_is_discovered_without_catalog_edit(self):
        self.assertEqual(mac_software.installed_disks(),[])
        p=self.disk();e=mac_software.installed_disks()[0]
        self.assertEqual(e['label'],'New Game');self.assertFalse(e['tested_128k'])
        self.assertEqual(mac_software.disk_path(e['id']),p)
    def test_bad_size_and_non_mfs_ignored(self):
        (self.root/'games/bad.dsk').write_bytes(b'not a disk')
        self.assertEqual(mac_software.installed_disks(),[])
    def test_catalog_entry_not_duplicated(self):
        p=self.disk();(self.root/'software/catalog-games.json').write_text(json.dumps({'disks':[{'id':'known','label':'Known','image':'games/'+p.name}]}))
        self.assertEqual(len(mac_software.installed_disks()),1)
    def test_external_symlink_not_served(self):
        p=self.disk();outside=self.root/'outside.dsk';p.rename(outside);p.symlink_to(outside)
        self.assertEqual(mac_software.installed_disks(),[])
    def test_catalog_path_escape_rejected(self):
        (self.root/'software/catalog-games.json').write_text(json.dumps({'disks':[{'id':'bad','image':'../outside.dsk'}]}))
        with self.assertRaises(ValueError):mac_software.library()
    def test_slug_collisions_have_distinct_ids(self):
        self.disk('a b.dsk');self.disk('a-b.dsk')
        self.assertEqual(len({e['id'] for e in mac_software.installed_disks()}),2)

if __name__=='__main__':unittest.main()
