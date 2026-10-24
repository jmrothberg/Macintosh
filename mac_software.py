"""Shared defaults and automatic discovery of raw game disks."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def _allowed(path):
    path = path.resolve()
    return path.suffix.lower() == '.dsk' and any(path.is_relative_to((ROOT / folder).resolve()) for folder in ('disks', 'games'))

def library():
    config = json.loads((ROOT / 'software/library.json').read_text())
    entries = list(config['disks'])
    catalog = ROOT / 'software/catalog-games.json'
    if catalog.exists():
        entries.extend(json.loads(catalog.read_text())['disks'])
    known_paths = {(ROOT / entry['image']).resolve() for entry in entries}
    # Only discover the shallow games folder, never saved working disks.
    for path in sorted((ROOT / 'games').glob('*.dsk')):
        if path.resolve() in known_paths or not _allowed(path):
            continue
        data = path.read_bytes()
        if len(data) != 409600 or data[1024:1026] != bytes.fromhex('d2d7'):
            continue
        slug = re.sub('[^a-z0-9]+', '-', path.stem.lower()).strip('-') or 'disk'
        key = 'game-' + slug + '-' + hashlib.sha256(path.name.encode()).hexdigest()[:6]
        length = data[1060]
        label = data[1061:1061+length].decode('mac_roman') if 0 < length <= 27 else path.stem
        entries.append({'id': key, 'label': label, 'image': str(path.relative_to(ROOT)),
                        'programs': [], 'tested_128k': False, 'discovered': True})
    seen = set()
    for entry in entries:
        key = entry['id']
        if key in seen or not key or any(c not in 'abcdefghijklmnopqrstuvwxyz0123456789-' for c in key):
            raise ValueError('Invalid or duplicate software ID: ' + key)
        seen.add(key)
        if not _allowed(ROOT / entry['image']):
            raise ValueError('Library images must be .dsk files inside disks/ or games/')
    return config['default'], entries

def disk_path(key=None):
    default, entries = library()
    key = key or default
    for entry in entries:
        if entry['id'] == key:
            return (ROOT / entry['image']).resolve()
    raise ValueError('Unknown software disk: ' + key)

def installed_disks():
    return [entry for entry in library()[1] if (ROOT / entry['image']).is_file()]

def _disk_512k_dir():
    # Browser-only. The FPGA and microSD copy stay on disks/.
    for path in ROOT.iterdir():
        if path.is_dir() and path.name.lower() == 'disk_512k':
            return path
    return None

def _volume_label(data, fallback):
    if len(data) > 1061 and data[1024:1026] in (bytes.fromhex('d2d7'), b'BD'):
        length = data[1060]
        if 0 < length <= 27:
            return data[1061:1061 + length].decode('mac_roman')
    return fallback

def browser_disks():
    """HTML/JS library: disks/ plus every floppy image in DISK_512K."""
    entries = list(installed_disks())
    known = {entry['id'] for entry in entries}
    known_paths = {(ROOT / entry['image']).resolve() for entry in entries}
    folder = _disk_512k_dir()
    if folder is None:
        return entries
    for path in sorted(folder.glob('*.dsk')):
        if not path.is_file() or path.resolve() in known_paths:
            continue
        data = path.read_bytes()
        # 400K MFS or 800K. Anything else is not a disk this emulator can insert.
        if len(data) not in (409600, 819200):
            continue
        slug = re.sub('[^a-z0-9]+', '-', path.stem.lower()).strip('-') or 'disk'
        key = 'game-' + slug + '-' + hashlib.sha256(path.name.encode()).hexdigest()[:6]
        if key in known:
            continue
        known.add(key)
        entries.append({'id': key, 'label': _volume_label(data, path.stem),
                        'image': str(path.relative_to(ROOT)), 'programs': [],
                        'tested_128k': False, 'discovered': True, 'browser_only': True})
    # "Dark Castle 1" is the startup disk. "Dark Castle 2" belongs in the other
    # drive. The FPGA list never includes these entries.
    by_label = {entry['label']: entry for entry in entries if entry.get('browser_only')}
    for entry in entries:
        label = entry.get('label', '')
        if entry.get('browser_only') and label.endswith(' 1') and label[:-1] + '2' in by_label:
            entry['boot'] = True
            entry['companion'] = by_label[label[:-1] + '2']['id']
    return entries

def browser_disk_path(key):
    for entry in browser_disks():
        if entry['id'] == key:
            return (ROOT / entry['image']).resolve()
    raise ValueError('Unknown software disk: ' + key)
