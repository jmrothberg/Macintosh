#!/usr/bin/env python3
"""Create a FAT32 card-image FILE for RTL simulation. Never writes a device."""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile


def make_card(boot: Path, output: Path, images=(), personalize=False, *, card_names=None, sectors_per_cluster=1):
    data = boot.read_bytes()
    if len(data) != 409600 or data[:2] != b'LK' or data[1024:1026] != b'\xd2\xd7':
        raise ValueError('Expected a raw 400KiB MFS boot disk')
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(prefix='mac-card-') as tmp:
        volume = Path(tmp) / 'volume.img'
        if sectors_per_cluster not in (1, 2, 4, 8, 16):
            raise ValueError('Unsupported simulation cluster size')
        size_kib = max(65536, 34000 * sectors_per_cluster)
        subprocess.run(['mkfs.fat', '-C', '-F', '32', '-s', str(sectors_per_cluster),
                        '-n', 'MACINTOSH', str(volume), str(size_kib)], check=True)
        buf = bytearray(volume.read_bytes())
    u16 = lambda p: struct.unpack_from('<H', buf, p)[0]
    u32 = lambda p: struct.unpack_from('<I', buf, p)[0]
    reserved, nfats, fatsize, root = u16(14), buf[16], u32(36), u32(44)
    assert u16(11) == 512 and buf[13] == sectors_per_cluster and root == 2
    data_start = reserved + nfats * fatsize
    def cluster_offset(cluster):
        return (data_start + (cluster - 2) * sectors_per_cluster) * 512

    image_clusters = 800 // sectors_per_cluster
    if personalize:
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
        from software.personalize_finder import personalize_disk
        data=personalize_disk(data)
    if card_names is not None and (len(card_names) != len(images) or
            any(len(name) != 11 or not name.isascii() or name[8:] != 'DSK' for name in card_names)):
        raise ValueError('Expected one FAT short name per additional image')
    files = [('BOOT    DSK', data)]
    for index, image in enumerate(images, 1):
        payload = Path(image).read_bytes()
        if len(payload) != 409600 or payload[1024:1026] != b'\xd2\xd7':
            raise ValueError('Expected raw 400K MFS image: ' + str(image))
        name = card_names[index-1] if card_names is not None else f'DISK{index:04d}DSK'
        files.append((name, personalize_disk(payload) if personalize else payload))
    if len(files) > 64:
        raise ValueError('The card reader lists at most 64 disks')
    root_offset = data_start*512
    entry = next(root_offset+i for i in range(0,512,32) if buf[root_offset+i] == 0)
    cluster = 3
    # cluster 2 is the directory mkfs.fat made. A full cluster links to the next one.
    dir_cluster = root
    for name, payload in files:
        if entry >= cluster_offset(dir_cluster + 1):
            new_dir = cluster
            cluster += 1
            for f in range(nfats):
                start = (reserved + f*fatsize)*512
                struct.pack_into('<I', buf, start+dir_cluster*4, new_dir)
                struct.pack_into('<I', buf, start+new_dir*4, 0x0fffffff)
            dir_cluster = new_dir
            entry = (data_start+new_dir-2)*512
        for f in range(nfats):
            start = (reserved + f*fatsize)*512
            for c in range(cluster, cluster+image_clusters):
                assert u32(start+c*4) == 0
                struct.pack_into('<I', buf, start+c*4, c+1 if c<cluster+image_clusters-1 else 0x0fffffff)
        buf[entry:entry+11] = name.encode('ascii')
        buf[entry+11] = 0x20
        struct.pack_into('<H', buf, entry+26, cluster)
        struct.pack_into('<I', buf, entry+28, len(payload))
        offset = cluster_offset(cluster)
        buf[offset:offset+len(payload)] = payload
        cluster += image_clusters
        entry += 32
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
    p.add_argument('--disk', action='append', type=Path, default=[], help='Additional image, repeatable')
    a=p.parse_args()
    print(make_card(a.boot, a.output, a.disk))

if __name__ == '__main__':
    main()
