"""Choose clear nearby underside locations, checking courts, pads and drills."""
from pathlib import Path
import pcbnew as p,json,math
R=Path(__file__).resolve().parents[1];path=R/'review/full-neck-trial.kicad_pcb'
b=p.LoadBoard(str(path));mm=p.FromMM;removed=[];moves={'C90':(6,36.25),'C109':(-.25,36.25),'C46':(2,35.5),'C66':(14.5,36)}
fs={r:b.FindFootprintByReference(r) for r in moves}
# Temporarily park all four so the placement search does not treat them as fixed.
for i,f in enumerate(fs.values()):f.SetPosition(p.VECTOR2I(mm(-100-i*10),0))
def court(f):
 pts=[g.GetBoundingBox() for g in f.GraphicalItems() if g.GetLayer()==p.B_CrtYd]
 if not pts:return None
 x=min(z.GetX() for z in pts);y=min(z.GetY() for z in pts);xx=max(z.GetRight() for z in pts);yy=max(z.GetBottom() for z in pts)
 return (x,y,xx,yy)
def overlap(a,c):return a and c and min(a[2],c[2])>max(a[0],c[0]) and min(a[3],c[3])>max(a[1],c[1])
def clear(f):
 box=court(f)
 if box[0]<mm(-4.7) or box[1]<mm(-8.7) or box[2]>mm(40.7) or box[3]>mm(37.7):return False
 for other in b.GetFootprints():
  if other!=f and other.GetLayer()==p.B_Cu and overlap(box,court(other)):return False
 for a in f.Pads():
  shape=a.GetEffectiveShape(p.B_Cu)
  for other in b.GetFootprints():
   if other==f:continue
   for q in other.Pads():
    if q.GetNetname()!=a.GetNetname() and q.IsOnLayer(p.B_Cu) and shape.Collide(q.GetEffectiveShape(p.B_Cu),mm(.105)):return False
  for t in b.GetTracks():
   if t.GetNetname()==a.GetNetname():continue
   if isinstance(t,p.PCB_VIA):
    if shape.Collide(t.GetEffectiveShape(),mm(.105)) or shape.Collide(p.SHAPE_SEGMENT(t.GetPosition(),t.GetPosition(),t.GetDrill()),mm(.255)):return False
   elif t.GetLayer()==p.B_Cu and shape.Collide(t.GetEffectiveShape(),mm(.105)):return False
 return True
log=[]
for ref,target in moves.items():
 f=fs[ref];candidates=sorted([(x/4,y/4) for x in range(-15,161) for y in range(40,149)],key=lambda a:math.dist(a,target))
 for xy in candidates:
  f.SetPosition(p.VECTOR2I(mm(xy[0]),mm(xy[1])))
  if clear(f):break
 else:raise RuntimeError('No clear capacitor location '+ref)
 log.append(dict(reference=ref,original_mm=target,final_mm=xy));print(ref,xy,flush=True)
# Remove only old power stubs named in the preceding native clearance report.
d=json.loads((R/'review/full-neck-drc.json').read_text());bad={it['uuid'] for v in d['violations'] if v['severity']=='error' for it in v['items'] if it['description'].startswith('Track [FPGA_3V3]')}
for t in list(b.GetTracks()):
 if t.m_Uuid.AsString() in bad:b.Remove(t);removed.append(t)
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());pr=path.with_suffix('.kicad_pro').read_bytes();p.SaveBoard(str(path),b);path.with_suffix('.kicad_pro').write_bytes(pr)
(R/'review/neck-decoupler-moves.json').write_text(json.dumps(log,indent=2)+'\n')
import os;os._exit(0)
