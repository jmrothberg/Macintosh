#!/usr/bin/env python3
"""Stage a raw Macintosh floppy image; never opens or writes a physical device."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def prepare(image: Path, output: Path) -> Path:
    if not image.is_file():
        raise ValueError('Source must be a regular disk-image file.')
    data = image.read_bytes()
    if len(data) != 409600:
        raise ValueError('Expected exactly 409600 bytes: raw 400KiB floppy, no DC42 header.')
    if data[1024:1026] != bytes.fromhex('d2d7'):
        raise ValueError('Missing MFS volume signature; HFS/FAT images are unsupported.')
    if data[:2] != b'LK':
        raise ValueError('Missing Macintosh boot-block signature; supply a boot-disk image.')
    output.mkdir(parents=True, exist_ok=False)
    staged = output / 'macintosh-card.img'
    staged.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    (output / 'SHA256SUMS').write_text(f'{digest}  {staged.name}\n')
    manifest = {
        'source': str(image.resolve()), 'image': staged.name,
        'bytes': len(data), 'sha256': digest, 'sector_bytes': 512,
        'sectors': 800, 'start_lba': 0, 'format': 'raw 400KiB MFS floppy',
        'checks': ['length', 'MFS signature', 'boot-block signature'],
        'limitations': 'Structural checks only; not filesystem integrity, application compatibility, or hardware qualification.',
        'hardware_ready': False,
    }
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (output / 'README.txt').write_text(
        'PREPARATION ONLY — NO FPGA BITSTREAM IS READY\n\n'
        'macintosh-card.img is a complete raw Macintosh floppy image.\n'
        'The current controller expects its bytes at physical SD LBA 0.\n'
        'Copying this folder onto FAT32 does NOT install it for this controller.\n'
        'This tool has not written a physical card. See docs/MICROSD.md for\n'
        'the deferred raw-card procedure and the future folder-based design.\n'
        'No ROM is included. ROM is currently initialized by the build.\n'
    )
    return staged


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image', type=Path, required=True, help='Quiescent raw 400KiB MFS boot disk')
    p.add_argument('--output', type=Path, default=ROOT / 'software/microsd', help='New staging directory; must not already exist')
    args = p.parse_args()
    try:
        result = prepare(args.image, args.output)
    except (ValueError, OSError) as exc:
        p.exit(1, f'Cannot prepare image: {exc}\n')
    print(f'Prepared {result}\nNo physical card was written. See docs/MICROSD.md.')


if __name__ == '__main__':
    main()
