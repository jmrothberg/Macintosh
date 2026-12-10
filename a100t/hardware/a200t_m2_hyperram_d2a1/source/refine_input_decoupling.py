"""Bring two 10u input ceramics and two 47u reservoirs to the power entry.
No component omitted or added. Filled/capped vias preserve solderable lands.
"""
from pathlib import Path
import pcbnew as p,json,sys
R=Path(__file__).resolve().parents[1];path=Path(sys.argv[1]);b=p.LoadBoard(str(path));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));removed=[];changes=[];vip=[]
for ref,x,y,side,angle in [('C5',4.6,-5.5,2,0),('C122',-2.5,-5,0,0),('C123',-2.5,-1.5,0,0)]:
 f=b.FindFootprintByReference(ref);old=[p.ToMM(z) for z in f.GetPosition()];pts=[a.GetPosition() for a in f.Pads()]
 for t in list(b.GetTracks()):
  if not isinstance(t,p.PCB_VIA) and any(t.GetStart()==q or t.GetEnd()==q for q in pts):b.Remove(t);removed.append(t)
 f.SetPosition(v(x,y))
 if f.GetLayer()!=side:f.Flip(f.GetPosition(),False)
 f.SetOrientationDegrees(angle)
 for a in f.Pads():
  t=p.PCB_VIA(b);t.SetPosition(a.GetPosition());t.SetWidth(mm(.4));t.SetDrill(mm(.2));t.SetLayerPair(0,2);t.SetViaType(p.VIATYPE_THROUGH);t.SetIsFree(True);t.SetNet(a.GetNet());t.SetLocked(True);b.Add(t);vip.append(dict(reference=ref,pin=a.GetNumber(),net=a.GetNetname(),position_mm=[p.ToMM(z) for z in a.GetPosition()],copper_mm=.4,drill_mm=.2,process='Filled and copper capped; no open holes in paste apertures'))
 changes.append(dict(reference=ref,old_mm=old,new_mm=[x,y],side='F' if side==0 else 'B',angle_degrees=angle))
for t in b.GetDrawings():
 if isinstance(t,p.PCB_TEXT) and abs(p.ToMM(t.GetPosition().x)+1.8)<.001:
  if t.GetText()=='1 3V3':t.SetPosition(v(-2.5,-7.1))
  elif t.GetText()=='2 GND':t.SetPosition(v(-2.5,-3.5))
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());pr=path.with_suffix('.kicad_pro').read_bytes();p.SaveBoard(str(path),b);path.with_suffix('.kicad_pro').write_bytes(pr)
(R/'review/input-decoupling-eco.json').write_text(json.dumps(dict(source='TI TPS54618 Rev F section 8.2.2.5: at least 10uF effective input capacitance including DC bias; example 2x10u plus100n.',changes=changes,additional_via_in_pad=vip,input_nominal_local_uF=114,note='C2 and C5: 2x10u; C122 and C123: 2x47u; C6:100n. Other existing 3V3 bypassing retained. All vias require filled/capped fabrication.'),indent=2)+'\n');print('Refined input decoupling; existing capacitor quantities retained',flush=True)
import os;os._exit(0)
