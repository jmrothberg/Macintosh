"""Keep unaffected routed signals while replacing the keyboard interface and power fanout."""
from pathlib import Path
import pcbnew as p,json
r=Path(__file__).resolve().parents[1];w=r/'review/routing';mm=p.FromMM
v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
b=p.LoadBoard(str(r/'jmr_carrier_c2.kicad_pcb'));old=p.LoadBoard(str(w/'routed-pass3.kicad_pcb'))
fs={f.GetReference():f for f in b.GetFootprints()};ofs={f.GetReference():f for f in old.GetFootprints()}
for ref,f in fs.items():
 if ref in ofs:f.SetPosition(ofs[ref].GetPosition());f.SetOrientationDegrees(ofs[ref].GetOrientationDegrees())
poses={'U23':(43,62,0),'C93':(42,55,0),'C94':(45,55,0),'C62':(48,55,0),
'C57':(38,96.7,0),'C58':(35,100,90),'C59':(45,98.5,90),'C60':(45,103.5,90),'C61':(39,105.5,0),
'C55':(22,64.5,0),'C56':(79,28,0),'D8':(75,35,0),'C91':(51,57,0),'R90':(35,66,0),'R60':(30,65,0),'TP9':(31,96,0)}
for ref,(x,y,a) in poses.items():fs[ref].SetPosition(v(x,y));fs[ref].SetOrientationDegrees(a)
net=b.GetNetsByName();held=[];count=0
plane_nets={'GND','VDD_IO','ISO_GND','ISO_3V3'}
skip=plane_nets|{'PS2_DATA','PS2_CLK','PS2_DATA_5V','PS2_CLK_5V','KB_5V','ISO_5V'}
# U11 was assigned reversed polarities in the inherited board; rebuild its V5 routes too.
skip.add('V5')
for t in old.GetTracks():
 name=t.GetNetname()
 if name not in net or (name in skip and not t.IsLocked()):continue
 if isinstance(t,p.PCB_VIA):
  q=p.PCB_VIA(b);q.SetPosition(t.GetPosition());q.SetWidth(t.GetWidth(p.F_Cu));q.SetDrill(t.GetDrillValue());q.SetViaType(p.VIATYPE_THROUGH);q.SetLayerPair(p.F_Cu,p.B_Cu)
 else:
  q=p.PCB_TRACK(b);q.SetStart(t.GetStart());q.SetEnd(t.GetEnd());q.SetWidth(t.GetWidth());q.SetLayer(t.GetLayer())
 q.SetNetCode(net[name].GetNetCode());q.SetLocked(t.IsLocked())
 # Discard copper obstructed by replacement or moved pads; autorouter closes only these gaps.
 collision=False
 for ref in poses:
  for pad in fs[ref].Pads():
   if pad.GetNetname()==name:continue
   if isinstance(q,p.PCB_VIA) or pad.IsOnLayer(q.GetLayer()):
    shape=pad.GetEffectiveShape(p.F_Cu if isinstance(q,p.PCB_VIA) else q.GetLayer())
    if shape.Collide(q.GetEffectiveShape(p.F_Cu if isinstance(q,p.PCB_VIA) else q.GetLayer()),mm(.155)):collision=True;break
  if collision:break
 if not collision:b.Add(q);count+=1
 else:held.append(q)
def zone(name,layer,pts):
 z=p.ZONE(b);z.SetLayer(layer);z.SetNetCode(net[name].GetNetCode());z.SetLocalClearance(mm(.2));z.SetPadConnection(p.ZONE_CONNECTION_FULL)
 o=z.Outline();o.NewOutline()
 for x,y in pts:o.Append(mm(x),mm(y))
 b.Add(z)
main=[(18.6,18.6),(183.4,18.6),(183.4,30),(153,30),(153,131.4),(18.6,131.4)]
iso=[(156,33),(183.4,33),(183.4,131.4),(156,131.4)]
zone('GND',p.In1_Cu,main);zone('ISO_GND',p.In1_Cu,iso);zone('VDD_IO',p.In2_Cu,main);zone('ISO_3V3',p.In2_Cu,iso)
for item in b.GetDrawings():
 if isinstance(item,p.PCB_TEXT) and item.GetText()=='VGA MONITOR':item.SetPosition(v(109,36.5))
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(w/'usb-pre-route.kicad_pcb'),b)
# Preserve the explicit manufacturing rules established for the last routed candidate.
(w/'usb-pre-route.kicad_pro').write_text((w/'routed-pass3.kicad_pro').read_text())
print('Kept',count,'unaffected tracks/vias; omitted',len(held),'obstructed pieces')
