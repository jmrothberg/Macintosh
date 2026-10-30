"""Measure point-to-point copper paths, excluding dangling branches.
Includes actual traversed via depth and dielectric-dependent delay estimate.
"""
from pathlib import Path
import pcbnew as p,math,heapq,json,sys
R=Path(__file__).resolve().parents[1];b=p.LoadBoard(sys.argv[1] if len(sys.argv)>1 else str(R/'jmr_a200t_hyperram_d2.kicad_pcb'))
layers=[0,4,6,8,10,12,14,2];die=[.0764,.075,.1088,.075,.1088,.075,.0764];copper=[.035]+[.0152]*6+[.035]
z={layers[0]:0};height=0
for i in range(1,8):height+=copper[i-1]/2+die[i-1]+copper[i]/2;z[layers[i]]=height
def xy(q):return (round(p.ToMM(q.x),4),round(p.ToMM(q.y),4))
def pad(ref,pin):return next(a for a in b.FindFootprintByReference(ref).Pads() if a.GetNumber()==pin)
def measure(net,a,c):
 ts=[t for t in b.GetTracks() if t.GetNetname()==net];segments=[t for t in ts if not isinstance(t,p.PCB_VIA)];vias=[t for t in ts if isinstance(t,p.PCB_VIA)]
 points={(*xy(t.GetStart()),t.GetLayer()) for t in segments}|{(*xy(t.GetEnd()),t.GetLayer()) for t in segments}|{(*xy(t.GetPosition()),l) for t in vias for l in layers}|{(*xy(q.GetPosition()),q.GetLayer()) for q in [a,c]}
 # Same-net interior crossings are electrical junctions too. Native DRC does
 # not flag those; omitting them can falsely count a shorted tuning loop.
 crossings=[]; contacts=[]
 def projection(pt,t):
  ax,ay=xy(t.GetStart());bx,by=xy(t.GetEnd());dx,dy=bx-ax,by-ay;den=dx*dx+dy*dy
  k=max(0,min(1,((pt[0]-ax)*dx+(pt[1]-ay)*dy)/den)) if den else 0
  return (round(ax+k*dx,4),round(ay+k*dy,4),t.GetLayer())
 for i,t in enumerate(segments):
  ax,ay=xy(t.GetStart());bx,by=xy(t.GetEnd());rx,ry=bx-ax,by-ay
  for u in segments[i+1:]:
   if t.GetLayer()!=u.GetLayer():continue
   # Copper can meet at the side of a track, without a centreline crossing.
   # Include those native-connectivity junctions rather than assuming that
   # every router anchor was placed exactly on a centreline.
   adjacent=bool({xy(t.GetStart()),xy(t.GetEnd())}&{xy(u.GetStart()),xy(u.GetEnd())})
   for first,second in ([] if adjacent else [(t,u),(u,t)]):
    for endpt in [first.GetStart(),first.GetEnd()]:
     aa=(*xy(endpt),first.GetLayer());cc=projection(aa,second)
     distance=math.dist(aa[:2],cc[:2])
     if .00001<distance<=(p.ToMM(first.GetWidth())+p.ToMM(second.GetWidth()))/2+.00001:
      points.update([aa,cc]);contacts.append((aa,cc,first.m_Uuid.AsString()))
   cx,cy=xy(u.GetStart());dx,dy=xy(u.GetEnd());sx,sy=dx-cx,dy-cy
   den=rx*sy-ry*sx
   if abs(den)<1e-12:continue
   k=((cx-ax)*sy-(cy-ay)*sx)/den;h=((cx-ax)*ry-(cy-ay)*rx)/den
   if -1e-7<=k<=1+1e-7 and -1e-7<=h<=1+1e-7:
    pt=(round(ax+k*rx,4),round(ay+k*ry,4),t.GetLayer());points.add(pt)
    if 1e-5<k<1-1e-5 and 1e-5<h<1-1e-5:crossings.append(pt)
 for via in vias:
  for t in segments:
   aa=(*xy(via.GetPosition()),t.GetLayer());cc=projection(aa,t)
   distance=math.dist(aa[:2],cc[:2])
   if .00001<distance<=(p.ToMM(via.GetWidth(t.GetLayer()))+p.ToMM(t.GetWidth()))/2+.00001:
    points.update([aa,cc]);contacts.append((aa,cc,t.m_Uuid.AsString()))
 # Include side contacts between endpoint BGA pads and other same-net tracks.
 # A tuned track touching its own pad is an electrical shortcut, not added delay.
 for endpoint in [a,c]:
  aa=(*xy(endpoint.GetPosition()),endpoint.GetLayer())
  radius=min(p.ToMM(endpoint.GetSize().x),p.ToMM(endpoint.GetSize().y))/2
  for t in segments:
   if t.GetLayer()!=endpoint.GetLayer():continue
   if aa[:2] in [xy(t.GetStart()),xy(t.GetEnd())]:continue
   cc=projection(aa,t);distance=math.dist(aa[:2],cc[:2])
   if distance<=radius+p.ToMM(t.GetWidth())/2:
    points.update([aa,cc]);contacts.append((aa,cc,t.m_Uuid.AsString()))
 graph={pt:[] for pt in points};edges={}
 def edge(aa,cc,length,layer,uid):
  er=2.99 if layer in [0,2] else 3.99;delay=length*math.sqrt(er)/.299792458
  graph[aa].append((cc,delay));graph[cc].append((aa,delay));edges[(aa,cc)]=edges[(cc,aa)]=(length,layer,uid)
 for aa,cc,uid in contacts:edge(aa,cc,math.dist(aa[:2],cc[:2]),aa[2],uid)
 for t in segments:
  ax,ay=xy(t.GetStart());cx,cy=xy(t.GetEnd());dx,dy=cx-ax,cy-ay;den=dx*dx+dy*dy;assert den
  on=[]
  for pt in points:
   x,y,l=pt
   if l!=t.GetLayer():continue
   k=((x-ax)*dx+(y-ay)*dy)/den
   if -.0001<=k<=1.0001 and math.hypot(x-ax-k*dx,y-ay-k*dy)<.002:on.append((k,pt))
  on.sort()
  for (_,aa),(_,cc) in zip(on,on[1:]):edge(aa,cc,math.dist(aa[:2],cc[:2]),t.GetLayer(),t.m_Uuid.AsString())
 for t in vias:
  x,y=xy(t.GetPosition())
  for l,m in zip(layers,layers[1:]):edge((x,y,l),(x,y,m),abs(z[l]-z[m]),-1,t.m_Uuid.AsString())
 start=(*xy(a.GetPosition()),a.GetLayer());end=(*xy(c.GetPosition()),c.GetLayer());dist={start:0};prev={};q=[(0,start)]
 while q:
  d,aa=heapq.heappop(q)
  if d!=dist[aa]:continue
  if aa==end:break
  for cc,w in graph[aa]:
   nd=d+w
   if nd<dist.get(cc,math.inf):dist[cc]=nd;prev[cc]=aa;heapq.heappush(q,(nd,cc))
 assert end in dist,(net,'no connected point-to-point route')
 path=[];cc=end
 while cc!=start:aa=prev[cc];length,l,uid=edges[(aa,cc)];path.append(dict(a=aa,b=cc,length_mm=length,layer=l,uuid=uid));cc=aa
 path.reverse();bylayer={str(l):sum(e['length_mm'] for e in path if e['layer']==l) for l in layers+[-1]};viauids={e['uuid'] for e in path if e['layer']==-1}
 return dict(net=net,length_mm=sum(e['length_mm'] for e in path),layer_lengths_mm=bylayer,estimated_delay_ps=dist[end],equivalent_outer_mm=dist[end]*.299792458/math.sqrt(2.99),via_count=len(viauids),interior_crossings=crossings,path=path)
