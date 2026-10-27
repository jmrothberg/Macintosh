#!/usr/bin/env python3
"""Copy installed Mac disks onto the FPGA microSD.

With no folder, a mounted FAT32 card is used. An empty card is formatted
as MBR FAT32. A card that already has files is left alone. Write & Paint
stays BOOT.DSK, the disk the FPGA boots at power-on. A disk that only runs
as the startup disk is copied under a Z name so the Disks menu can show
"- Boot" and restart the Mac onto it.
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
from mac_software import installed_disks, disk_path, library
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


def card_filename(entry, boot_id):
    """8.3 name on the card. BOOT.DSK is the power-on disk.

    A boot-only game starts with Z. That letter is not hex, so it cannot
    collide with a normal hash name, and the FPGA menu reads it as "- Boot".
    """
    if entry['id'] == boot_id:
        return 'BOOT.DSK'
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
    entries = installed_disks() if entries is None else entries
    default = boot_choice(entries, default)[0]
    prepared = []
    names = set()
    known = set()  # Bytes this library can stage; tells our BOOT.DSK from a user's own disk.
    for entry in entries:
        data = disk_path(entry['id']).read_bytes()
        if len(data) != 409600 or data[1024:1026] != b'\xd2\xd7':
            raise ValueError('Not a raw 400K MFS disk: ' + entry['id'])
        known.add(data)  # prepare_microsd.py stages raw bytes.
        data = personalize_disk(data)
        # Same words as the browser menu. Boot disks are the game name; the
        # FPGA adds " - Boot" because the file name starts with Z.
        data = set_volume_name(data, menu_volume(entry['label']))
        known.add(data)  # copy_disks stages personalized bytes.
        # Stable 8.3 names work without a long-filename parser in hardware.
        name = card_filename(entry, default)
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
        # A boot-only game copied earlier has the old hash name. Rename that
        # file in place when the bytes are still the library image.
        if entry.get('boot') and name != 'BOOT.DSK' and name not in existing and legacy in existing:
            current = existing[legacy].read_bytes()
            if current == data or current in known:
                target = destination / name
                existing[legacy].rename(target)
                existing[name] = target
                del existing[legacy]
                _stamp_volume(target, menu_volume(label))
                result.append((name, 'renamed', label))
                continue
        if name in existing:
            if name != 'BOOT.DSK':
                # A game already on the card keeps its saves. The volume name
                # still changes, so an old PENGUIN or $$$$$ label matches the menu.
                _stamp_volume(existing[name], menu_volume(label))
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
        created = _udisks(device, 'org.freedesktop.UDisks2.PartitionTable', 'CreatePartitionAndFormat',
                          'ttssa{sv}sa{sv}', 1048576, 0, '0x0c', 'MACINTOSH', 0,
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
    args = parser.parse_args()
    try:
        destination = args.destination
        if destination is None:
            destination = select_destination(prompt_card if sys.stdin.isatty() else None)
        entries = installed_disks()
        default, deferred = boot_choice(entries, args.boot)
        results = copy_disks(destination, entries, default)
        for name, action, label in results:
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
            for entry in deferred:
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
