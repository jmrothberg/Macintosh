"""Native four-row contact fanout with legal 0.40/0.20 through vias.
Corrected D4 pad copper, key profile and net assignments remain unchanged.
"""
from pathlib import Path
import pcbnew as p,json,shutil
R=Path(__file__).resolve().parents[1];src=R/'review/full-neck-trial.kicad_pcb';out=R/'review/connector-fanout-trial.kicad_pcb';b=p.LoadBoard(str(src));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));removed=[]
j=b.FindFootprintByReference('J1');host={a.GetNetname() for a in j.Pads() if a.GetNetname() and not a.GetNetname().startswith('unconnected-')};pairs=[];audit=[]
for t in list(b.GetTracks()):
 if t.GetNetname() in host and (max(t.GetStart().y,t.GetEnd().y)>=mm(36.7) or t.GetNetname()!='GND' and not t.IsLocked()):b.Remove(t);removed.append(t)
for side in [0,2]:
 pads=sorted([a for a in j.Pads() if a.GetNetname() in host and a.IsOnLayer(side)],key=lambda a:a.GetPosition().x)
 for i,a in enumerate(pads):
  x=p.ToMM(a.GetPosition().x);y=([40.8,39.8,38.8][i%3] if side==0 else [37.8,37.0][i%2]);end=v(x,y)
  via=p.PCB_VIA(b);via.SetPosition(end);via.SetWidth(mm(.4));via.SetDrill(mm(.2));via.SetLayerPair(0,2);via.SetViaType(p.VIATYPE_THROUGH);via.SetIsFree(True);via.SetNet(a.GetNet());via.SetLocked(True);b.Add(via)
  if side==0:
   t=p.PCB_TRACK(b);t.SetStart(a.GetPosition());t.SetEnd(end);t.SetWidth(mm(.1));t.SetLayer(side);t.SetNet(a.GetNet());t.SetLocked(True);b.Add(t)
  else:
   pairs.append(dict(items=[dict(description='Pad '+a.GetNumber()+' ['+a.GetNetname()+'] of J1 on B.Cu',pos=dict(x=x,y=p.ToMM(a.GetPosition().y)),uuid=a.m_Uuid.AsString()),dict(description='Via ['+a.GetNetname()+'] on F.Cu - B.Cu',pos=dict(x=x,y=y),uuid=via.m_Uuid.AsString())]))
  audit.append(dict(pin=a.GetNumber(),net=a.GetNetname(),side=side,via_mm=[x,y],via_copper_mm=.4,via_drill_mm=.2))
# Retain the memory rail on the right while restoring 3V3 to bank-34 vias.
for zone in b.Zones():
 if zone.GetNetname()=='HR_1V8':
  shape=zone.Outline();shape.RemoveAllContours();shape.NewOutline()
  for x,y in [(15.8,12),(40.5,12),(40.5,34),(27,34),(27,29.5),(15.8,29.5)]:shape.Append(mm(x),mm(y))
# Filled/capped via under C45's 3V3 pad; all eight-layer vias are specified filled/capped.
pad=next(a for a in b.FindFootprintByReference('C45').Pads() if a.GetNumber()=='1')
via=p.PCB_VIA(b);via.SetPosition(pad.GetPosition());via.SetWidth(mm(.4));via.SetDrill(mm(.2));via.SetLayerPair(0,2);via.SetViaType(p.VIATYPE_THROUGH);via.SetIsFree(True);via.SetNet(pad.GetNet());via.SetLocked(True);b.Add(via)
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(out),b);shutil.copy2(src.with_suffix('.kicad_pro'),out.with_suffix('.kicad_pro'));(R/'review/connector-fanout.json').write_text(json.dumps(audit,indent=2)+'\n');(R/'review/connector-back-pairs.json').write_text(json.dumps(pairs,indent=2)+'\n');print('Prepared',len(audit),'native contact exits;',len(pairs),'bottom leads to complete',flush=True)
import os;os._exit(0)
