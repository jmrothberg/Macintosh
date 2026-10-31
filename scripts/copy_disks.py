#!/usr/bin/env python3
"""Copy installed Mac disks onto the FPGA microSD.

The source is disks/ and DISK_512K/. With no folder, a mounted FAT32 card
is used. An empty card is formatted as MBR FAT32. A card that already has
files is left alone. Write & Paint stays BOOT.DSK, the disk the FPGA boots
at power-on. A disk that only runs as the startup disk is copied under a Z
name so the Disks menu can show "- Boot" and restart the Mac onto it.
Ordinary disks come first. Each startup disk is followed immediately
by its partner, whose name starts with Y and the same seven letters.
"""
import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mac_software import disk_path, library, browser_disks
from software.personalize_finder import personalize_disk

# Desktop mounts only. Never choose an internal or boot filesystem.
_CARD_ROOTS = (Path('/media'), Path('/run/media'), Path('/mnt'))


def menu_volume(label):
    """Name stored in the floppy. The FPGA menu adds ' - Boot' for a Z file.

    The browser menu uses that same phrase. 'Frogger BOOT' in the catalogue
    becomes Frogger here, so the board shows Frogger - Boot, not PENGUIN
    or Frogger BOOT - Boot.
    """
    name = label[:-5] if label.endswith(' BOOT') else label
    return name[:27]


def volume_text(data):
    """MFS volume name. This is the name the game asks for and the menu shows."""
    length = data[1060]
    if not 0 < length <= 27:
        return ''
    return data[1061:1061 + length].decode('mac_roman')


def card_volume_name(data, label):
    """Menu name, except a numbered pair keeps the name the game asks for.

    Shadowgate looks for the disk named Shadowgate 1. Dropping the number
    makes that dialog appear even when the right disk is in the drive.
    """
    original = volume_text(data)
    if len(original) >= 3 and original[-2:] in (' 1', ' 2'):
        return original
    return menu_volume(label)


def _u16(data, offset):
    return int.from_bytes(data[offset:offset + 2], 'little')


def _u32(data, offset):
    return int.from_bytes(data[offset:offset + 4], 'little')


def _menu_dsk(entry):
    """A root entry the FPGA Disks menu will list. Same tests as fat32_image.sv."""
    if entry[0] in (0, 0xE5) or entry[11] & 0x18:
        return False
    return entry[8:11] == b'DSK' and _u32(entry, 28) == 409600


def _fat32_geometry(boot):
    if len(boot) < 512 or _u16(boot, 510) != 0xAA55 or _u16(boot, 11) != 512:
        raise ValueError('Not a FAT32 boot sector')
    spc = boot[13]
    if spc == 0 or spc & (spc - 1):
        raise ValueError('Unexpected sectors per cluster')
    fats = boot[16]
    if fats not in (1, 2) or _u16(boot, 14) == 0 or _u32(boot, 36) == 0:
        raise ValueError('Unexpected FAT32 layout')
    reserved = _u16(boot, 14)
    return {
        'spc': spc,
        'reserved': reserved,
        'fats': fats,
        'fat_sectors': _u32(boot, 36),
        'root': _u32(boot, 44),
        'data': reserved + fats * _u32(boot, 36),
    }


