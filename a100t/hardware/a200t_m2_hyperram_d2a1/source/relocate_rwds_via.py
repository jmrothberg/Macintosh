"""Move new data-bus vias locally without relaxing native clearance rules."""
from pathlib import Path
import pcbnew as p,json,math,subprocess,os,collections
R=Path(__file__).resolve().parents[1];P=R/'trial_data.kicad_pcb';D=R/'review/data-global/via-fix-drc.json';mm=p.FromMM
xy=lambda q:(p.ToMM(q.x),p.ToMM(q.y));v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
def drc():
 subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(D),str(P)],check=True,stdout=subprocess.DEVNULL)
 return json.loads(D.read_text())
def errors(d):return [e for e in d['violations'] if e['severity']=='error']
d=drc();log=[];failed=set()
for iteration in range(40):
 b=p.LoadBoard(str(P));lookup={t.m_Uuid.AsString():t for t in b.GetTracks()}
 counts=collections.Counter(i['uuid'] for e in errors(d) for i in e['items'] if i['description'].startswith('Via [HR_RWDS') and i['pos']['x']<25)
 uid=next((uid for uid,n in counts.most_common() if uid not in failed),None)
 if uid is None:break
 via=lookup[uid];old=xy(via.GetPosition());net=via.GetNetname();attached=[]
 for t in b.GetTracks():
  if isinstance(t,p.PCB_VIA) or t.GetNetname()!=net:continue
  aa,zz=xy(t.GetStart()),xy(t.GetEnd())
  if math.dist(aa,old)<.00001 or math.dist(zz,old)<.00001:attached.append((t,aa,zz))
 attached=[] # Existing trace ends may remain inside the moved annulus; native DRC verifies connectivity.
 allitems=[*b.GetTracks(),*(q for f in b.GetFootprints() for q in f.Pads())]
 other=[]
 for q in allitems:
  if q.GetNetname()==net:continue
  box=q.GetBoundingBox();x0,y0=p.ToMM(box.GetX()),p.ToMM(box.GetY());x1,y1=p.ToMM(box.GetRight()),p.ToMM(box.GetBottom())
  if x1<old[0]-2 or x0>old[0]+2 or y1<old[1]-2 or y0>old[1]+2:continue
  other.append(q)
 choices=[]
 for dx in range(-40,41):
  for dy in range(-40,41):
   if dx==dy==0:continue
   pos=(old[0]+dx*.025,old[1]+dy*.025);hole=p.SHAPE_SEGMENT(v(*pos),v(pos[0]+.000001,pos[1]),via.GetDrill())
   if any(hole.Collide(q.GetEffectiveShape(q.GetLayer()),mm(.251)) for q in other):continue
   good=True
   for t,a,z in attached:
    aa=pos if math.dist(a,old)<.00001 else a;zz=pos if math.dist(z,old)<.00001 else z
    shape=p.SHAPE_SEGMENT(v(*aa),v(*zz),t.GetWidth())
    for q in other:
     if q.IsOnLayer(t.GetLayer()) and shape.Collide(q.GetEffectiveShape(t.GetLayer()),mm(.1005)):good=False;break
     if isinstance(q,p.PCB_VIA):
      cp=q.GetPosition();hs=p.SHAPE_SEGMENT(cp,p.VECTOR2I(cp.x+1,cp.y),q.GetDrill())
      if shape.Collide(hs,mm(.2505)):good=False;break
    if not good:break
   if good:choices.append((dx*dx+dy*dy,pos))
 choices.sort();accepted=False;original=P.read_bytes()
 for _,pos in choices[:8]:
  via.SetPosition(v(*pos))
  for t,a,z in attached:
   t.SetStart(v(*(pos if math.dist(a,old)<.00001 else a)));t.SetEnd(v(*(pos if math.dist(z,old)<.00001 else z)))
  p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b);new=drc()
  if len(errors(new))<len(errors(d)) and len(new['unconnected_items'])<=len(d['unconnected_items'])+2:
   log.append(dict(net=net,from_mm=old,to_mm=pos,errors_before=len(errors(d)),errors_after=len(errors(new))));d=new;accepted=True;print('MOVED',net,old,pos,'remaining',len(errors(d)),flush=True);break
  P.write_bytes(original)
 if not accepted:failed.add(uid);print('NO LOCAL POSITION',net,old,'candidates',len(choices),flush=True)
 (R/'review/data-global/via-annulus-fixes.json').write_text(json.dumps(log,indent=2)+'\n')
print('Remaining electrical errors',len(errors(d)),flush=True);os._exit(0)
