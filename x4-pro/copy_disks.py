#!/usr/bin/env python3
"""Send raw Macintosh floppy images to the Xteink X4 Pro over USB-C."""
import argparse
import hashlib
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mac_software import browser_disks, discovered_disk_id, library
from scripts.copy_disks import card_filename, card_volume_name, menu_file_order, set_volume_name
from software.personalize_finder import personalize_disk


def reader_port():
    from serial.tools import list_ports

    matches = [p.device for p in list_ports.comports()
               if (p.vid, p.pid) == (0x303A, 0x1001)]
    if len(matches) != 1:
        raise ValueError("Connect one awake X4 Pro with a USB data cable, or specify --port.")
    return matches[0]


def reply(port, deadline):
    while time.monotonic() < deadline:
        line = port.readline().decode("ascii", "replace").strip()
        if line.startswith("X4USB "):
            msg = line[6:]
            if msg.startswith("ERROR "):
                raise ValueError(msg[6:])
            return msg
    raise TimeoutError("Reader timed out. Wake it and check the USB data cable and transfer firmware.")


def target_name(path, entries, default):
    # An exported A100T disk can be sent back under its original short name.
    exact = [e for e in entries if (ROOT / e["image"]).resolve() == path.resolve()]
    by_name = [e for e in entries if Path(e["image"]).name.casefold() == path.name.casefold()]
    matched = exact or by_name
    if len(matched) > 1:
        raise ValueError(f"Ambiguous catalog filename: {path.name}")
    if matched:
        return card_filename(matched[0], default, entries)
    if re.fullmatch(r"(BOOT|[0-9A-F]{8}|[YZ][0-9A-F]{7})\.dsk", path.name, re.I):
        return path.name.upper()
    return card_filename({"id": discovered_disk_id(path)}, default)


def inventory(port):
    port.write(b"disk-list\n")
    names = []
    deadline = time.monotonic() + 20
    while True:
        msg = reply(port, deadline)
        if msg.startswith("FILE "):
            names.append(msg[5:].upper())
        elif msg.startswith(("FORMAT ", "LEGACY ")):
            print(msg, flush=True)
        elif msg == "END":
            return names


def check_pairs(names):
    for i, name in enumerate(names):
        if not name.startswith("Z"):
            continue
        following = names[i+1] if i+1 < len(names) else None
        partner = "Y" + name[1:]
        if partner in names and following != partner:
            raise ValueError(f"The A100T needs {partner} immediately after {name}. "
                             "Use the card ordering instructions in docs/MICROSD.md.")
        if partner not in names and following and not following.startswith("Z"):
            raise ValueError(f"The A100T would select {following} as the second disk for {name}. "
                             "Use the card ordering instructions in docs/MICROSD.md.")


def upload(port, path, name, entry=None):
    data = path.read_bytes()
    if path.suffix.lower() != ".dsk" or len(data) != 409600 or data[1024:1026] != b"\xd2\xd7":
        raise ValueError(f"{path.name} must be a raw 400 KiB Macintosh MFS disk for the A100T.")
    if entry:
        data = personalize_disk(data)
        data = set_volume_name(data, card_volume_name(data, entry["label"]))
    digest = hashlib.sha256(data).hexdigest()
    port.write(f"disk-put {len(data)} {digest} {name}\n".encode("ascii"))
    pos = 0
    while True:
        msg = reply(port, time.monotonic() + 25)
        if msg == "2" and pos == 0:  # Boot can queue repeated handshake probes.
            continue
        if msg == "EXISTS" and pos == 0:
            return f"{name} is already on the card with identical contents."
        if msg == "SAVED" and pos == len(data):
            return f"Copied and verified {name}."
        if pos >= len(data) or msg != f"SEND {pos}":
            raise ValueError(f"Unexpected transfer reply: {msg}")
        block = data[pos:pos + 4096]
        port.write(block)
        pos += len(block)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", help="USB serial device, if more than one is connected")
    parser.add_argument("files", nargs="*", type=Path, help="disk images (opens a picker if omitted)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--library", action="store_true", help="add missing A100T library images, preserving saves")
    mode.add_argument("--list", action="store_true", help="list shared disk files in FPGA directory order")
    args = parser.parse_args()
    if args.files and (args.library or args.list):
        parser.error("choose files, --library, or --list")
    gui = not (args.files or args.library or args.list)
    if gui:
        from tkinter import Tk, filedialog, messagebox
        root = Tk()
        root.withdraw()
        args.files = [Path(n) for n in filedialog.askopenfilenames(
            title="Copy Mac disks to Xteink", filetypes=[("Disk images", "*.dsk *.DSK"), ("All files", "*")])]
        if not args.files:
            return 0
    results = []
    try:
        import serial
        with serial.Serial(baudrate=115200, timeout=.35, write_timeout=10) as port:
            port.dtr = port.rts = False
            port.port = args.port or reader_port()
            port.open()
            deadline = time.monotonic() + 25
            while True:
                port.write(b"disk-usb\n")
                try:
                    if reply(port, time.monotonic() + 1) == "2":
                        break
                except TimeoutError:
                    if time.monotonic() >= deadline:
                        raise
            names = inventory(port)
            if args.list:
                print("\n".join(names))
                check_pairs(names)
                return 0
            entries = browser_disks()
            default = library()[0]
            ordered = menu_file_order(entries)
            plan = []
            if args.library:
                for e in ordered:
                    name = card_filename(e, default, entries)
                    if name not in names:
                        plan.append((ROOT / e["image"], name, e))
            else:
                targets = {}
                for path in args.files:
                    name = target_name(path, entries, default)
                    if name in targets and targets[name] != path:
                        raise ValueError(f"Both selected files map to {name}.")
                    targets[name] = path
                # Include a missing second disk when selecting its catalog startup disk.
                by_id = {e["id"]: e for e in entries}
                for e in ordered:
                    name = card_filename(e, default, entries)
                    if name in targets and e.get("companion"):
                        partner = by_id[e["companion"]]
                        partner_name = card_filename(partner, default, entries)
                        if partner_name not in names:
                            targets.setdefault(partner_name, ROOT / partner["image"])
                for e in ordered:
                    name = card_filename(e, default, entries)
                    if name in targets:
                        plan.append((targets.pop(name), name, None))
                plan.extend((path, name, None) for name, path in targets.items())
            if len(set(names) | {name for _, name, _ in plan}) > 64:
                raise ValueError("The A100T menu supports 64 root disk images.")
            for path, name, entry in plan:
                result = upload(port, path, name, entry)
                results.append(result)
                print(result, flush=True)
            final = inventory(port) if plan else names
            check_pairs(final)
            if args.library:
                if any(card_filename(e, default, entries) not in final for e in entries):
                    raise ValueError("Incomplete catalog after transfer.")
                print(f"Verified {len(entries)} catalog names on the shared card.")
    except (ImportError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        if gui:
            messagebox.showerror("USB disk transfer", "\n".join(results + [str(exc)]))
        return 1
    if gui:
        messagebox.showinfo("USB disk transfer", "\n".join(results) + "\nOpen Disks on your reader.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
