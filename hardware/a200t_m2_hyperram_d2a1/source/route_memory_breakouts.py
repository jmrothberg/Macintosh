from pathlib import Path
import subprocess,os,json
R=Path(__file__).resolve().parents[1];board=R/'jmr_a200t_hyperram_d2.kicad_pcb';records=json.loads((R/'review/memory-breakouts.json').read_text());logs=R/'review/memory-routing';logs.mkdir(exist_ok=True)
for layer in ['12','6']:
 for item in records:
  env=dict(os.environ,JMR_COMPONENT_ANCHORS='1',JMR_ROUTING_LAYERS=layer,JMR_LEFT_BREAKOUT='1',JMR_ACCEPT_LIMIT='1',JMR_ROUTE_MARGIN='.025',JMR_ROUTE_GRID='.025',JMR_SIGNAL_WIDTH='.1')
  logfile=logs/(item['net']+'-escape-'+layer+'.log')
  with logfile.open('w') as out:subprocess.run(['/usr/bin/python3',str(R/'source/patch_residual.py'),str(board),item['net']],env=env,stdout=out,stderr=subprocess.STDOUT,check=True)
  for line in logfile.read_text().splitlines():
   if line.startswith(('ACCEPTED','REJECTED','NO PATH','blocked','Remaining')):print(layer,item['net'],line,flush=True)
