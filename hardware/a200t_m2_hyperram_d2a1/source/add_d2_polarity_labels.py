"""Add explicit orientation text, accepting only native DRC-clean placements."""
from pathlib import Path
import pcbnew as p,json,subprocess,os
R=Path(__file__).resolve().parents[1];P=R/'jmr_a200t_hyperram_d2.kicad_pcb';b=p.LoadBoard(str(P))
labels=[('U1','U1 A1',[(-2.7,36.7),(-2.7,37.2)]),('U6','A1',[(29.9,21.0),(29.9,21.6),(30,20.6)]),
 ('U2','1',[(4.1,-7.5),(4.2,-7.8),(4.0,-7.1)]),('U4','1',[(1.1,3.1),(.8,3.5),(.5,4.05)]),
 ('U5','1',[(29.1,2.0),(29.0,2.5),(29.0,3.1)]),('U7','1',[(32,12.95),(31.7,13.1),(31.4,14.05)]),
 ('D1','K',[(7.4,11.45),(7.4,10.8),(6.3,12.5)]),('D1','A',[(3.6,11.45),(3.6,10.8),(4.7,12.5)]),
 ('D2','K',[(17.1,11.45),(17.1,10.8),(15.9,12.5)]),('D2','A',[(13.2,11.45),(13.2,10.8),(14.3,12.5)]),
 ('C84','+',[(16.8,.5),(16.8,1.2),(16.8,-.2)]),('C85','+',[(16.8,6.5),(16.8,7.2),(16.8,5.8)]),
 ('L1','SW',[(8.9,-7.8),(8.9,-8.4),(8.9,-3.1)])]
log=[];held=[]
for ref,text,positions in labels:
 accepted=False
 for x,y in positions:
  t=p.PCB_TEXT(b);t.SetText(text);t.SetPosition(p.VECTOR2I(p.FromMM(x),p.FromMM(y)));t.SetTextSize(p.VECTOR2I(p.FromMM(.8),p.FromMM(.8)));t.SetTextThickness(p.FromMM(.1));t.SetLayer(p.F_SilkS);b.Add(t);p.SaveBoard(str(P),b)
  subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(R/'review/d2-label-drc.json'),str(P)],check=True,stdout=subprocess.DEVNULL)
  d=json.loads((R/'review/d2-label-drc.json').read_text());bad=[e for e in d['violations'] if e['type'] not in ['track_dangling','via_dangling']]
  if not bad:log.append(dict(reference=ref,text=text,xy_mm=[x,y]));accepted=True;break
  b.Remove(t);held.append(t)
 if not accepted:log.append(dict(reference=ref,text=text,unplaced=True))
p.SaveBoard(str(P),b);(R/'review/d2-polarity-labels.json').write_text(json.dumps(log,indent=2)+'\n')
print(json.dumps(log),flush=True);os._exit(0)
