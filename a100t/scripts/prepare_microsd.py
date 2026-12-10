#!/usr/bin/env python3
"""Stage BOOT.DSK for copying to a FAT32 card; never opens or writes a physical device."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def prepare(image: Path, output: Path, raw: bool = False) -> Path:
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
    staged = output / ('macintosh-card.img' if raw else 'BOOT.DSK')
    staged.write_bytes(data)
    digest = hashlib.sha256(data).hexdigest()
    (output / 'SHA256SUMS').write_text(f'{digest}  {staged.name}\n')
    manifest = {
        'source': str(image.resolve()), 'image': staged.name,
        'bytes': len(data), 'sha256': digest, 'sector_bytes': 512,
        'sectors': 800, 'start_lba': 0 if raw else None, 'card_format': 'raw' if raw else 'FAT32', 'format': 'raw 400KiB MFS floppy',
        'checks': ['length', 'MFS signature', 'boot-block signature'],
        'limitations': 'Structural checks only; not filesystem integrity, application compatibility, or hardware qualification.',
        'hardware_ready': False,
    }
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (output / 'README.txt').write_text(
        'EXPERIMENTAL MACINTOSH — PHYSICAL ACCEPTANCE PENDING\n\n'
        + ('Raw mode: image bytes belong at physical SD LBA 0.\n' if raw else
           'Copy BOOT.DSK to the root of a normal MBR/FAT32 microSD card.\n'
           'Safely eject the card. The Macintosh board build enables FAT32_CARD=1.\n'
           'Programs are inside BOOT.DSK; loose host applications are not imported.\n')
        + 'No physical card was written. See docs/MICROSD.md.\n'
          'No ROM is included. ROM is initialized by the build.\n'
    )
    return staged


def main():
    p = argparse.ArgumentParser(description=__doc__)
    selection = p.add_mutually_exclusive_group()
    selection.add_argument('--image', type=Path, help='Override the shared default with a quiescent raw 400KiB MFS disk')
    selection.add_argument('--software', help='Installed disk ID; omit to use the shared default')
    p.add_argument('--output', type=Path, default=ROOT / 'software/microsd', help='New staging directory; must not already exist')
    p.add_argument('--raw', action='store_true', help='Legacy raw-LBA staging instead of ordinary BOOT.DSK copy')
    args = p.parse_args()
    try:
        sys.path.insert(0, str(ROOT))
        from mac_software import disk_path
        result = prepare(args.image or disk_path(args.software), args.output, raw=args.raw)
    except (ValueError, OSError) as exc:
        p.exit(1, f'Cannot prepare image: {exc}\n')
    print(f'Prepared {result}\nNo physical card was written. See docs/MICROSD.md.')


if __name__ == '__main__':
    main()
