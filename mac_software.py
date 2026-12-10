"""Shared defaults and automatic discovery of raw game disks."""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Build input for Missile & Orion. Same games, so it is not mounted again.
# Quarry BOOT.dsk in disks/ is a leftover copy. The game needs 512K and
# lives in DISK_512K, which copy_disks and the browser both read.
_SKIP = {'games-128k.dsk', 'Quarry BOOT.dsk'}

def _library_dir():
    # The one disk folder for the browser, the RTL simulator and the microSD copy.
    return ROOT / 'disks'

def _allowed(path):
    path = path.resolve()
    # Only files directly in disks/. A *-macpaint.dsk file is the simulator's startup copy.
    name = path.name
    return (path.suffix.lower() == '.dsk' and path.parent == _library_dir().resolve()
            and name not in _SKIP and not name.endswith('-macpaint.dsk'))

def discovered_disk_id(path):
    """Stable catalog ID shared by card preparation and USB transfer."""
    slug = re.sub('[^a-z0-9]+', '-', path.stem.lower()).strip('-') or 'disk'
    return 'game-' + slug + '-' + hashlib.sha256(path.name.encode()).hexdigest()[:6]

def library():
    config = json.loads((ROOT / 'software/library.json').read_text())
    entries = list(config['disks'])
    catalog = ROOT / 'software/catalog-games.json'
    if catalog.exists():
        entries.extend(json.loads(catalog.read_text())['disks'])
    known_paths = {(ROOT / entry['image']).resolve() for entry in entries}
    # Files placed directly in disks/. Subfolders are not part of the shared set.
    for path in sorted(_library_dir().glob('*.dsk')):
        if path.resolve() in known_paths or not _allowed(path):
            continue
        data = path.read_bytes()
        if len(data) != 409600 or data[1024:1026] != bytes.fromhex('d2d7'):
            continue
        key = discovered_disk_id(path)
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
            raise ValueError('Library images must be .dsk files directly inside disks/')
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
    # Shared with disks/. copy_disks.py puts both folders on the FPGA card.
    current = ROOT / "disks/512K"
    if current.is_dir():
        return current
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
        # 400K or 800K MFS only. The 64K ROM cannot mount HFS ('BD'), so an HFS
        # image would appear in this menu but fail to insert as "not a Macintosh
        # disk" (happened with Mac Tetris 1.2, 2026-10-24). Skip it here instead.
        if len(data) not in (409600, 819200) or data[1024:1026] != bytes.fromhex('d2d7'):
            continue
        key = discovered_disk_id(path)
        if key in known:
            continue
        known.add(key)
        entries.append({'id': key, 'label': _volume_label(data, path.stem),
                        'image': str(path.relative_to(ROOT)), 'programs': [],
                        'tested_128k': False, 'discovered': True, 'browser_only': True})
    # A filename pair such as uninvited.dsk and uninvited-2.dsk boots from the
    # first disk and puts the second in the other drive. "Name 1" / "Name 2"
    # labels do the same. Chessmaster is not a pair and is not a boot disk.
    # Balance of Power and both Ancient Art copies only run when the Mac starts
    # from that disk. The rebuilt Ancient Art images bomb, so those stay insert-only.
    by_label = {entry['label']: entry for entry in entries if entry.get('browser_only')}
    by_stem = {}
    for entry in entries:
        if entry.get('browser_only'):
            by_stem[Path(entry['image']).stem] = entry
    for entry in entries:
        if not entry.get('browser_only'):
            continue
        stem = Path(entry['image']).stem
        # "Dark Castle BOOT.dsk" pairs with "Dark Castle 2.dsk". The older
        # dark-castle.dsk / dark-castle-2.dsk names still pair the same way.
        base = stem[:-5] if stem.endswith(' BOOT') else stem
        # v101 and the 1985 copy are each a complete startup disk.
        # Fokker Triplane (san inc v1.0 crack) and Ultima III bomb ID=03 unless
        # the Mac starts from that disk's own System. In the second drive the
        # name appears and the click bombs.
        if base in ('balance-of-power', 'Balance of Power', 'Ancient Art of War 1985', 'Ancient Art of War v101', 'Fokker Triplane', 'Ultima III'):
            entry['boot'] = True
        # The Fokker loader hangs if the Save Games disk appears in drive 2
        # while it is still reading its own disk, so it gets no save disk.
        if base == 'Fokker Triplane':
            entry['nosave'] = True
        second = by_stem.get(base + ' 2') or by_stem.get(base + '-2')
        label = entry.get('label', '')
        if second is None and label.endswith(' 1'):
            second = by_label.get(label[:-1] + '2')
        if second is not None and second is not entry:
            entry['boot'] = True
            entry['companion'] = second['id']
        if entry.get('boot') and label.endswith(' 1'):
            entry['label'] = label[:-2] + ' BOOT'
        elif entry.get('boot') and not entry['label'].endswith(' BOOT'):
            entry['label'] = entry['label'] + ' BOOT'
    return entries

def browser_disk_path(key):
    for entry in browser_disks():
        if entry['id'] == key:
            return (ROOT / entry['image']).resolve()
    raise ValueError('Unknown software disk: ' + key)
