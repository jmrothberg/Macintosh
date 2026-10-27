"""Conservative grid escape/connection helper; every result must pass native DRC.
Consumes extracted PCB obstacles. Does not replace KiCad's geometry verification.
"""
import json,sys,math,heapq,os
import numpy as np
from PIL import Image,ImageDraw
g=json.load(open(sys.argv[1]));net=sys.argv[2]
start=list(map(float,sys.argv[3:5]));end=list(map(float,sys.argv[5:7]));outfile=sys.argv[7];end_layer=int(sys.argv[8]) if len(sys.argv)>8 else 0;start_layer=int(sys.argv[9]) if len(sys.argv)>9 else 0
width=float(sys.argv[10]) if len(sys.argv)>10 else .15
step=float(os.environ.get('JMR_ROUTE_GRID','.025'));ox=18;oy=18;W=round(166/step)+1;H=round(114/step)+1
def xy(x,y):return ((x-ox)/step,(y-oy)/step)
def point(p):return tuple(int(round(v)) for v in xy(*p))
def world(p):return [round(ox+p[0]*step,5),round(oy+p[1]*step,5)]
def obstacle_grid(layer,radius):
 im=Image.new('1',(W,H));d=ImageDraw.Draw(im)
 for item in g:
  if item['net']==net:
   if layer=='all' and item.get('via'):
    x,y=item['a'];r=.56
    xa,ya=xy(x-r,y-r);xb,yb=xy(x+r,y+r);d.ellipse([xa,ya,xb,yb],fill=1)
   continue
  if layer!='all' and layer not in item['layers']:continue
  if item['kind']=='keepout':
   x0,y0,x1,y1=item['box'];kr=max(0,radius-.15);d.rectangle([xy(x0-kr,y0-kr),xy(x1+kr,y1+kr)],fill=1);continue
  if item['kind']=='pad':
   x,y=item['pos'];sx,sy=item['size'];ang=math.radians(-item['angle']);pr=radius+(.05 if item.get('npth') else 0)
   if item.get('circle'):
    r=max(sx,sy)/2+pr;a,b=xy(x-r,y-r);c,e=xy(x+r,y+r);d.ellipse([a,b,c,e],fill=1)
   else:
    sx=sx/2+pr;sy=sy/2+pr
    pts=[xy(x+a*math.cos(ang)-b*math.sin(ang),y+a*math.sin(ang)+b*math.cos(ang)) for a,b in [(-sx,-sy),(sx,-sy),(sx,sy),(-sx,sy)]]
    d.rectangle([math.ceil(min(a for a,b in pts)),math.ceil(min(b for a,b in pts)),math.floor(max(a for a,b in pts)),math.floor(max(b for a,b in pts))],fill=1)
  else:
   a=item['a'];b=item['b'];r=item['width']/2+radius+.01
   d.line([xy(*a),xy(*b)],fill=1,width=math.ceil(2*r/step))
   for x,y in [a,b]:
    xa,ya=xy(x-r,y-r);xb,yb=xy(x+r,y+r);d.ellipse([xa,ya,xb,yb],fill=1)
 d.rectangle([0,0,W-1,H-1],outline=1,width=6)
 return np.array(im,dtype=np.bool_)
# Signal paths use top/bottom. Layer 2 is an optional short power-layer escape.
layers=[0,2];grids=[obstacle_grid(l,.15+width/2+.03) for l in layers]
vgrid=obstacle_grid('all',.15+.3+.03)
s=point(start);t=point(end)
# Targets can be tracks/vias; prefer connecting on the top unless physically absent.
starts=[(s[0],s[1],k) for k in [layers.index(start_layer)] if not grids[k][s[1],s[0]]]
targets={(t[0],t[1],k) for k in [layers.index(end_layer)] if not grids[k][t[1],t[0]]}
if not starts or not targets:
 print('blocked endpoint',net,s,t,starts,targets);sys.exit(2)
def h(x,y):
 dx=abs(x-t[0]);dy=abs(y-t[1]);return max(dx,dy)+.414214*min(dx,dy)
weight=float(os.environ.get('JMR_ROUTE_WEIGHT','1'));heap=[];dist={};parent={}
for a in starts:dist[a]=0;heapq.heappush(heap,(h(a[0],a[1]),0,a))
dirs=[(1,0,1),(-1,0,1),(0,1,1),(0,-1,1),(1,1,1.414214),(1,-1,1.414214),(-1,1,1.414214),(-1,-1,1.414214)]
finish=None;expanded=0
while heap:
 _,cost,u=heapq.heappop(heap)
 if cost!=dist.get(u):continue
 if u in targets:finish=u;break
 expanded+=1
 if expanded>1800000:break
 x,y,k=u;grid=grids[k]
 for dx,dy,w in dirs:
  xx=x+dx;yy=y+dy
  if xx<1 or yy<1 or xx>=W-1 or yy>=H-1 or grid[yy,xx]:continue
  if dx and dy and (grid[y,xx] or grid[yy,x]):continue
  v=(xx,yy,k);new=cost+w*(1.0 if k<2 else 1.5)
  if new<dist.get(v,1e99):dist[v]=new;parent[v]=u;heapq.heappush(heap,(new+weight*h(xx,yy),new,v))
 if not vgrid[y,x]:
  for kk in range(2):
   if kk==k or grids[kk][y,x]:continue
   v=(x,y,kk);new=cost+25
   if new<dist.get(v,1e99):dist[v]=new;parent[v]=u;heapq.heappush(heap,(new+weight*h(x,y),new,v))
if finish is None:
 print('NO PATH',net,'expanded',expanded);sys.exit(3)
path=[finish]
while path[-1] in parent:path.append(parent[path[-1]])
path.reverse()
# Remove intermediate collinear grid vertices.
out=[path[0]]
for i in range(1,len(path)-1):
 a=path[i-1];b=path[i];c=path[i+1]
 if (b[0]-a[0],b[1]-a[1],b[2]-a[2])!=(c[0]-b[0],c[1]-b[1],c[2]-b[2]):out.append(b)
out.append(path[-1])
result={'net':net,'points':[[*world(p),layers[p[2]]] for p in out],'start':start,'end':end,'expanded':expanded}
json.dump(result,open(outfile,'w'));print('ROUTED',net,len(out),'vertices',expanded,'expanded')
