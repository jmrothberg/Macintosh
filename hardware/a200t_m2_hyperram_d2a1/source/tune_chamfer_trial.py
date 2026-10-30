"""Add checked, chamfered length compensation; never relax board rules."""
from pathlib import Path
import pcbnew as p, math, json, subprocess, runpy, sys, collections, shutil
R=Path(__file__).resolve().parents[1]; P=R/'trial_chamfer.kicad_pcb'
sys.argv=[str(R/'source/measure_hyperbus.py'),str(P)]
m=runpy.run_path(sys.argv[0]); b=m['b']; mm=p.FromMM
v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
xy=lambda q:(p.ToMM(q.x),p.ToMM(q.y))
pro=P.with_suffix('.kicad_pro').read_bytes()
shutil.copy2(P,R/'review/before-chamfer.kicad_pcb')
log=[]; keep=[]
def measure(net):
 a=next(a for a in b.FindFootprintByReference('U1').Pads() if a.GetNetname()==net)
 c=next(a for a in b.FindFootprintByReference('U6').Pads() if a.GetNetname()==net)
 return m['measure'](net,a,c)
def spatial(net,layer):
 grid=collections.defaultdict(list); shapes=[]
 for q in [*b.GetTracks(),*(a for f in b.GetFootprints() for a in f.Pads())]:
  if q.GetNetname()==net or not q.IsOnLayer(layer):continue
  shape=q.GetEffectiveShape(layer); box=q.GetBoundingBox(); clearance=.115
  if isinstance(q,p.PCB_VIA): clearance=max(clearance,.25+p.ToMM(q.GetDrill())/2-p.ToMM(q.GetWidth(0))/2+.01)
  i=len(shapes);shapes.append((shape,mm(clearance)))
  for x in range(math.floor(p.ToMM(box.GetX())-.5),math.ceil(p.ToMM(box.GetRight())+.5)+1):
   for y in range(math.floor(p.ToMM(box.GetY())-.5),math.ceil(p.ToMM(box.GetBottom())+.5)+1):grid[(x,y)].append(i)
 return grid,shapes
def clear(points,width,grid,shapes):
 if any(not(18<x<40.5 and 12<y<40) for x,y in points[1:-1]):return False
 for a,c in zip(points,points[1:]):
  if math.dist(a,c)<.00001:continue
  shape=p.SHAPE_SEGMENT(v(*a),v(*c),width)
  ids=set()
  for x in range(math.floor(min(a[0],c[0])-.2),math.ceil(max(a[0],c[0])+.2)+1):
   for y in range(math.floor(min(a[1],c[1])-.2),math.ceil(max(a[1],c[1])+.2)+1):ids.update(grid[(x,y)])
  if any(shape.Collide(shapes[i][0],shapes[i][1]) for i in ids):return False
 return True
def self_clear(points,edited):
 layer=edited.GetLayer();width=edited.GetWidth();net=edited.GetNetname()
 own=[q for q in b.GetTracks() if q.GetNetname()==net and q.m_Uuid.AsString()!=edited.m_Uuid.AsString() and q.IsOnLayer(layer)]
 new=[]
 for aa,cc in zip(points,points[1:]):
  shape=p.SHAPE_SEGMENT(v(*aa),v(*cc),width)
  for q in own:
   if isinstance(q,p.PCB_VIA):
    if min(math.dist(aa,xy(q.GetPosition())),math.dist(cc,xy(q.GetPosition())))<.0001:continue
   else:
    ends=[xy(q.GetStart()),xy(q.GetEnd())]
    shared=[x for x in [aa,cc] for y in ends if math.dist(x,y)<.0001]
    if shared:
     end=shared[0];other=next((x for x in [aa,cc] if math.dist(x,end)>.0001),None);oldother=next((x for x in ends if math.dist(x,end)>.0001),None)
     if other and oldother:
      aa1=(other[0]-end[0],other[1]-end[1]);aa2=(oldother[0]-end[0],oldother[1]-end[1])
      if sum(x*y for x,y in zip(aa1,aa2))/math.hypot(*aa1)/math.hypot(*aa2)>.5:return False
     continue
   if shape.Collide(q.GetEffectiveShape(layer),mm(.23)):return False
  for prev in new[:-1]:
   if shape.Collide(prev,mm(.23)):return False
  new.append(shape)
 return True
# Same-net test prevents copper self-contact; native DRC enforces different-net spacing.
target=27.4

