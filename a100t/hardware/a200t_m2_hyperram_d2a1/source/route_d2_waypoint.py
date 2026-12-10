"""Reopen one memory signal through a deliberate outer-layer tuning area.
Leaves pad escapes in place; native DRC must validate the subsequent route.
"""
from pathlib import Path
import pcbnew as p, json, sys, os, shutil
R=Path(__file__).resolve().parents[1]; f=R/'jmr_a200t_hyperram_d2.kicad_pcb'
net=sys.argv[1]; x,y=map(float,sys.argv[2:4]); b=p.LoadBoard(str(f))
shutil.copy2(f,R/('review/before-waypoint-'+net+'.kicad_pcb'))
pads=[q for fp in b.GetFootprints() for q in fp.Pads() if q.GetNetname()==net]
ts=[t for t in b.GetTracks() if t.GetNetname()==net]; keep=set(); ends=set()
for q in pads:
 for t in ts:
  if isinstance(t,p.PCB_VIA) or t.GetLayer()!=p.F_Cu:continue
  if t.GetLayer()==p.F_Cu:
   keep.add(t.m_Uuid.AsString());ends.add(tuple(t.GetStart()));ends.add(tuple(t.GetEnd()))
for t in ts:
 if isinstance(t,p.PCB_VIA) and tuple(t.GetPosition()) in ends:keep.add(t.m_Uuid.AsString())
removed=[]
for t in ts:
 if t.m_Uuid.AsString() not in keep:b.Remove(t);removed.append(t)
v=p.PCB_VIA(b);v.SetPosition(p.VECTOR2I(p.FromMM(x),p.FromMM(y)));v.SetWidth(p.FromMM(.4));v.SetDrill(p.FromMM(.2));v.SetLayerPair(p.F_Cu,p.B_Cu);v.SetIsFree(True);v.SetViaType(p.VIATYPE_THROUGH);v.SetNet(b.FindNet(net));b.Add(v)
def item(q):
 return dict(description=('Via' if isinstance(q,p.PCB_VIA) else 'Pad '+q.GetNumber())+' ['+net+'] on F.Cu',pos=dict(x=p.ToMM(q.GetPosition().x),y=p.ToMM(q.GetPosition().y)),uuid=q.m_Uuid.AsString())
a=next(q for q in b.FindFootprintByReference('U1').Pads() if q.GetNetname()==net);z=next(q for q in b.FindFootprintByReference('U6').Pads() if q.GetNetname()==net)
(R/('review/waypoint-'+net+'.json')).write_text(json.dumps([dict(items=[item(a),item(v)]),dict(items=[item(v),item(z)])],indent=2)+'\n')
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(f),b)
print(net,'reopened through',x,y,flush=True);os._exit(0)
