"""Find a short DRC-safe pad escape to an outer-layer via."""
from pathlib import Path
import pcbnew as p,sys,math,json
P=Path(sys.argv[1]);ref=sys.argv[2];pin=sys.argv[3];b=p.LoadBoard(str(P));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));f=next(x for x in b.GetFootprints() if x.GetReference()==ref);pad=f.FindPadByNumber(pin);net=pad.GetNetname();pos=pad.GetPosition();x,y=p.ToMM(pos.x),p.ToMM(pos.y)
pads=[q for fp in b.GetFootprints() for q in fp.Pads()];tracks=b.GetTracks();opts=[]
for dx in [i*.1 for i in range(-20,21)]:
 for dy in [i*.1 for i in range(-20,21)]:
  # Filled/capped via-in-pad is allowed by this board's fabrication process.
  opts.append((dx*dx+dy*dy,dx,dy))
for _,dx,dy in sorted(opts):
 loc=v(x+dx,y+dy);t=p.PCB_TRACK(b);t.SetStart(pos);t.SetEnd(loc);t.SetLayer(p.F_Cu);t.SetWidth(mm(.15));t.SetNet(pad.GetNet());via=p.PCB_VIA(b);via.SetPosition(loc);via.SetWidth(mm(.6));via.SetDrill(mm(.3));via.SetViaType(p.VIATYPE_THROUGH);via.SetLayerPair(0,2);via.SetNet(pad.GetNet());bad=False
 for q in pads:
  if q.GetNetname()==net:continue
  for l in [p.F_Cu,p.B_Cu]:
   if not q.IsOnLayer(l):continue
   shape=q.GetEffectiveShape(l)
   if shape.Collide(via.GetEffectiveShape(l),mm(.16)) or (l==p.F_Cu and shape.Collide(t.GetEffectiveShape(l),mm(.16))):bad=True;break
  if bad:break
 if bad:continue
 for q in tracks:
  if isinstance(q,p.PCB_VIA) and math.hypot(p.ToMM(q.GetPosition().x-loc.x),p.ToMM(q.GetPosition().y-loc.y))<.56:bad=True;break
  if q.GetNetname()==net:continue
  l=q.GetLayer();shape=q.GetEffectiveShape(l)
  if shape.Collide(via.GetEffectiveShape(l),mm(.16)) or (l==p.F_Cu and shape.Collide(t.GetEffectiveShape(l),mm(.16))):bad=True;break
 if bad:continue
 
 if loc!=pos:b.Add(t)
 b.Add(via);b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b);print(json.dumps({'net':net,'via':[x+dx,y+dy],'pad':[x,y]}));break
else:raise SystemExit('No short escape found')
