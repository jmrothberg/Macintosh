from pathlib import Path
import shutil
import struct
import tempfile
import unittest
from scripts.make_sim_card import make_card
from scripts.serve_rtl import Card

@unittest.skipUnless(shutil.which('mkfs.fat'), 'mkfs.fat required for FAT32 fixture')
class CardTests(unittest.TestCase):
    def test_two_images_export_and_corrupt_chain_rejection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);sources=[]
            for name in ('Boot','Games'):
                data=bytearray(409600);data[:2]=b'LK';data[1024:1026]=b'\xd2\xd7'
                data[1060]=len(name);data[1061:1061+len(name)]=name.encode()
                path=root/(name+'.dsk');path.write_bytes(data);sources.append(path)
            output=root/'card.img';make_card(sources[0],output,sources[1:])
            card=Card(output)
            self.assertEqual(list(card.files),[b'BOOT    DSK',b'DISK0001DSK'])
            for name,source in zip(card.files,sources):
                self.assertEqual(card.read(name),source.read_bytes())
                self.assertEqual(card.label(name),source.stem)
            # Corrupt the first file's chain. The exporter must fail, not loop or
            # return unrelated sectors as a successful download.
            with output.open('r+b') as image:
                image.seek(2048*512);b=image.read(512)
                fat=2048+struct.unpack_from('<H',b,14)[0]
                image.seek(fat*512+3*4);image.write(struct.pack('<I',3))
            with self.assertRaisesRegex(ValueError,'FAT chain'):Card(output)

    def test_directory_continues_after_fifteen_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);sources=[]
            for index in range(16):
                name=f'Disk{index}'
                data=bytearray(409600);data[:2]=b'LK';data[1024:1026]=b'\xd2\xd7'
                data[1060]=len(name);data[1061:1061+len(name)]=name.encode()
                path=root/(name+'.dsk');path.write_bytes(data);sources.append(path)
            output=root/'card.img';make_card(sources[0],output,sources[1:])
            card=Card(output)
            self.assertEqual(len(card.files),16)
            self.assertEqual(card.read(b'BOOT    DSK'),sources[0].read_bytes())
            self.assertEqual(card.read(b'DISK0015DSK'),sources[15].read_bytes())
