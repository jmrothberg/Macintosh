"""Native-geometry short fanout to dedicated planes. Native DRC is mandatory afterward."""
from pathlib import Path
import pcbnew as p,math,json,sys
r=Path(__file__).resolve().parents[1];w=r/'review/routing';path=Path(sys.argv[1]);out=Path(sys.argv[2]);b=p.LoadBoard(str(path));mm=p.FromMM
v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
xy=lambda pos:(p.ToMM(pos.x),p.ToMM(pos.y))
plane={'GND':p.In1_Cu,'ISO_GND':p.In1_Cu,'VDD_IO':p.In2_Cu,'ISO_3V3':p.In2_Cu}
def inside(name,x,y):
 if not 19<x<183 or not 19<y<131:return False
 return (x<152.6 or y<29.6) if name in ['GND','VDD_IO'] else x>156.4 and y>33.4
obstacles=[];buckets={}
def register(shape,net,layers,pad=False):
 q=shape.BBox();x0,y0,x1,y1=[p.ToMM(a) for a in [q.GetX(),q.GetY(),q.GetRight(),q.GetBottom()]]
 item=(shape,net,layers,pad);idx=len(obstacles);obstacles.append(item)
 for ix in range(math.floor((x0-.25)/5),math.floor((x1+.25)/5)+1):
  for iy in range(math.floor((y0-.25)/5),math.floor((y1+.25)/5)+1):buckets.setdefault((ix,iy),set()).add(idx)
def nearby(shape):
 q=shape.BBox();x0,y0,x1,y1=[p.ToMM(a) for a in [q.GetX(),q.GetY(),q.GetRight(),q.GetBottom()]];ids=set()
 for ix in range(math.floor((x0-.3)/5),math.floor((x1+.3)/5)+1):
  for iy in range(math.floor((y0-.3)/5),math.floor((y1+.3)/5)+1):ids.update(buckets.get((ix,iy),set()))
 return [obstacles[i] for i in ids]
for f in b.GetFootprints():
 for pad in f.Pads():register(pad.GetEffectiveShape(p.F_Cu),pad.GetNetname(),{p.F_Cu,p.B_Cu} if pad.GetAttribute()!=p.PAD_ATTRIB_SMD else {pad.GetLayer()},True)
for t in b.GetTracks():
 via=isinstance(t,p.PCB_VIA);register(t.GetEffectiveShape(p.F_Cu if via else t.GetLayer()),t.GetNetname(),{p.F_Cu,p.B_Cu} if via else {t.GetLayer()},'via' if via else False)
held=[];log=[]
for f in sorted(b.GetFootprints(),key=lambda f:f.GetReference()):
 if len(sys.argv)>3 and f.GetReference() not in sys.argv[3:]:continue
 for pad in f.Pads():
  name=pad.GetNetname()
  if name not in plane or f.GetReference()=='J5':continue
  x,y=xy(pad.GetPosition())
  if pad.GetAttribute()==p.PAD_ATTRIB_PTH and inside(name,x,y):continue
  if pad.GetAttribute()==p.PAD_ATTRIB_NPTH:continue
  # Only U3 thermal ground pad uses via-in-pad; specify filled/capped fabrication.
  thermal=f.GetReference()=='U3' and pad.GetNumber()=='33'
  q=p.PCB_VIA(b);q.SetWidth(mm(.6));q.SetDrill(mm(.3));q.SetViaType(p.VIATYPE_THROUGH);q.SetLayerPair(p.F_Cu,p.B_Cu);q.SetNetCode(pad.GetNetCode())
  t=p.PCB_TRACK(b);t.SetStart(pad.GetPosition());t.SetLayer(p.F_Cu);t.SetWidth(mm(.2));t.SetNetCode(pad.GetNetCode())
  candidates=[(x,y)] if thermal else [(x+dist*math.cos(a*math.pi/4),y+dist*math.sin(a*math.pi/4)) for dist in [.8,1,1.2,1.4,1.6,1.8,2,2.5,3,3.5,4,5,6,8,10,15,20] for a in range(8)]
  found=False
  for xx,yy in candidates:
   if not inside(name,xx,yy):continue
   q.SetPosition(v(xx,yy));t.SetEnd(q.GetPosition());vs=q.GetEffectiveShape(p.F_Cu);ts=t.GetEffectiveShape(p.F_Cu)
   bad=False
   for shape,other,layers,is_pad in nearby(vs):
    if thermal and is_pad and other==name:continue
    # Keep vias clear of all exposed pads, including same-net pads.
    if (is_pad or other!=name) and shape.Collide(vs,mm(.16)):bad=True;break
   if bad:continue
   for shape,other,layers,is_pad in nearby(ts):
    if other!=name and p.F_Cu in layers and shape.Collide(ts,mm(.16)):bad=True;break
   if bad:continue
   b.Add(q);register(q.GetEffectiveShape(p.F_Cu),name,{p.F_Cu,p.B_Cu},'via')
   if not thermal:b.Add(t);register(t.GetEffectiveShape(p.F_Cu),name,{p.F_Cu})
   found=True;log.append({'ref':f.GetReference(),'pin':pad.GetNumber(),'net':name,'via':[round(xx,4),round(yy,4)],'thermal_filled_capped':thermal});break
  if not found:held.extend([q,t]);log.append({'ref':f.GetReference(),'pin':pad.GetNumber(),'net':name,'result':'NEEDS_ROUTE'})
print('Fanout vias',sum('via' in a for a in log),'pending',sum('result' in a for a in log),flush=True)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(out),b)
out.with_suffix('.kicad_pro').write_text(path.with_suffix('.kicad_pro').read_text())
(w/('led-plane-fanout.json' if len(sys.argv)>3 else 'plane-fanout.json')).write_text(json.dumps(log,indent=2))
