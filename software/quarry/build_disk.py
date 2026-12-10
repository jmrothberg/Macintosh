#!/usr/bin/env python3
"""Build the 400K MFS disk for Quarry in DISK_512K.

Uses the standard System and Finder from Write & Paint (like MacTris and
Missile & Orion) without overwriting the Finder boot-block shell, so the floppy
behaves like a normal 1984 Macintosh application disk whether inserted into an
already-running System or booted into Finder.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from software.build_games import MFS

def main():
    binary = Path(__file__).resolve().parent / 'Quarry.bin'
    original = (ROOT / 'disks' / 'Write & Paint.dsk').read_bytes()
    volume = MFS(original)
    # Keep System, Finder, Clipboard File, Note Pad File, Scrapbook File so
    # Desk Accessories in the Apple menu work cleanly and plenty of space
    # (~180 KB) remains for QuarrySave.
    volume.remove([
        'MacPaint', 'MacWrite', 'Font Mover', 'Imagewriter',
        'Sample Memo', 'Missile 2.3', 'DeskTop',
    ])
    volume.addbin(binary)
    image = volume.finish('Quarry')
    check = MFS(image)
    names = [check.name(e) for e in check.entries]
    free = check.fat.count(0) * check.bs
    if 'Quarry' not in names or 'System' not in names or 'Finder' not in names:
        raise SystemExit('disk is missing Quarry, System, or Finder: ' + ' '.join(names))
    if free < 40000:
        raise SystemExit('only %d bytes free; a 37K save does not fit' % free)
    # 512K only. copy_disks reads disks/ and DISK_512K. This is not a
    # startup-only disk: the running System opens the Quarry application.
    out = ROOT / 'disks/512K' / 'Quarry.dsk'
    out.write_bytes(image)
    print(out, 'free', free, 'files', names)

if __name__ == '__main__':
    main()
