#!/usr/bin/env python3
"""Check that a static Macintosh release includes its automatic boot assets."""
import argparse
import json
from pathlib import Path


def verify(root):
    root = Path(root).resolve()
    errors = []
    required = {
        'index.html', 'app.js', 'launch.js', 'mobile-keyboard.js',
        'vendor/mac128.js', 'vendor/mac128.wasm',
        'vendor/mac512.js', 'vendor/mac512.wasm',
        'apple-touch-icon.png', 'local-default.rom', 'local-library.json',
    }
    catalog_path = root / 'local-library.json'
    if catalog_path.is_file():
        catalog = json.loads(catalog_path.read_text())
        disks = catalog.get('disks', [])
        if not any(d.get('id') == catalog.get('default') for d in disks):
            errors.append('Default boot disk is not in the catalog')
        for disk in disks:
            required.add(disk['url'])
    for name in sorted(required):
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            errors.append('Missing startup asset: ' + name)
        elif not path.stat().st_size:
            errors.append('Empty startup asset: ' + name)
    rom = root / 'local-default.rom'
    if rom.is_file() and rom.stat().st_size != 65536:
        errors.append('Default ROM must be exactly 65536 bytes')
    html = root / 'index.html'
    if html.is_file() and 'rel="apple-touch-icon"' not in html.read_text():
        errors.append('Home Screen icon is not declared')
    return errors, len(required)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    errors, count = verify(args.directory)
    for error in errors:
        print('FAIL:', error)
    if errors:
        raise SystemExit(1)
    print(f'PASS: {count} startup assets present, including the ROM and catalog disks')
