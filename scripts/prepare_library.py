#!/usr/bin/env python3
"""Prepare a complete software library for normal microSD file copying."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mac_software import disk_path, installed_disks, library

def prepare_all(output, selected=None):
    selected = selected or library()[0]
    images = []
    for entry in installed_disks():
        data = disk_path(entry['id']).read_bytes()
        if len(data) != 409600 or data[1024:1026] != bytes.fromhex('d2d7'):
            raise ValueError('Invalid 400K MFS image: ' + entry['id'])
        images.append((entry, data))
    boot = next((data for entry, data in images if entry['id'] == selected), None)
    if boot is None:
        raise ValueError('Selected default disk is not installed: ' + selected)
    if boot[:2] != b'LK':
        raise ValueError('Selected BOOT.DSK is not a bootable disk')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    (output / 'LIBRARY').mkdir()
    (output / 'BOOT.DSK').write_bytes(boot)
    manifest = {'default': selected, 'boot_sha256': hashlib.sha256(boot).hexdigest(), 'disks': []}
    for entry, data in images:
        name = entry['id'] + '.dsk'
        (output / 'LIBRARY' / name).write_bytes(data)
        manifest['disks'].append({'id': entry['id'], 'label': entry['label'], 'file': 'LIBRARY/' + name,
                                  'sha256': hashlib.sha256(data).hexdigest()})
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (output / 'README.txt').write_text(
        'Copy BOOT.DSK and LIBRARY to the root of your MBR/FAT32 microSD card.\n'
        'The FPGA boots BOOT.DSK automatically; Finder shows applications inside it.\n'
        'To choose another disk, back up your current BOOT.DSK if it has saves, then\n'
        'copy the desired LIBRARY/*.dsk over BOOT.DSK using your computer. Eject safely.\n'
        'The FPGA currently loads one image per boot; LIBRARY is not an on-board disk menu.\n'
        'No physical device was written by this tool. Experimental hardware acceptance is pending.\n')
    return output

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'software/microsd-library', help='New output directory; never overwrites an existing package')
    parser.add_argument('--software', help='Disk ID for BOOT.DSK; default is shared with the GUI/browser')
    args = parser.parse_args()
    try:
        print('Prepared:', prepare_all(args.output, args.software))
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + '\n')

if __name__ == '__main__':
    main()
