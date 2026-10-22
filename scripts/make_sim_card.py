#!/usr/bin/env python3
"""Create a FAT32 card-image FILE for RTL simulation. Never writes a device."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile


def make_card(boot: Path, output: Path):
    data = boot.read_bytes()
    if len(data) != 409600 or data[:2] != b'LK' or data[1024:1026] != b'\xd2\xd7':
        raise ValueError('Expected a raw 400KiB MFS boot disk')
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(prefix='mac-card-') as tmp:
        volume = Path(tmp) / 'volume.img'
        subprocess.run(['mkfs.fat', '-C', '-F', '32', '-s', '1', '-n', 'MACINTOSH', str(volume), '65536'], check=True)
        buf = bytearray(volume.read_bytes())
    u16 = lambda p: struct.unpack_from('<H', buf, p)[0]
    u32 = lambda p: struct.unpack_from('<I', buf, p)[0]
    reserved, nfats, fatsize, root = u16(14), buf[16], u32(36), u32(44)
    assert u16(11) == 512 and buf[13] == 1 and root == 2
    data_start = reserved + nfats * fatsize
    # Fresh mkfs volume: cluster 2 is root, 3..802 hold BOOT.DSK.
    for f in range(nfats):
        start = (reserved + f*fatsize)*512
        for c in range(3,803):
            assert u32(start+c*4) == 0
            struct.pack_into('<I', buf, start+c*4, c+1 if c<802 else 0x0fffffff)
    root_offset = data_start*512
    # Preserve mkfs's volume label entry and use the first unused entry.
    entry = next(root_offset+i for i in range(0,512,32) if buf[root_offset+i] == 0)
    buf[entry:entry+11] = b'BOOT    DSK'
    buf[entry+11] = 0x20
    struct.pack_into('<H', buf, entry+26, 3)
    struct.pack_into('<I', buf, entry+28, len(data))
    buf[(data_start+1)*512:(data_start+801)*512] = data
    # Unknown free-space count is valid, avoiding stale mkfs free-count hints.
    for info in (u16(48), u16(50)+u16(48)):
        if 0<info<reserved:
            struct.pack_into('<II', buf, info*512+488, 0xffffffff, 0xffffffff)
    struct.pack_into('<I', buf, 28, 2048)
    if 0<u16(50)<reserved:
        struct.pack_into('<I', buf, u16(50)*512+28, 2048)
    header = bytearray(2048*512)
    header[450] = 0x0c
    struct.pack_into('<II', header, 454, 2048, len(buf)//512)
    header[510:512] = b'\x55\xaa'
    with output.open('xb') as f:
        f.write(header)
        f.write(buf)
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--boot', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    a=p.parse_args()
    print(make_card(a.boot, a.output))

if __name__ == '__main__':
    main()
