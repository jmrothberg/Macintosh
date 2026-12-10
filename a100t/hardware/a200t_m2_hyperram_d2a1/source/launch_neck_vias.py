"""Give unfinished D4 lead tips legal through-via exits, moving host mids only."""
from pathlib import Path
import pcbnew as p,json,re,shutil,math
R=Path(__file__).resolve().parents[1];src=R/'review/full-neck-trial.kicad_pcb';out=R/'review/neck-launch-trial.kicad_pcb'
b=p.LoadBoard(str(src));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));removed=[];log=[];host={a.GetNetname() for a in b.FindFootprintByReference('J1').Pads()}-{'GND',''}
d=json.loads((R/'review/routing/full-neck-trial/patch-drc.json').read_text());names=list(dict.fromkeys(re.search(r'\[(.*)\]',i['items'][0]['description']).group(1) for i in d['unconnected_items']));reopened=set()
for net in names:
 if net not in host:continue
 tips=[]
 for t in b.GetTracks():
  if isinstance(t,p.PCB_VIA) or t.GetNetname()!=net or t.GetLayer() not in [0,2]:continue
  for pt in [t.GetStart(),t.GetEnd()]:
   if abs(p.ToMM(pt.y)-36.7)<.00001:tips.append((p.ToMM(pt.x),p.ToMM(pt.y),t.GetLayer()))
 if not tips:continue
 choices=[]
 for x,y,layer in tips:
  for dy in [-.45,-.6,-.8,-1,-1.2,-1.4,-1.6,-1.8,-2,-2.2]:
   for dx in [0,-.1,.1,-.2,.2,-.3,.3,-.4,.4,-.5,.5,-.6,.6,-.8,.8,-1,1,-1.2,1.2,-1.5,1.5]:
    end=v(x+dx,y+dy);line=p.SHAPE_SEGMENT(v(x,y),end,mm(.1));via=p.SHAPE_SEGMENT(end,end,mm(.4));hole=p.SHAPE_SEGMENT(end,end,mm(.2));bad=False;colliders=[]
    for f in b.GetFootprints():
     for a in f.Pads():
      if a.GetNetname()==net:continue
      al=0 if a.IsOnLayer(0) else 2 if a.IsOnLayer(2) else None
      if al is None:continue
      shape=a.GetEffectiveShape(al)
      if via.Collide(shape,mm(.105)) or hole.Collide(shape,mm(.255)) or a.IsOnLayer(layer) and line.Collide(shape,mm(.105)):bad=True;break
     if bad:break
    if bad:continue
    for t in b.GetTracks():
     if t.GetNetname()==net:continue
     tv=isinstance(t,p.PCB_VIA);shape=t.GetEffectiveShape();clash=via.Collide(shape,mm(.105)) or hole.Collide(shape,mm(.255)) or (tv or t.GetLayer()==layer) and line.Collide(shape,mm(.105))
     if tv:
      th=p.SHAPE_SEGMENT(t.GetPosition(),t.GetPosition(),t.GetDrill());clash=clash or via.Collide(th,mm(.255)) or line.Collide(th,mm(.255))
     if clash:
      if t.GetNetname() in host and not t.IsLocked():colliders.append(t)
      else:bad=True;break
    if not bad:choices.append((len(colliders)*10+math.hypot(dx,dy),x,y,layer,end,colliders))
 if not choices:print('NO LAUNCH',net,flush=True);continue
 _,x,y,layer,end,colliders=min(choices,key=lambda a:a[0])
 for t in colliders:reopened.add(t.GetNetname());b.Remove(t);removed.append(t)
 ni=b.FindNet(net);t=p.PCB_TRACK(b);t.SetStart(v(x,y));t.SetEnd(end);t.SetLayer(layer);t.SetWidth(mm(.1));t.SetNet(ni);t.SetLocked(True);b.Add(t)
 t=p.PCB_VIA(b);t.SetPosition(end);t.SetWidth(mm(.4));t.SetDrill(mm(.2));t.SetLayerPair(0,2);t.SetViaType(p.VIATYPE_THROUGH);t.SetIsFree(True);t.SetNet(ni);t.SetLocked(True);b.Add(t)
 rec=dict(net=net,from_mm=[x,y],layer=layer,via_mm=[p.ToMM(z) for z in end],removed_host_copper=len(colliders));log.append(rec);print(rec,flush=True)
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(out),b);shutil.copy2(src.with_suffix('.kicad_pro'),out.with_suffix('.kicad_pro'));(R/'review/neck-via-launches.json').write_text(json.dumps(dict(launches=log,reopened=sorted(reopened)),indent=2)+'\n')
import os;os._exit(0)
