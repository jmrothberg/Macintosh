#!/usr/bin/env python3
"""Add installed Mac images to a mounted card/folder without replacing saved disks."""
import argparse
import hashlib
import os
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mac_software import installed_disks, disk_path, library
from software.personalize_finder import personalize_disk


def copy_disks(destination, entries=None, default=None):
    destination = Path(destination)
    if not destination.is_dir():
        raise ValueError("Destination must be an existing mounted card or staging directory")
    if destination.is_symlink():
        raise ValueError("Use the actual card directory, not a symbolic link")
    entries = installed_disks() if entries is None else entries
    default = library()[0] if default is None else default
    prepared = []
    names = set()
    for entry in entries:
        data = disk_path(entry['id']).read_bytes()
        if len(data) != 409600 or data[1024:1026] != b'\xd2\xd7':
            raise ValueError('Not a raw 400K MFS disk: ' + entry['id'])
        data = personalize_disk(data)
        # Stable 8.3 names work without a long-filename parser in hardware.
        name = 'BOOT.DSK' if entry['id'] == default else hashlib.sha256(entry['id'].encode()).hexdigest()[:8].upper() + '.DSK'
        if name in names:
            raise ValueError('Duplicate target filename: ' + name)
        names.add(name)
        prepared.append((entry['label'], name, data))
    if 'BOOT.DSK' not in names:
        raise ValueError('Default boot disk is not installed')
    result = []
    existing = {p.name.upper(): p for p in destination.iterdir()}
    for label, name, data in prepared:
        # Case-insensitive check also protects saves on a Linux staging folder.
        if name in existing:
            result.append((name, 'kept existing', label))
            continue
        path = destination / name
        created = False
        try:
            with path.open('xb') as output:
                created = True
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
        except FileExistsError:
            result.append((name, 'kept existing', label))
            continue
        except BaseException:
            # Only remove this invocation's incomplete new file.
            if created: path.unlink(missing_ok=True)
            raise
        result.append((name, 'added', label))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path, help='Existing mounted FAT32 card or staging folder; no formatting')
    args = parser.parse_args()
    try:
        for name, action, label in copy_disks(args.destination):
            print(f'{action}: {name} — {label}')
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + '\n')
    print('Existing files were preserved. Safely eject the card before using it on FPGA.')
    print('The native Disks menu reads the card directory and Macintosh volume labels.')

if __name__ == '__main__':
    main()
