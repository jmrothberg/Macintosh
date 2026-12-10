"""Relocate four underside decouplers away from restored D4 signal escapes.
Keeps all capacitors; final power connections are routed and checked separately.
"""
from pathlib import Path
import pcbnew as p,json
R=Path(__file__).resolve().parents[1];path=R/'review/full-neck-trial.kicad_pcb'
b=p.LoadBoard(str(path));mm=p.FromMM
moves={'C90':(-2,35),'C109':(-2,38),'C46':(-2,32),'C66':(25.5,36.2)}
log=[];removed=[]
for ref,xy in moves.items():
 f=b.FindFootprintByReference(ref);points=[a.GetPosition() for a in f.Pads()]
 for t in list(b.GetTracks()):
  if not isinstance(t,p.PCB_VIA) and any(t.GetStart()==q or t.GetEnd()==q for q in points):b.Remove(t);removed.append(t)
 old=[p.ToMM(z) for z in f.GetPosition()];f.SetPosition(p.VECTOR2I(mm(xy[0]),mm(xy[1])));log.append(dict(reference=ref,before_mm=old,after_mm=xy))
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());pro=path.with_suffix('.kicad_pro');pr=pro.read_bytes();p.SaveBoard(str(path),b);pro.write_bytes(pr)
(R/'review/neck-decoupler-moves.json').write_text(json.dumps(log,indent=2)+'\n')
print('Moved',len(log),'decouplers, none omitted',flush=True)
import os;os._exit(0)