for net in ['HR_DQ7','HR_DQ4','HR_DQ1','HR_DQ0','HR_RWDS']:
 for iteration in range(40):
  before=measure(net);need=target-before['equivalent_outer_mm']
  if need<.5:break
  lookup={t.m_Uuid.AsString():t for t in b.GetTracks()}; seen=set(); options=[]
  for e in before['path']:
   if e['layer'] not in [0,2,6,12] or e['uuid'] in seen:continue
   seen.add(e['uuid']);t=lookup[e['uuid']];a=xy(t.GetStart());c=xy(t.GetEnd());length=math.dist(a,c)
   if length>.85:options.append((length,t,a,c))
  options.sort(key=lambda z:z[0],reverse=True); accepted=False; caches={}
  for fraction in [1,.75,.5,.25,.125,.0625,.03125]:
   if need*fraction<.25:continue
   for length,t,a,c in options:
    layer=t.GetLayer();ratio=1 if layer in [0,2] else math.sqrt(3.99/2.99);extra=need*fraction/ratio
    if layer not in caches:caches[layer]=spatial(net,layer)
    grid,shapes=caches[layer];dx=(c[0]-a[0])/length;dy=(c[1]-a[1])/length
    for span in [min(length-.2,2.0),min(length-.2,1.2),min(length-.2,.8)]:
     if span<.65:continue
     bevel=min(.2,span/4);height=(extra+(8-4*math.sqrt(2))*bevel)/2
     if height<2*bevel:continue
     for start in [.1,(length-span)/2,length-span-.1]:
      for sign in [-1,1]:
       local=[(0,0),(start,0),(start+bevel,sign*bevel),(start+bevel,sign*(height-bevel)),(start+2*bevel,sign*height),(start+span-2*bevel,sign*height),(start+span-bevel,sign*(height-bevel)),(start+span-bevel,sign*bevel),(start+span,0),(length,0)]
       points=[(a[0]+u*dx-w*dy,a[1]+u*dy+w*dx) for u,w in local]
       points=[q for i,q in enumerate(points) if i==0 or math.dist(q,points[i-1])>.00001]
       if not clear(points,t.GetWidth(),grid,shapes) or not self_clear(points,t):continue
       added=[];b.Remove(t)
       for aa,cc in zip(points,points[1:]):
        q=p.PCB_TRACK(b);q.SetStart(v(*aa));q.SetEnd(v(*cc));q.SetLayer(layer);q.SetWidth(t.GetWidth());q.SetNetCode(t.GetNetCode());b.Add(q);added.append(q)
       after=measure(net)
       if after['interior_crossings'] or abs(after['equivalent_outer_mm']-before['equivalent_outer_mm']-need*fraction)>.015:
        for q in added:b.Remove(q)
        keep.extend(added);b.Add(t);continue
       b.BuildConnectivity();filler=p.ZONE_FILLER(b);filler.Fill(b.Zones());p.SaveBoard(str(P),b);P.with_suffix('.kicad_pro').write_bytes(pro)
       subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(R/'review/tuning-drc.json'),str(P)],check=True,stdout=subprocess.DEVNULL)
       d=json.loads((R/'review/tuning-drc.json').read_text())
       if d['unconnected_items'] or d['violations']:
        for q in added:b.Remove(q)
        keep.extend(added);b.Add(t);print('Native rejected',net,[e['type'] for e in d['violations'][:4]],flush=True);continue
       keep.append(t);accepted=True;log.append(dict(net=net,before=before['equivalent_outer_mm'],after=after['equivalent_outer_mm'],layer=layer,points=points));print('TUNED',net,round(after['equivalent_outer_mm'],4),flush=True)
       break
      if accepted:break
     if accepted:break
    if accepted:break
   if accepted:break
  if not accepted:print('NO CLEAN TUNING SPACE',net,round(need,4),flush=True);break
  (R/'review/chamfer-tuning.json').write_text(json.dumps(log,indent=2)+'\n')
b.BuildConnectivity();filler=p.ZONE_FILLER(b);filler.Fill(b.Zones());p.SaveBoard(str(P),b);P.with_suffix('.kicad_pro').write_bytes(pro)
(R/'review/chamfer-tuning.json').write_text(json.dumps(log,indent=2)+'\n')
print('Accepted length adjustments',len(log),flush=True)
import os;os._exit(0)