def _fat_next(dev, geo, cluster):
    position = (geo['reserved'] + (cluster * 4) // 512) * 512
    sector = os.pread(dev, 512, position)
    return _u32(sector, (cluster * 4) % 512) & 0x0FFFFFFF


def _cluster_lba(geo, cluster):
    return geo['data'] + (cluster - 2) * geo['spc']


def _file_sector(dev, geo, cluster, index):
    """Logical sector `index` of a file, following its cluster chain."""
    guard = 0
    while index >= geo['spc']:
        cluster = _fat_next(dev, geo, cluster)
        if cluster < 2 or cluster >= 0x0FFFFFF8:
            raise ValueError('Disk image cluster chain ended early')
        index -= geo['spc']
        guard += 1
        if guard > 800:
            raise ValueError('Disk image cluster chain is too long')
    return _cluster_lba(geo, cluster) + index


def _volume_name(dev, geo, entry):
    cluster = (_u16(entry, 20) << 16) | _u16(entry, 26)
    sector = os.pread(dev, 512, _file_sector(dev, geo, cluster, 2) * 512)
    if sector[0:2] != b'\xd2\xd7':
        return ''
    length = sector[36]
    if not 0 < length <= 27:
        return ''
    return sector[37:37 + length].decode('mac_roman')


def _read_root(dev, geo):
    """Root directory bytes and the sector addresses they came from."""
    data = bytearray()
    sectors = []
    cluster = geo['root']
    seen = set()
    while cluster < 0x0FFFFFF8:
        if cluster < 2 or cluster in seen or len(seen) >= 128:
            raise ValueError('Root directory chain is not usable')
        seen.add(cluster)
        for index in range(geo['spc']):
            lba = _cluster_lba(geo, cluster) + index
            sectors.append(lba)
            data += os.pread(dev, 512, lba * 512)
        cluster = _fat_next(dev, geo, cluster)
    return data, sectors


def _directory_atoms(data):
    """Split the root into menu disks and everything else, stopping at the end marker."""
    atoms = []
    position = 0
    long_name = []
    while position + 32 <= len(data):
        entry = bytes(data[position:position + 32])
        if entry[0] == 0:
            return atoms, position
        if entry[11] == 0x0F and entry[0] != 0xE5:
            long_name.append(entry)
            position += 32
            continue
        blob = long_name + [entry]
        long_name = []
        kind = 'dsk' if entry[0] != 0xE5 and _menu_dsk(entry) else 'other'
        atoms.append((kind, blob))
        position += 32
    raise ValueError('Root directory has no end marker')


def reorder_menu_directory(device):
    """Put ordinary 400K disks before boot disks in the FAT root.

    The FPGA Disks menu lists files in the order it finds them. Only those
    directory records are rearranged. The disk images themselves stay put.
    """
    device = str(device)
    for line in Path('/proc/mounts').read_text().splitlines():
        if line.split()[0] == device:
            raise ValueError(device + ' is still mounted. Unmount it before reordering the menu.')
    flags = os.O_RDWR
    if hasattr(os, 'O_CLOEXEC'):
        flags |= os.O_CLOEXEC
    dev = os.open(device, flags)
    try:
        geo = _fat32_geometry(os.pread(dev, 512, 0))
        data, sectors = _read_root(dev, geo)
        atoms, end = _directory_atoms(data)
        disks = []
        pair_volume = {}
        pending = []
        for kind, blob in atoms:
            if kind != 'dsk':
                continue
            short = blob[-1]
            volume = _volume_name(dev, geo, short)
            # Y shares the seven letters of its Z disk and is written right after it.
            lead = short[0]
            # The seven letters after Z and Y are a hash, so sorting on them
            # scrambles the pairs. Both files of a pair use the startup disk's name.
            pair = bytes(short[1:8])
            if lead == ord('Z'):
                pair_volume[pair] = volume.casefold().encode('ascii', 'replace')
            pending.append((lead, pair, volume, blob))
        for lead, pair, volume, blob in pending:
            if lead == ord('Z'):
                rank = (1, pair_volume[pair], 0)
            elif lead == ord('Y'):
                rank = (1, pair_volume.get(pair, volume.casefold().encode('ascii', 'replace')), 1)
            else:
                rank = (0, volume.casefold().encode('ascii', 'replace'), pair)
            disks.append((lead == ord('Z'), rank, volume, blob))
        ordered_items = sorted(disks, key=lambda item: item[1])
        ordered = [item[3] for item in ordered_items]
        if [blob for _kind, blob in atoms if _kind == 'dsk'] == ordered:
            print('Disks menu is already in order.')
            return
        rebuilt = bytearray()
        cursor = iter(ordered)
        for kind, blob in atoms:
            rebuilt += b''.join(next(cursor) if kind == 'dsk' else blob)
        rebuilt += data[end:end + 32]
        if len(rebuilt) != end + 32:
            raise ValueError('Menu reorder changed the directory size')
        previous = bytes(data[:len(rebuilt)])
        data[:len(rebuilt)] = rebuilt
        def write_root():
            for index, lba in enumerate(sectors):
                os.pwrite(dev, bytes(data[index * 512:(index + 1) * 512]), lba * 512)
            os.fsync(dev)
        try:
            write_root()
            check, _sectors = _read_root(dev, geo)
            if check[:len(rebuilt)] != rebuilt:
                raise ValueError('Menu directory did not read back')
        except Exception:
            data[:len(previous)] = previous
            write_root()
            raise
        for boot, _rank, volume, _blob in ordered_items:
            print(('boot  ' if boot else 'disk  ') + volume)
    finally:
        os.close(dev)
    print('Disks menu order updated.')


def report_order(results):
    """Ordinary disks first, then boot disks. Each group is alphabetical.

    A boot disk's catalogue label ends in ' BOOT'. Write & Paint does not,
    so it stays with the ordinary disks even though its card file is BOOT.DSK.
    """
    def shown(item):
        name, _action, label = item
        return menu_volume(label) if label else name
    # A Y file does not end in BOOT. Pair it with the Z file that shares its
    # seven letters, and sort that pair by the startup disk's name.
    boot_name = {}
    for name, _action, label in results:
        stem = name.upper().split('.')[0]
        if len(stem) == 8 and stem.startswith('Z'):
            boot_name[stem[1:]] = shown((name, _action, label)).casefold()
    def key(item):
        name, _action, label = item
        text = shown(item).casefold()
        stem = name.upper().split('.')[0]
        if len(stem) == 8 and stem[:1] in 'ZY' and stem[1:] in boot_name:
            return (1, boot_name[stem[1:]], 0 if stem.startswith('Z') else 1, text)
        return (1 if label.endswith(' BOOT') else 0, text, 0, text)
    return sorted(results, key=key)


def set_volume_name(data, name):
    """Write the MFS volume name the Disks menu and Finder both read.

    Only the 28-byte name field is changed. A folder or file that still
    has the old title, such as PENGUIN inside Transylvania, is left alone.
    """
    data = bytearray(data)
    raw = name.encode('mac_roman')[:27]
    def write(offset):
        data[offset] = len(raw)
        data[offset + 1:offset + 1 + 27] = raw.ljust(27, b' ')
    write(1060)
    # Backup MDB. Skip images whose backup block is not a Macintosh volume.
    if data[408576:408578] == b'\xd2\xd7':
        write(408612)
    return bytes(data)


def _stamp_volume(path, name):
    """Give an existing card image the menu name without replacing its saves."""
    current = path.read_bytes()
    if len(current) != 409600 or current[1024:1026] != b'\xd2\xd7':
        return
    updated = set_volume_name(current, name)
    if updated == current:
        return
    with path.open('r+b') as output:
        output.seek(0)
        output.write(updated)
        output.flush()
        os.fsync(output.fileno())


def menu_file_order(entries):
    """Ordinary disks, then each startup disk with its partner right after it.

    The FPGA mounts that next file when a - Boot disk is chosen. A startup
    disk with no partner, such as Fokker, is followed by another startup disk
    or by the end of the list, so the other drive is left alone.
    """
    by_id = {entry['id']: entry for entry in entries}
    companion_ids = {entry['companion'] for entry in entries if entry.get('companion') in by_id}
    def vol(entry):
        return (menu_volume(entry['label']).casefold(), entry['id'])
    ordinary = [entry for entry in entries if not entry.get('boot') and entry['id'] not in companion_ids]
    pairs = [entry for entry in entries if entry.get('companion') in by_id]
    solos = [entry for entry in entries if entry.get('boot') and entry.get('companion') not in by_id]
    ordered = sorted(ordinary, key=vol)
    for boot in sorted(pairs, key=vol):
        ordered.append(boot)
        ordered.append(by_id[boot['companion']])
    ordered.extend(sorted(solos, key=vol))
    return ordered


def card_filename(entry, boot_id, entries=None):
    """8.3 name on the card. BOOT.DSK is the power-on disk.

    A boot-only game starts with Z. Its partner starts with Y and the same
    seven letters, and the directory places that file next. Neither letter is
    hex, so neither collides with a normal hash name. The FPGA reads Z as
    "- Boot" and mounts the following file.
    """
    if entry['id'] == boot_id:
        return 'BOOT.DSK'
    partner_of = next((other for other in entries or []
                       if other.get('companion') == entry['id'] and other['id'] != boot_id), None)
    if partner_of is not None:
        return 'Y' + hashlib.sha256(partner_of['id'].encode()).hexdigest()[:7].upper() + '.DSK'
    stem = hashlib.sha256(entry['id'].encode()).hexdigest()[:8].upper()
    if entry.get('boot'):
        return 'Z' + stem[:7] + '.DSK'
    return stem + '.DSK'


def legacy_filename(entry_id):
    """Name used before boot-only games were marked with a leading Z."""
    return hashlib.sha256(entry_id.encode()).hexdigest()[:8].upper() + '.DSK'


def boot_choice(entries, default=None):
    """Pick BOOT.DSK. Write & Paint stays the power-on disk.

    An explicit choice wins; otherwise the library default when it is
    installed; otherwise the first disk. Boot-only games stay as their own
    files so the Disks menu can restart onto any of them.
    """
    if not entries:
        raise ValueError('No disks to copy')
    if default is not None and not any(entry['id'] == default for entry in entries):
        raise ValueError('Not an installed disk: ' + default)
    if default is None:
        preferred = library()[0]
        default = preferred if any(entry['id'] == preferred for entry in entries) else entries[0]['id']
    return default, [entry for entry in entries if entry.get('boot') and entry['id'] != default]


def copy_disks(destination, entries=None, default=None):
    destination = Path(destination)
    if not destination.is_dir():
        raise ValueError("Destination must be an existing mounted card or staging directory")
    if destination.is_symlink():
        raise ValueError("Use the actual card directory, not a symbolic link")
    entries = browser_disks() if entries is None else entries
    default = boot_choice(entries, default)[0]
    prepared = []
    names = set()
    known = set()  # Bytes this library can stage; tells our BOOT.DSK from a user's own disk.
    for entry in entries:
        # Catalogue disks live in disks/. DISK_512K images carry their own path.
        image = entry.get('image')
        data = (ROOT / image).read_bytes() if image else disk_path(entry['id']).read_bytes()
        if len(data) != 409600 or data[1024:1026] != b'\xd2\xd7':
            raise ValueError('Not a raw 400K MFS disk: ' + entry['id'])
        known.add(data)  # prepare_microsd.py stages raw bytes.
        data = personalize_disk(data)
        # Same words as the browser menu. Boot disks are the game name; the
        # FPGA adds " - Boot" because the file name starts with Z.
        # A pair keeps "Name 1" / "Name 2" so the game recognizes its disk.
        data = set_volume_name(data, card_volume_name(data, entry['label']))
        known.add(data)  # copy_disks stages personalized bytes.
        # Stable 8.3 names work without a long-filename parser in hardware.
        name = card_filename(entry, default, entries)
        if name in names:
            raise ValueError('Duplicate target filename: ' + name)
        names.add(name)
        prepared.append((entry, name, data))
    if 'BOOT.DSK' not in names:
        raise ValueError('Default boot disk is not installed')
    # True when the disk going to BOOT.DSK only runs as the startup disk.
    boot_winner = any(entry['id'] == default and entry.get('boot') for entry in entries)
    result = []
    existing = {p.name.upper(): p for p in destination.iterdir()}
    for entry, name, data in prepared:
        label = entry['label']
        # Case-insensitive check also protects saves on a Linux staging folder.
        legacy = legacy_filename(entry['id'])
        # An earlier copy used the plain hash name. Rename a Z or Y file onto
        # that image. A Y partner keeps its saves; a Z file renames only when
        # the bytes are still the library image.
        if name != 'BOOT.DSK' and name not in existing and legacy in existing and (entry.get('boot') or name.startswith('Y')):
            current = existing[legacy].read_bytes()
            saved_partner = name.startswith('Y') and len(current) == 409600
            if current == data or current in known or saved_partner:
                target = destination / name
                existing[legacy].rename(target)
                existing[name] = target
                del existing[legacy]
                _stamp_volume(target, volume_text(data))
                result.append((name, 'renamed', label))
                continue
        if name in existing:
            if name != 'BOOT.DSK':
                # A game already on the card keeps its saves. The volume name
                # still changes, so an old PENGUIN or $$$$$ label matches the menu.
                _stamp_volume(existing[name], volume_text(data))
                result.append((name, 'kept existing', label))
                continue
            current = existing[name].read_bytes()
            if current == data:
                result.append((name, 'kept existing', label))
            elif current in known:
                # The card's BOOT.DSK is a byte-exact library copy, so replacing
                # it loses nothing. This is how the boot disk is switched.
                with existing[name].open('wb') as output:
                    output.write(data)
                    output.flush()
                    os.fsync(output.fileno())
                result.append((name, 'replaced', label))
            else:
                # A foreign BOOT.DSK may be the user's own disk; never touch it.
                # Only a boot-only disk reports 'blocked'; a normal default keeps
                # the historical silent 'kept existing'.
                result.append((name, 'blocked' if boot_winner else 'kept existing', label))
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
    # An earlier copy used different 8.3 names, so the same game was listed twice.
    # Drop those leftover images. The names written above are the current set.
    for path in list(destination.iterdir()):
        if path.is_file() and path.suffix.upper() == '.DSK' and path.name.upper() not in names:
            path.unlink()
            result.append((path.name.upper(), 'removed', ''))
    return result


def cards_from_lsblk(data):
    """Mounted USB FAT32 volumes. The FPGA reads FAT32, not exFAT or ext4."""
    found = []
    def walk(nodes, usb=False):
        for node in nodes:
            this_usb = usb or node.get('tran') == 'usb' or node.get('rm') in (True, 1, '1')
            mount = node.get('mountpoint') or ''
            if this_usb and mount and (node.get('fstype') or '').lower() == 'vfat':
                path = Path(mount)
                if any(path.is_relative_to(root) for root in _CARD_ROOTS):
                    found.append({'path': path, 'label': node.get('label') or '', 'size': node.get('size') or ''})
            walk(node.get('children') or [], this_usb)
    walk(data.get('blockdevices') or [])
    unique = []
    seen = set()
    for card in found:
        key = str(card['path'])
        if key not in seen:
            seen.add(key)
            unique.append(card)
    return unique

def drive_list():
    try:
        raw = subprocess.check_output(
            ['lsblk', '-J', '-o', 'NAME,PATH,RM,TRAN,FSTYPE,LABEL,MOUNTPOINT,SIZE,TYPE'], text=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise ValueError('Could not list drives to find a microSD card') from error
    return json.loads(raw)

def mounted_cards():
    return cards_from_lsblk(drive_list())

def _device(node):
    path = node.get('path') or ''
    if path:
        return path
    name = node.get('name') or ''
    return '/dev/' + name if name else ''

def _present(size):
    """False for an empty reader slot. lsblk reports that slot as 0B."""
    if isinstance(size, int):
        return size > 0
    text = str(size or '').strip()
    if text.isdigit():
        return int(text) > 0
    return text not in ('', '0', '0B', '0b')

def _mounts(node):
    found = [node['mountpoint']] if node.get('mountpoint') else []
    for child in node.get('children') or []:
        found.extend(_mounts(child))
    return found

def _usb_disk(node):
    return node.get('type') in (None, 'disk') and (
        node.get('tran') == 'usb' or node.get('rm') in (True, 1, '1'))

def _entry_count(path):
    try:
        return sum(1 for _ in Path(path).iterdir())
    except OSError as error:
        raise ValueError(f'Could not read {path} to see if the card is empty') from error

def empty_cards_from_lsblk(data, file_count):
    """USB cards with no files. These can be formatted as MBR FAT32.

    A mounted FAT32 card is handled elsewhere and is not returned. A card
    with any file, more than one partition, or a system mount is not returned.
    file_count is injected so tests never look at a real device.
    """
    found = []
    for disk in data.get('blockdevices') or []:
        if not _usb_disk(disk) or not _present(disk.get('size')):
            continue
        mounts = _mounts(disk)
        if any(mount in ('/', '/boot', '/boot/efi', '/home') or mount.startswith('/boot/') for mount in mounts):
            continue
        parts = [child for child in (disk.get('children') or []) if child.get('type') in (None, 'part')]
        if any((part.get('fstype') or '').lower() == 'vfat' for part in parts):
            continue
        if not parts and not (disk.get('fstype') or ''):
            found.append({'device': _device(disk), 'kind': 'disk', 'fstype': '',
                          'size': disk.get('size') or '', 'mountpoint': ''})
            continue
        if len(parts) != 1:
            continue
        part = parts[0]
        mount = part.get('mountpoint') or ''
        if mount and not any(Path(mount).is_relative_to(root) for root in _CARD_ROOTS):
            continue
        if mount and file_count(Path(mount)) != 0:
            continue
        if not mount and (part.get('fstype') or ''):
            continue
        found.append({'device': _device(part), 'kind': 'partition', 'fstype': part.get('fstype') or '',
                      'size': part.get('size') or disk.get('size') or '', 'mountpoint': mount})
    return found

def _udisks(device, interface, method, signature, *args):
    # The card device is root:disk. udisks formats a removable drive for the
    # logged-in user, so this does not need a root shell.
    name = str(device).rsplit('/', 1)[-1]
    command = ['busctl', 'call', '--system', 'org.freedesktop.UDisks2',
               '/org/freedesktop/UDisks2/block_devices/' + name,
               interface, method, signature, *map(str, args)]
    result = subprocess.run(command, text=True, capture_output=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or 'udisks refused the request').strip()
        raise ValueError(f'Could not prepare {device}: {detail}')
    return result.stdout

def _mount_device(device):
    result = subprocess.run(['udisksctl', 'mount', '-b', str(device)], text=True, capture_output=True)
    text = ((result.stdout or '') + (result.stderr or '')).strip()
    if result.returncode != 0:
        raise ValueError(f'Formatted {device} but could not mount it: {text}')
    marker = ' at '
    if marker not in text:
        raise ValueError(f'Formatted {device} but the mount path was not reported: {text}')
    return Path(text.split(marker, 1)[1].strip().rstrip('.'))

def _check_cluster(mount):
    """The FAT32 controller accepts 1 to 128 sectors per cluster."""
    probe = Path(mount) / '.cluster-probe'
    probe.write_bytes(b'x')
    try:
        os.sync()
        blocks = probe.stat().st_blocks
    finally:
        probe.unlink(missing_ok=True)
    if blocks > 128:
        raise ValueError(
            f'The new FAT32 volume uses {blocks} sectors per cluster. The FPGA accepts 1 to 128.')

def format_empty_card(card):
    """Format one empty card as MBR type 0x0c, FAT32, 512-byte sectors."""
    device = card['device']
    kind = card.get('fstype') or 'blank'
    print(f"Formatting empty card {device} ({kind}, {card.get('size') or ''}) as FAT32")
    if card.get('mountpoint'):
        result = subprocess.run(['udisksctl', 'unmount', '-b', device], text=True, capture_output=True)
        if result.returncode != 0:
            detail = ((result.stderr or '') + (result.stdout or '')).strip()
            raise ValueError(f'Could not unmount {device} before formatting: {detail}')
    if card.get('kind') == 'disk':
        # 1 MiB offset, size 0 means the rest of the disk. Type 0x0c is FAT32 LBA.
        # MBR has no partition name. The FAT volume label is MACINTOSH.
        created = _udisks(device, 'org.freedesktop.UDisks2.PartitionTable', 'CreatePartitionAndFormat',
                          'ttssa{sv}sa{sv}', 1048576, 0, '0x0c', '', 0,
                          'vfat', 2, 'label', 's', 'MACINTOSH', 'no-discard', 'b', 'true')
        device = '/dev/' + created.strip().split('/')[-1].strip('"')
    else:
        # no-discard skips a full-card trim. update-partition-type sets 0x0c.
        _udisks(device, 'org.freedesktop.UDisks2.Block', 'Format', 'sa{sv}',
                'vfat', '3', 'label', 's', 'MACINTOSH',
                'update-partition-type', 'b', 'true', 'no-discard', 'b', 'true')
        part_type = subprocess.check_output(['lsblk', '-n', '-o', 'PARTTYPE', device], text=True).strip().lower()
        if part_type not in ('0x0b', '0x0c', '0xb', '0xc'):
            _udisks(device, 'org.freedesktop.UDisks2.Partition', 'SetType', 'sa{sv}', '0x0c', '0')
    mount = _mount_device(device)
    _check_cluster(mount)
    return mount

def select_destination(pick=None):
    ready = mounted_cards()
    if ready:
        return choose_card(ready, pick)
    blanks = empty_cards_from_lsblk(drive_list(), _entry_count)
    if len(blanks) == 1:
        return format_empty_card(blanks[0])
    if not blanks:
        raise ValueError(
            'No microSD card found. Insert the card and run this again. '
            'An empty card is formatted as FAT32. A card that already has files is left alone.')
    if pick is None:
        lines = '\n'.join(f"  {card['device']} ({card['fstype'] or 'blank'})" for card in blanks)
        raise ValueError('More than one empty card is inserted. Run this in a terminal to choose one:\n' + lines)
    # pick is the FAT32 chooser. Empty cards are not mounted yet, so ask here.
    return format_empty_card(prompt_blank(blanks))

def order_card_files(destination):
    """Rewrite the card directory as ordinary disks, then each pair.

    The FPGA menu lists files in directory order. A Z file is a startup disk.
    The Y file with the same seven letters is its partner and comes next.
    """
    destination = Path(destination)
    current = [destination / name for name in os.listdir(destination)
               if name.upper().endswith('.DSK') and (destination / name).is_file()]
    # Sort a pair by the startup disk's name. The letters after Z and Y are a
    # hash, and sorting on that hash scrambles the pairs.
    pair_volume = {}
    for path in current:
        stem = path.name.upper().split('.')[0]
        if stem.startswith('Z'):
            pair_volume[stem[1:]] = volume_text(path.read_bytes()).casefold()
    def key(path):
        stem = path.name.upper().split('.')[0]
        if stem.startswith('Z'):
            return (1, pair_volume[stem[1:]], 0, path.name.upper())
        if stem.startswith('Y'):
            return (1, pair_volume.get(stem[1:], volume_text(path.read_bytes()).casefold()), 1, path.name.upper())
        return (0, volume_text(path.read_bytes()).casefold(), 0, path.name.upper())
    ordered = sorted(current, key=key)
    if [path.name.upper() for path in current] == [path.name.upper() for path in ordered]:
        print('Disks menu is already in order.')
        return
    written = []
    removed = False
    try:
        for index, path in enumerate(ordered):
            temp = destination / f'T{index:07d}.DSK'
            if temp.exists():
                raise ValueError('Temporary name already on the card: ' + temp.name)
            data = path.read_bytes()
            with temp.open('wb') as output:
                output.write(data)
                output.flush()
                os.fsync(output.fileno())
            written.append((temp, path.name))
        for path in ordered:
            path.unlink()
            removed = True
        for temp, name in written:
            temp.rename(destination / name)
        dirfd = os.open(destination, os.O_RDONLY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    except BaseException:
        # A failed rewrite puts the original file back under its own name.
        for temp, name in written:
            target = destination / name
            if temp.exists() and not target.exists():
                temp.rename(target)
            elif temp.exists():
                temp.unlink()
        if removed:
            raise
        raise
    for path in ordered:
        print(('boot  ' if path.name.upper().startswith('Z') else 'disk  ') + volume_text(path.read_bytes()))
    print('Disks menu order updated.')


def order_mounted_card(destination):
    """Group the menu, then unmount a real card so it can be removed."""
    order_card_files(destination)
    result = subprocess.run(
        ['findmnt', '-n', '-o', 'SOURCE', '--target', str(destination)],
        text=True, capture_output=True)
    device = (result.stdout or '').strip()
    if result.returncode != 0 or not device.startswith('/dev/'):
        return
    unmount = subprocess.run(['udisksctl', 'unmount', '-b', device], text=True, capture_output=True)
    if unmount.returncode != 0:
        detail = ((unmount.stderr or '') + (unmount.stdout or '')).strip()
        raise ValueError(f'Could not unmount {device}: {detail}')


def prompt_blank(cards):
    print('Empty cards that can be formatted as FAT32:')
    for index, card in enumerate(cards, 1):
        kind = card['fstype'] or 'blank'
        print(f"  {index}. {card['device']} {kind} ({card['size']})")
    answer = input('Card number, or Enter to cancel: ').strip()
    if not answer:
        raise ValueError('Cancelled')
    if not answer.isdigit() or not 1 <= int(answer) <= len(cards):
        raise ValueError('Choose a listed card number')
    return cards[int(answer) - 1]

def choose_card(cards, pick=None):
    if not cards:
        raise ValueError('No mounted FAT32 card found. Mount the microSD, then run this again, or pass its folder.')
    if len(cards) == 1:
        card = cards[0]
        detail = card['size'] + (', ' + card['label'] if card['label'] else '')
        print(f"Using {card['path']} ({detail})")
        return card['path']
    if pick is None:
        lines = '\n'.join(f"  {card['path']}" for card in cards)
        raise ValueError('More than one FAT32 card is mounted. Pass one folder:\n' + lines)
    return pick(cards)

def prompt_card(cards):
    print('Mounted FAT32 cards:')
    for index, card in enumerate(cards, 1):
        label = f" {card['label']}" if card['label'] else ''
        print(f"  {index}. {card['path']}{label} ({card['size']})")
    answer = input('Card number, or Enter to cancel: ').strip()
    if not answer:
        raise ValueError('Cancelled')
    if not answer.isdigit() or not 1 <= int(answer) <= len(cards):
        raise ValueError('Choose a listed card number')
    return cards[int(answer) - 1]['path']

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', nargs='?', type=Path,
                        help='Mounted FAT32 card or staging folder. Omit to use the mounted card, or to choose when several are mounted.')
    parser.add_argument('--boot', metavar='ID',
                        help='Installed disk ID to use as BOOT.DSK at power-on. Write & Paint is the startup disk when this is omitted.')
    parser.add_argument('--order-directory', metavar='DEVICE',
                        help='Reorder a FAT32 partition so the Disks menu lists ordinary disks, then boot disks. The partition must be unmounted.')
    args = parser.parse_args()
    if args.order_directory:
        try:
            reorder_menu_directory(args.order_directory)
        except (ValueError, OSError) as error:
            parser.exit(1, str(error) + '\n')
        return
    try:
        destination = args.destination
        if destination is None:
            destination = select_destination(prompt_card if sys.stdin.isatty() else None)
        # Ordinary disks, then each startup disk with its partner next.
        entries = menu_file_order(browser_disks())
        default, deferred = boot_choice(entries, args.boot)
        results = copy_disks(destination, entries, default)
        order_mounted_card(destination)
        ordered = report_order(results)
        started = False
        previous_boot = False
        for name, action, label in ordered:
            boot = label.endswith(' BOOT')
            # A blank line splits the ordinary group from the boot group.
            if started and boot and not previous_boot:
                print()
            started = True
            previous_boot = boot
            print(f'{action}: {name} — {label}')
        for name, action, label in results:
            if action == 'replaced' and name == 'BOOT.DSK':
                print(f'BOOT.DSK now boots {label}.')
            elif action == 'blocked':
                print(f'{label} only runs as the startup disk, but the card\'s BOOT.DSK is not')
                print('a library disk, so it was left untouched. Move BOOT.DSK aside on the card')
                print('and run this again to make room for it.')
        blocked = any(action == 'blocked' for _, action, _ in results)
        winner = next((entry for entry in entries if entry['id'] == default), None)
        if winner is not None and not blocked:
            print(f'Startup disk: {winner["label"]}. Power-on boots this file.')
        if deferred and not blocked:
            print('These show as - Boot in Disks. Choosing one restarts the Mac onto that disk:')
            for entry in sorted(deferred, key=lambda entry: menu_volume(entry['label']).casefold()):
                print(f'  {menu_volume(entry["label"])} - Boot')
        # BOOT.DSK replacement is announced above; every other file is never touched.
        if any(action == 'removed' for _, action, _ in results):
            preserved = 'Old duplicate disk images were removed.'
        elif any(action == 'replaced' for _, action, _ in results):
            preserved = 'Only BOOT.DSK was replaced; every other current disk was kept.'
        else:
            preserved = 'Current disks were kept.'
    except (ValueError, OSError) as error:
        parser.exit(1, str(error) + '\n')
    print(preserved + ' Safely eject the card before using it on FPGA.')
    print('The native Disks menu reads the card directory and Macintosh volume labels.')

if __name__ == '__main__':
    main()