data={};u=b.FindFootprintByReference('U1');m=b.FindFootprintByReference('U6')
for net in ['HR_RWDS']+['HR_DQ'+str(i) for i in range(8)]:
 a=next(a for a in u.Pads() if a.GetNetname()==net);c=next(a for a in m.Pads() if a.GetNetname()==net);data[net]=measure(net,a,c)
for suffix,ref,ball,memball in [('P','R16','Y16','B2'),('N','R17','AA16','B1')]:
 src=measure('HR_CK_'+suffix+'_SRC',pad('U1',ball),pad(ref,'1'));load=measure('HR_CK_'+suffix,pad(ref,'2'),pad('U6',memball))
 data['CK_'+suffix]=dict(source=src,load=load,length_mm=src['length_mm']+load['length_mm'],estimated_delay_ps=src['estimated_delay_ps']+load['estimated_delay_ps'],equivalent_outer_mm=src['equivalent_outer_mm']+load['equivalent_outer_mm'])
result=dict(method='Shortest connected copper path; no dangling-branch sum. Layer-dependent dielectric approximation, actual traversed via depth. Package internal delay and buffer/22-ohm RC delay are not modeled.',layers_z_mm=z,signals=data)
(R/'review/hyperbus-paths.json').write_text(json.dumps(result,indent=2)+'\n')
for n,a in data.items():print(n,'length',round(a['length_mm'],3),'outer-equivalent',round(a['equivalent_outer_mm'],3),'delay ps',round(a['estimated_delay_ps'],2),'vias',a.get('via_count'))
