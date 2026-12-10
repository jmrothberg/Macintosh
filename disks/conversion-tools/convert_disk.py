#!/usr/bin/env python3
"""Convert one 400K Macintosh DiskCopy 4.2 image to the raw .dsk this project uses.

Why this exists: the browser menu, the simulator, and the FPGA board only take a
raw 409,600-byte MFS disk. A DiskCopy 4.2 file is that same disk with an 84-byte
header (and optional tag bytes) in front of it, so the conversion is a cut, not a
rebuild.

    python3 conversion-tools/convert_disk.py INPUT.dc42 OUTPUT.dsk

An input that is already 409,600 or 819,200 raw bytes is checked and copied
unchanged. A .MOOF flux image is decoded to sectors first (moof_to_dsk.py, same
folder); that decode only works for standard, unprotected 400K disks. Apple II
flux images (.WOZ) and archives (.sit/.zip) are refused with the reason, because
neither of those can be turned into a raw disk here. The output file is never
overwritten.

2026-10-24 change (owner request): 800K and HFS disks are now accepted, not just
400K MFS. The 64K-ROM machine in this project cannot read them, but they are
converted for the DISK_512K folder so other emulators can use the same files.
"""
import argparse
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

RAW_SIZE = 409600
RAW_SIZES = (RAW_SIZE, 819200)      # 400K and 800K floppies (800K/HFS allowed 2026-10-24)
DC42_HEADER = 84
# Volume signatures at byte 1024: D2D7 = MFS directory block, BD = HFS MDB.
MFS_SIG = bytes.fromhex('d2d7')
HFS_SIG = b'BD'


def convert(data):
    """Return the raw disk bytes (409,600 or 819,200), or raise ValueError saying why not."""
    if data[:4] == b'MOOF':
        # .MOOF flux image: decode the GCR track bitstream to sectors with the
        # sibling moof_to_dsk.py (lazy import, so raw/DC42 use never needs it),
        # then fall through to the same signature check as any raw image.
        from moof_to_dsk import convert_bytes
        raw = convert_bytes(data)
    elif data[:4] in (b'WOZ1', b'WOZ2'):
        raise ValueError('Flux image (.WOZ): recorded magnetic signal, not sectors. '
                         'WOZ is an Apple II format, and this machine has a Macintosh drive.')
    elif len(data) in RAW_SIZES:
        raw = data
    elif len(data) > DC42_HEADER:
        data_size, tag_size = struct.unpack_from('>II', data, 64)
        if len(data) != DC42_HEADER + data_size + tag_size:
            raise ValueError('Not a raw disk and not a DiskCopy 4.2 file of the expected shape '
                             f'({len(data)} bytes). Unpack .sit/.zip archives first, then convert the disk inside.')
        if data_size not in RAW_SIZES:
            raise ValueError(f'DiskCopy image holds {data_size} bytes; only 400K or 800K floppy images are supported.')
        raw = data[DC42_HEADER:DC42_HEADER + data_size]
    else:
        raise ValueError(f'File is {len(data)} bytes. Expected 409,600 or 819,200 raw bytes, or a DiskCopy 4.2 file. '
                         'Unpack .sit/.zip archives first, then convert the disk inside.')
    if raw[1024:1026] not in (MFS_SIG, HFS_SIG):
        raise ValueError('Result is not an MFS or HFS disk (missing D2D7/BD at byte 1024), so Finder would not read it.')
    return raw


def record_boot_disk(raw, output):
    """Mark a converted disk as boot-required in software/library.json.

    Boot-protected games (Flight Simulator, most 1984 booters) refuse to run
    from the second drive, so the browser and the RTL server read this flag to
    make such a disk the startup disk automatically. Only disks written into
    disks/ are recorded; other outputs stay unlisted and default to boot:false.
    """
    root = Path(__file__).resolve().parents[2]
    try:
        image = str(output.resolve().relative_to(root))
    except ValueError:
        return
    if Path(image).parent != Path('disks'):
        return
    config_path = root / 'software/library.json'
    config = json.loads(config_path.read_text())
    slug = re.sub('[^a-z0-9]+', '-', output.stem.lower()).strip('-') or 'disk'
    key = 'game-' + slug + '-' + hashlib.sha256(output.name.encode()).hexdigest()[:6]
    # The volume-name bytes at 1060 are an MFS layout detail; HFS keeps the name
    # in its catalog instead, so only read them from MFS disks.
    length = raw[1060]
    label = raw[1061:1061+length].decode('mac_roman') if raw[1024:1026] == MFS_SIG and 0 < length <= 27 else output.stem
    config['disks'] = [entry for entry in config['disks'] if entry.get('image') != image]
    config['disks'].append({'id': key, 'label': label, 'image': image, 'boot': True})
    config_path.write_text(json.dumps(config, indent=2) + '\n')
    print(f'{config_path}: "{label}" marked boot-required (startup disk)')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('input', type=Path, help='Raw 400K/800K disk, DiskCopy 4.2 (.dc42/.img), or 400K MOOF (.moof) file')
    parser.add_argument('output', type=Path, help='New .dsk file to write; must not already exist')
    parser.add_argument('--boot-disk', action='store_true',
                        help='Game only runs as the startup disk; record that in software/library.json')
    args = parser.parse_args()
    raw = convert(args.input.read_bytes())
    # 'xb' refuses to replace an existing disk, so a saved game cannot be silently overwritten.
    with args.output.open('xb') as out:
        out.write(raw)
    kind = 'MFS' if raw[1024:1026] == MFS_SIG else 'HFS'
    print(f'{args.output}: {len(raw)} bytes, raw {len(raw) // 1024}K {kind} disk ready')
    if args.boot_disk:
        record_boot_disk(raw, args.output)
    else:
        print('If this game only runs as the startup disk, say so in software/library.json: "boot": true')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(f'Cannot convert: {error}')
