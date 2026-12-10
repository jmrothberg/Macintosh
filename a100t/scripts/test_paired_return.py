"""Exercise paired disk swaps in the 512K FPGA RTL with the shared game images."""
from pathlib import Path
import subprocess
import tempfile

from mac_software import browser_disks
from scripts.copy_disks import card_filename
from scripts.make_sim_card import make_card

ROOT = Path(__file__).resolve().parents[1]


def run(files, upstream_rtl):
    build = ROOT / 'build'
    out = build / 'paired-return'
    out.mkdir(exist_ok=True)
    command = ['verilator', '--cc', '--exe', '--build', '-j', '4', '-Wno-fatal',
               '--top-module', 'paired_return_test', '--Mdir', out,
               '-I' + str(upstream_rtl), '-I' + str(ROOT / 'rtl/board'),
               *files, ROOT / 'sim/paired_return_test.sv', ROOT / 'sim/test_paired_return.cpp']
    with (out / 'build.log').open('w') as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True)
    entries = browser_disks()
    pairs = [entry for entry in entries if entry.get('companion')]
    expected = {'Dark Castle BOOT', 'Déjà Vu BOOT', 'Shadowgate BOOT', 'Uninvited BOOT'}
    assert expected.issubset({game['label'] for game in pairs})
    by_id = {entry['id']: entry for entry in entries}
    games = [member for game in pairs for member in (game, by_id[game['companion']])]
    games.append(next(entry for entry in entries if 'Fokker Triplane' in entry['label']))
    assert 0 < len(games) < 12  # menu selections below fit on the first page
    images = [ROOT / game['image'] for game in games]
    names = [card_filename(game, None, entries).replace('.', '') for game in games]
    with tempfile.TemporaryDirectory() as tmp:
        card = make_card(ROOT / 'disks/Write & Paint.dsk', Path(tmp) / 'card.img',
                         images, card_names=names, sectors_per_cluster=16)
        subprocess.run([out / 'Vpaired_return_test', card, *images],
                       cwd=build, check=True)
