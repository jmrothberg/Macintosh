#!/usr/bin/env python3
"""Assemble a self-contained static emulator using locally installed media."""
import argparse
import html
import json
import shutil
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mac_software import browser_disk_path, browser_disks, library
from software.personalize_finder import personalize_disk

def prepare(output, url):
    output = Path(output)
    rom = ROOT / 'roms/Macintosh-128K-28BA61CE.rom'
    if rom.stat().st_size != 65536:
        raise ValueError('Expected original 64 KiB Macintosh ROM')
    entries = browser_disks()
    if not entries or library()[0] not in [e['id'] for e in entries]:
        raise ValueError('Default software disk is missing')
    shutil.copytree(ROOT / 'desktop/web-emulator', output,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copyfile(rom, output / 'local-default.rom')
    (output / 'local-disks').mkdir()
    catalog = {'default': library()[0], 'disks': []}
    for entry in entries:
        name = entry['id'] + '.dsk'
        raw = browser_disk_path(entry['id']).read_bytes()
        # 800K images are browser-only and are not Finder-personalized.
        if len(raw) == 409600 and raw[1024:1026] == bytes.fromhex('d2d7'):
            raw = personalize_disk(raw)
        (output / 'local-disks' / name).write_bytes(raw)
        item = {**entry, 'url': 'local-disks/' + name}
        # The menu uses the served file, not the catalog id.
        if entry.get('companion'):
            item['companion'] = 'local-disks/' + entry['companion'] + '.dsk'
        catalog['disks'].append(item)
    (output / 'local-library.json').write_text(json.dumps(catalog, indent=2)+'\n')
    shutil.copyfile(ROOT / 'a100t/build/boot.png', output / 'social-startup.png')
    base = url.rstrip('/')
    for name in ('index.html', '512.html'):
        p = output / name
        canonical = base + ('/' if name == 'index.html' else '/512.html')
        tags = '\n'.join(f'<meta property="{key}" content="{html.escape(value, quote=True)}">' for key,value in {
            'og:title': "JMR’s Macintosh in your Browser",
            'og:description': 'Run the original Macintosh in your browser. MacPaint, MacWrite and classic games.',
            'og:type': 'website', 'og:url': canonical,
            'og:image': base+'/social-startup.png',
            'og:image:width': '1024', 'og:image:height': '684',
            'twitter:card': 'summary_large_image'}.items())
        p.write_text(p.read_text().replace('</head>', tags+'\n</head>'))
    return output

if __name__ == '__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output', type=Path, required=True, help='New directory; never overwrites an existing build')
    ap.add_argument('--url', required=True, help='Absolute deployed URL for social preview metadata')
    args=ap.parse_args()
    print(prepare(args.output, args.url))
