#!/usr/bin/env python3
"""Publish the current trackball release to fpga/, preserving the prior release in archive/."""
from pathlib import Path
import argparse,hashlib,json,shutil
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
p=argparse.ArgumentParser(description=__doc__);p.add_argument('run',type=Path);p.add_argument('--check',action='store_true',help='Validate both build inputs without changing the current release');a=p.parse_args()
try:
 run=a.run.resolve();m=json.loads((run/'manifest.json').read_text())
 if m.get('board')!='jmr' or m.get('input_variant')!='keybaord_w_trackball' or not m.get('bitstream') or not (run/'build-success.txt').is_file():raise ValueError('Not a completed trackball build')
 for name,digest in m['sources'].items():
  source=(ROOT/name).resolve()
  if not source.is_relative_to(ROOT) or sha(source)!=digest:raise ValueError('Stale source: '+name)
 if sha(ROOT/'roms/Macintosh-128K-28BA61CE.rom')!=m['rom_sha256']:raise ValueError('ROM changed')
 name='Macintosh-JMR-A100T-D3-Trackball.bit';bit=run/name
 if sha(bit)!=m['bitstream_sha256']:raise ValueError('Bitstream checksum mismatch')
 # Validate U3 too before changing either current release image.
 u3=json.loads((HERE/'build/manifest.json').read_text())
 if (u3['firmware'],u3['target_id'],u3['image'])!=('keybaord_w_trackball','012ba043','keybaord_w_trackball.bit'):raise ValueError('Wrong U3 manifest')
 for source,digest in u3['sources'].items():
  path=(HERE/source).resolve()
  if not path.is_relative_to(HERE) or sha(path)!=digest:raise ValueError('Stale U3 source: '+source)
 if sha(HERE/'build/keybaord_w_trackball.bit')!=u3['sha256']:raise ValueError('U3 checksum mismatch')
 reports=['timing.rpt','drc-route.rpt','check-timing.rpt','cdc.rpt','utilization-route.rpt']
 for report in reports:
  if not (run/report).is_file():raise ValueError('Missing report: '+report)
 if a.check:
  print('Validated Artix and U3 build inputs; no files changed.');raise SystemExit(0)
 out=ROOT/'fpga'
 if out.exists():
  import datetime
  backup=ROOT/'archive'/('release-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S.%fZ'))
  backup.parent.mkdir(exist_ok=True);shutil.move(str(out),str(backup))
 out.mkdir()
 shutil.copyfile(bit,out/'Macintosh.bit')
 shutil.copyfile(run/'manifest.json',out/'macintosh-manifest.json')
 for report in ['timing.rpt','drc-route.rpt','check-timing.rpt','cdc.rpt','utilization-route.rpt']:
  shutil.copyfile(run/report,out/('macintosh-'+report))
 shutil.copyfile(HERE/'build/keybaord_w_trackball.bit',out/'keyboard-trackball.bit')
 shutil.copyfile(HERE/'build/manifest.json',out/'keyboard-manifest.json')
 (out/'SHA256SUMS').write_text(m['bitstream_sha256']+'  Macintosh.bit\n'+u3['sha256']+'  keyboard-trackball.bit\n')
 (out/'README.md').write_text('# Current custom-board images\n\nMacintosh.bit: Artix A100T D3 / C3 with keyboard, trackball, two disk slots and five-page help.\nkeyboard-trackball.bit: Lattice U3 report forwarder; skip if already installed.\n\nSee [programming instructions](../hardware/programming/README.md). Never interchange the two chip images or use them on Nexys.\n')
 print(out)
except (OSError,ValueError,KeyError) as error:p.exit(1,str(error)+'\n')
