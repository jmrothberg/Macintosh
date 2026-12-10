"""Consolidate native HyperBus routes using their connected signal paths."""
from pathlib import Path
import pcbnew as p,json,shutil
R=Path(__file__).resolve().parents[1];dest=R/'review/full-neck-trial.kicad_pcb';source=R/'review/memory-direct-trial.kicad_pcb'
b=p.LoadBoard(str(dest));m=p.LoadBoard(str(source));removed=[];mm=p.FromMM
paths=json.loads((R/'review/hyperbus-paths.json').read_text())['signals'];path_by_net={}
for net,entry in paths.items():
 if net.startswith('CK_'):
  for sub in ['source','load']:path_by_net[entry[sub]['net']]=entry[sub]['path']
 else:path_by_net[net]=entry['path']
src={t.m_Uuid.AsString():t for t in m.GetTracks()};count=0
for t in list(b.GetTracks()):
 if t.GetNetname().startswith('HR_'):b.Remove(t);removed.append(t)
def add_copy(t,a=None,c=None):
 global count
 if isinstance(t,p.PCB_VIA):
  n=p.PCB_VIA(b);n.SetPosition(t.GetPosition());n.SetWidth(t.GetWidth(p.F_Cu));n.SetDrill(t.GetDrill());n.SetLayerPair(0,2);n.SetViaType(p.VIATYPE_THROUGH);n.SetIsFree(True)
 else:
  n=p.PCB_TRACK(b);n.SetStart(t.GetStart() if a is None else p.VECTOR2I(mm(a[0]),mm(a[1])));n.SetEnd(t.GetEnd() if c is None else p.VECTOR2I(mm(c[0]),mm(c[1])));n.SetWidth(t.GetWidth());n.SetLayer(t.GetLayer())
 n.SetNet(b.FindNet(t.GetNetname()));n.SetLocked(True);b.Add(n);count+=1
for t in m.GetTracks():
 if t.GetNetname().startswith('HR_') and t.GetNetname() not in path_by_net:add_copy(t)
for net,edges in path_by_net.items():
 seen=set()
 for edge in edges:
  uid=edge['uuid'];t=src[uid];assert t.GetNetname()==net
  if isinstance(t,p.PCB_VIA):
   if uid not in seen:add_copy(t);seen.add(uid)
  elif edge['a'][:2]!=edge['b'][:2]:add_copy(t,edge['a'],edge['b'])
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());pr=dest.with_suffix('.kicad_pro').read_bytes();p.SaveBoard(str(dest),b);dest.with_suffix('.kicad_pro').write_bytes(pr)
(R/'review/memory-route-consolidation.json').write_text(json.dumps(dict(source=str(source),destination=str(dest),copper_items=count,shortest_path_nets=sorted(path_by_net)),indent=2)+'\n')
print('Consolidated',count,'HyperBus copper items',flush=True)
import os;os._exit(0)
