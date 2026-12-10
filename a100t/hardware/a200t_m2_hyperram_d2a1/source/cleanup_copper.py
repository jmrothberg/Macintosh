"""Trim unused branch tails; accept changes only with zero native open nets/errors."""
from pathlib import Path
import pcbnew as p,json,subprocess,math,os
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d2.kicad_pcb';pro=path.with_suffix('.kicad_pro');pr=pro.read_bytes();removed=[];boards=[];log=[]
def save(b):
 b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b);pro.write_bytes(pr)
def report():
 subprocess.run(['kicad-cli','pcb','drc','--all-track-errors','--format','json','-o',str(R/'review/cleanup-drc.json'),str(path)],check=True,stdout=subprocess.DEVNULL)
 return json.loads((R/'review/cleanup-drc.json').read_text())
def valid(d):return not d['unconnected_items'] and not [e for e in d['violations'] if e['severity']=='error']
d=report();assert valid(d);before=path.read_bytes();b=p.LoadBoard(str(path));boards.append(b)
bad={i['uuid'] for e in d['violations'] if e['type']=='track_dangling' for i in e['items']};alltracks=list(b.GetTracks());pads=[a for f in b.GetFootprints() for a in f.Pads()]
for t in alltracks:
 if isinstance(t,p.PCB_VIA) or t.m_Uuid.AsString() not in bad:continue
 a=t.GetStart();c=t.GetEnd();dx=c.x-a.x;dy=c.y-a.y;den=dx*dx+dy*dy
 if not den:continue
 ks={0.,1.}
 def point(q,allowance=2):
  k=((q.x-a.x)*dx+(q.y-a.y)*dy)/den
  if 0<k<1 and math.hypot(q.x-a.x-k*dx,q.y-a.y-k*dy)<=allowance:ks.add(k)
 for q in alltracks:
  if q==t or q.GetNetname()!=t.GetNetname():continue
  if isinstance(q,p.PCB_VIA):point(q.GetPosition(),q.GetWidth()/2)
  elif q.GetLayer()==t.GetLayer():
   point(q.GetStart(),(q.GetWidth()+t.GetWidth())/2);point(q.GetEnd(),(q.GetWidth()+t.GetWidth())/2)
   e=q.GetStart();f=q.GetEnd();ux=f.x-e.x;uy=f.y-e.y;cross=dx*uy-dy*ux
   if cross:
    k=((e.x-a.x)*uy-(e.y-a.y)*ux)/cross;j=((e.x-a.x)*dy-(e.y-a.y)*dx)/cross
    if 0<k<1 and 0<=j<=1:ks.add(k)
 for q in pads:
  if q.GetNetname()==t.GetNetname() and q.IsOnLayer(t.GetLayer()) and t.GetEffectiveShape().Collide(q.GetEffectiveShape(t.GetLayer()),0):point(q.GetPosition(),max(q.GetSize())/2)
 if len(ks)<=2:continue
 points=[p.VECTOR2I(round(a.x+k*dx),round(a.y+k*dy)) for k in sorted(ks)];b.Remove(t);removed.append(t)
 for aa,cc in zip(points,points[1:]):
  if aa==cc:continue
  n=p.PCB_TRACK(b);n.SetStart(aa);n.SetEnd(cc);n.SetLayer(t.GetLayer());n.SetWidth(t.GetWidth());n.SetNet(t.GetNet());n.SetLocked(t.IsLocked());b.Add(n)
save(b);d=report()
if not valid(d):path.write_bytes(before);raise RuntimeError('Branch splitting failed native verification; original restored')
for passno in range(10):
 ids={i['uuid'] for e in d['violations'] if e['type'] in ['track_dangling','via_dangling'] for i in e['items']}
 if not ids:break
 base=path.read_bytes();b=p.LoadBoard(str(path));boards.append(b);selected=[]
 for t in list(b.GetTracks()):
  if t.m_Uuid.AsString() not in ids:continue
  # Preserve intentional filled/capped vias in solder lands and the U2 EP.
  if isinstance(t,p.PCB_VIA) and (any(a.GetPosition()==t.GetPosition() for f in b.GetFootprints() for a in f.Pads()) or abs(p.ToMM(t.GetPosition().x)-6.3)<.7 and abs(p.ToMM(t.GetPosition().y)+5.7)<.7):continue
  b.Remove(t);removed.append(t);selected.append(t.m_Uuid.AsString())
 if not selected:break
 save(b);after=report()
 if valid(after):d=after;log.append(dict(pass_number=passno,batch_removed=len(selected)));continue
 path.write_bytes(base);accepted=0
 for uid in selected:
  prior=path.read_bytes();b=p.LoadBoard(str(path));boards.append(b);t=next((q for q in b.GetTracks() if q.m_Uuid.AsString()==uid),None)
  if t is None:continue
  b.Remove(t);removed.append(t);save(b);after=report()
  if valid(after):d=after;accepted+=1
  else:path.write_bytes(prior)
 log.append(dict(pass_number=passno,individual_removed=accepted))
 if not accepted:break
(R/'review/copper-cleanup.json').write_text(json.dumps(dict(method='Split used branches at native intersections, remove unused tails, refill and accept only zero-error/zero-open native DRC results.',passes=log,remaining_dangling=sum(e['type'] in ['track_dangling','via_dangling'] for e in d['violations'])),indent=2)+'\n');print('Copper cleanup:',log,'remaining dangling',sum(e['type'] in ['track_dangling','via_dangling'] for e in d['violations']),flush=True)
os._exit(0)
