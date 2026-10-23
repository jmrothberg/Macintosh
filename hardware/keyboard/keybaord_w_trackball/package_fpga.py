#!/usr/bin/env python3
"""Copy a completed, source-matched trackball build to this candidate's build folder."""
from pathlib import Path
import argparse,hashlib,json,shutil
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
p=argparse.ArgumentParser(description=__doc__);p.add_argument('run',type=Path);a=p.parse_args()
try:
 run=a.run.resolve();m=json.loads((run/'manifest.json').read_text())
 if m.get('board')!='jmr' or m.get('input_variant')!='keybaord_w_trackball' or not m.get('bitstream') or not (run/'build-success.txt').is_file():raise ValueError('Not a completed trackball build')
 for name,digest in m['sources'].items():
  source=(ROOT/name).resolve()
  if not source.is_relative_to(ROOT) or sha(source)!=digest:raise ValueError('Stale source: '+name)
 if sha(ROOT/'roms/Macintosh-128K-28BA61CE.rom')!=m['rom_sha256']:raise ValueError('ROM changed')
 name='Macintosh-JMR-A100T-D3-Trackball.bit';bit=run/name
 if sha(bit)!=m['bitstream_sha256']:raise ValueError('Bitstream checksum mismatch')
 shutil.copyfile(bit,HERE/'build'/name)
 shutil.copyfile(run/'manifest.json',HERE/'build/artix-manifest.json')
 for report in ['timing.rpt','drc-route.rpt','check-timing.rpt','cdc.rpt','utilization-route.rpt']:
  shutil.copyfile(run/report,HERE/'build'/('artix-'+report))
 (HERE/'build/ARTIX-SHA256SUMS').write_text(m['bitstream_sha256']+'  '+name+'\n')
 print(HERE/'build'/name)
except (OSError,ValueError,KeyError) as error:p.exit(1,str(error)+'\n')
