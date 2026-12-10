"""Complete each back contact to its staggered native via, with DRC acceptance."""
from pathlib import Path
import json,subprocess,os,sys
R=Path(__file__).resolve().parents[1];board=Path(sys.argv[1]) if len(sys.argv)>1 else R/'review/connector-fanout-trial.kicad_pcb';pairs=json.loads((Path(sys.argv[2]) if len(sys.argv)>2 else R/'review/connector-back-pairs.json').read_text())
env=os.environ.copy();env.update(JMR_ROUTING_LAYERS='2',JMR_ROUTE_GRID='.0125',JMR_ROUTE_MARGIN='0',JMR_SIGNAL_WIDTH='.1',JMR_ACCEPT_LIMIT='1',JMR_ROUTE_WEIGHT='1')
for i,pair in enumerate(pairs):
 file=R/'review/connector-forced-pair.json';file.write_text(json.dumps(pair));env['JMR_FORCE_PAIR_JSON']=str(file)
 print('Contact',i+1,'of',len(pairs),pair['items'][0]['description'],flush=True)
 subprocess.run(['/usr/bin/python3',str(R/'source/patch_residual.py'),str(board)],env=env,check=True)
