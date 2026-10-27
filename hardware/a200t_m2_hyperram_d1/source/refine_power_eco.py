from pathlib import Path
import pcbnew as p,json
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d1.kicad_pcb';b=p.LoadBoard(str(path));held=[];mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
# Delete only old routed items that the new capacitor pads now intersect.
j=json.loads((R/'review/power-eco-drc.json').read_text());bad={q['uuid'] for e in j['violations'] if e['severity']=='error' for q in e['items'] if q['description'].startswith(('Track','Via'))}
for t in list(b.GetTracks()):
 if t.m_Uuid.AsString() in bad:b.Remove(t);held.append(t)
# Footprint moves do not move any external tracks; affected support area was ripped up.
for ref,pos,angle in [('U2',(6.3,-5.7),0),('L1',(12.5,-5.5),0),('C88',(8.8,-6.5),90),('C6',(5.7,-8.1),0),('C1',(16.8,-5.2),90),('C2',(4.6,-8),0),('C84',(12,.5),180),('C85',(12,6.5),180),('R11',(17,10),0),('C121',(3,7.7),0),('C10',(5.7,7.7),90),('R18',(6,-3),0),('C87',(4,-3),0),('C86',(5,-1.5),0),('R19',(7.2,.3),0)]:
 f=b.FindFootprintByReference(ref)
 if ref=='C2' and not f.IsFlipped():f.Flip(f.GetPosition(),False)
 f.SetOrientationDegrees(angle);f.SetPosition(v(*pos))
# Rebuild EP thermal vias at the new U2 position, never move an iterated via container.
for t in list(b.GetTracks()):
 if isinstance(t,p.PCB_VIA) and t.GetNetname()=='GND' and abs(p.ToMM(t.GetPosition().x)-6)<.7 and abs(p.ToMM(t.GetPosition().y)+5.7)<.7:b.Remove(t);held.append(t)
for dx,dy in [(-.58,-.58),(-.58,.58),(.58,-.58),(.58,.58),(0,0)]:
 t=p.PCB_VIA(b);t.SetPosition(v(6.3+dx,-5.7+dy));t.SetWidth(mm(.45));t.SetDrill(mm(.2));t.SetLayerPair(p.F_Cu,p.B_Cu);t.SetNetCode(b.FindNet('GND').GetNetCode());b.Add(t)
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b)
