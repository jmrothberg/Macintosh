"""Explore outer-layer tuning bridges with two filled/capped vias.
Every acceptance requires physical path gain and a fresh clean native DRC.
"""
from pathlib import Path
import pcbnew as p,math,json,subprocess,runpy,sys,os,shutil
R=Path(__file__).resolve().parents[1];P=R/'jmr_a200t_hyperram_d2.kicad_pcb';sys.argv=[str(R/'source/measure_hyperbus.py')]
m=runpy.run_path(sys.argv[0]);b=m['b'];mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));xy=lambda q:(p.ToMM(q.x),p.ToMM(q.y))
shutil.copy2(P,R/'review/before-outer-bridge-tuning.kicad_pcb');pro=P.with_suffix('.kicad_pro').read_bytes();held=[];log=[]
def measure(n):return m['measure'](n,next(q for q in b.FindFootprintByReference('U1').Pads() if q.GetNetname()==n),next(q for q in b.FindFootprintByReference('U6').Pads() if q.GetNetname()==n))
target=m['data']['HR_RWDS']['equivalent_outer_mm'];vd=2*m['z'][2]*math.sqrt(3.99/2.99)
for net in ['HR_DQ0','HR_DQ1','HR_DQ4','HR_DQ7','HR_RWDS','HR_DQ3']:
 before=measure(net);target=max(x['equivalent_outer_mm'] for n,x in m['data'].items() if n.startswith('HR_'));need=target-before['equivalent_outer_mm'];need*=float(os.environ.get('JMR_TUNE_FRACTION','1'));target=before['equivalent_outer_mm']+need;accepted=False
 other=[q for q in [*b.GetTracks(),*(a for f in b.GetFootprints() for a in f.Pads())] if q.GetNetname()!=net]
 own=[q for q in b.GetTracks() if q.GetNetname()==net and q.IsOnLayer(0)]
 options=sorted([t for t in b.GetTracks() if not isinstance(t,p.PCB_VIA) and t.GetNetname()==net and t.GetLayer()==2 and p.ToMM(t.GetLength())>2],key=lambda q:q.GetLength(),reverse=True)
 for t in options:
  a,c=xy(t.GetStart()),xy(t.GetEnd());L=math.dist(a,c);dx,dy=(c[0]-a[0])/L,(c[1]-a[1])/L
  for span in sorted(set([L-.6]+[1+.2*k for k in range(max(0,int((L-1.6)/.2)))]),reverse=True):
   if span<1:continue
   for start in sorted(set([.3,(L-span)/2,L-span-.3]+[.3+.2*k for k in range(max(0,int((L-span-.6)/.2)))])):
    q0=(a[0]+start*dx,a[1]+start*dy);q1=(a[0]+(start+span)*dx,a[1]+(start+span)*dy)
    if any(not(23<x<39 and 14<y<38) for x,y in [q0,q1]):continue
    good=True
    for qp in [q0,q1]:
     hole=p.SHAPE_SEGMENT(v(*qp),v(qp[0]+.000001,qp[1]),mm(.2));ann=p.SHAPE_SEGMENT(v(*qp),v(qp[0]+.000001,qp[1]),mm(.4))
     if any(hole.Collide(q.GetEffectiveShape(q.GetLayer()),mm(.251)) or ann.Collide(q.GetEffectiveShape(q.GetLayer()),mm(.101)) for q in other):good=False;break
    if not good:continue
    for sign in [-1,1]:
     bevel=.25;height=(need-vd+(8-4*math.sqrt(2))*bevel)/2
     if height<.5:continue
     local=[(0,0),(bevel,sign*bevel),(bevel,sign*(height-bevel)),(2*bevel,sign*height),(span-2*bevel,sign*height),(span-bevel,sign*(height-bevel)),(span-bevel,sign*bevel),(span,0)]
     pts=[(q0[0]+u*dx-w*dy,q0[1]+u*dy+w*dx) for u,w in local]
     if any(not(18<x<40.5 and 12<y<40) for x,y in pts):continue
     shapes=[p.SHAPE_SEGMENT(v(*aa),v(*zz),t.GetWidth()) for aa,zz in zip(pts,pts[1:])];good=True
     for shape in shapes:
      for q in other:
       if q.IsOnLayer(0) and shape.Collide(q.GetEffectiveShape(0),mm(.105)):good=False;break
       if isinstance(q,p.PCB_VIA):
        qp=xy(q.GetPosition());hole=p.SHAPE_SEGMENT(v(*qp),v(qp[0]+.000001,qp[1]),q.GetDrill())
        if shape.Collide(hole,mm(.251)):good=False;break
      if not good:break
      if any(shape.Collide(q.GetEffectiveShape(0),mm(.01)) for q in own):good=False;break
     if not good:continue
     added=[];b.Remove(t)
     for aa,zz,layer in [(a,q0,2),(q1,c,2)]+[(aa,zz,0) for aa,zz in zip(pts,pts[1:])]:
      tr=p.PCB_TRACK(b);tr.SetStart(v(*aa));tr.SetEnd(v(*zz));tr.SetWidth(t.GetWidth());tr.SetLayer(layer);tr.SetNet(b.FindNet(net));b.Add(tr);added.append(tr)
     for qp in [q0,q1]:
      vi=p.PCB_VIA(b);vi.SetPosition(v(*qp));vi.SetWidth(mm(.4));vi.SetDrill(mm(.2));vi.SetViaType(p.VIATYPE_THROUGH);vi.SetLayerPair(0,2);vi.SetNet(b.FindNet(net));b.Add(vi);added.append(vi)
     after=measure(net)
     if abs(after['equivalent_outer_mm']-target)>.05 or after['interior_crossings']:
      for q in added:b.Remove(q)
      held.extend(added);b.Add(t);continue
     b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b);P.with_suffix('.kicad_pro').write_bytes(pro)
     subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(R/'review/outer-bridge-drc.json'),str(P)],stdout=subprocess.DEVNULL,check=True);d=json.loads((R/'review/outer-bridge-drc.json').read_text())
     if d['violations'] or d['unconnected_items']:
      for q in added:b.Remove(q)
      held.extend(added);b.Add(t);print('REJECTED',net,[q['type'] for q in d['violations']],flush=True);continue
     accepted=True;held.append(t);log.append(dict(net=net,before=before['equivalent_outer_mm'],after=after['equivalent_outer_mm'],points=pts));print('BRIDGE TUNED',net,after['equivalent_outer_mm'],flush=True);break
    if accepted:break
   if accepted:break
  if accepted:break
 if not accepted:print('NO BRIDGE SPACE',net,flush=True)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b);P.with_suffix('.kicad_pro').write_bytes(pro);(R/'review/outer-bridge-tuning.json').write_text(json.dumps(log,indent=2)+'\n');os._exit(0)
