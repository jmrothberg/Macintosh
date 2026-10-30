import pcbnew as p,pathlib,math,json,collections,os,shutil
r=pathlib.Path('/home/jonathan/Macintosh/hardware/a200t_m2_hyperram_d2');f=r/'trial_allloops.kicad_pcb';b=p.LoadBoard(str(f));shutil.copy2(f,r/'review/before-return-stitching.kicad_pcb');v=lambda x,y:p.VECTOR2I(p.FromMM(x),p.FromMM(y));xy=lambda q:(p.ToMM(q.x),p.ToMM(q.y));ts=list(b.GetTracks());pads=[q for fp in b.GetFootprints() for q in fp.Pads()];g=[xy(t.GetPosition()) for t in ts if isinstance(t,p.PCB_VIA) and t.GetNetname()=='GND'];planes={l:[z.GetFilledPolysList(l) for z in b.Zones() if z.GetNetname()=='GND' and z.IsOnLayer(l)] for l in [4,14]};grid=collections.defaultdict(list);shapes=[];vias=[q for q in ts if isinstance(q,p.PCB_VIA)]
for q in ts+pads:
 if q.GetNetname()=='GND':continue
 for l in [0,6,12,2]:
  if not q.IsOnLayer(l):continue
  shape=q.GetEffectiveShape(l);box=q.GetBoundingBox();i=len(shapes);shapes.append(shape)
  for x in range(math.floor(p.ToMM(box.GetX())-.7),math.ceil(p.ToMM(box.GetRight())+.7)+1):
   for y in range(math.floor(p.ToMM(box.GetY())-.7),math.ceil(p.ToMM(box.GetBottom())+.7)+1):grid[x,y].append(i)
def valid(x,y):
 pos=v(x,y)
 if not all(any(z.Contains(pos) for z in planes[l]) for l in planes):return False
 if any(math.dist((x,y),xy(q.GetPosition())) < .25+.1+p.ToMM(q.GetDrill())/2+.01 for q in vias):return False
 shape=p.SHAPE_SEGMENT(pos,pos,p.FromMM(.72))
 return not any(shape.Collide(shapes[i],0) for i in set(grid[math.floor(x),math.floor(y)]))
def add(x,y):
 t=p.PCB_VIA(b);t.SetPosition(v(x,y));t.SetWidth(p.FromMM(.4));t.SetDrill(p.FromMM(.2));t.SetLayerPair(0,2);t.SetViaType(p.VIATYPE_THROUGH);t.SetNet(b.FindNet('GND'));b.Add(t);g.append((x,y));vias.append(t)
log=[]
for ref in ['C54','C55']:
 q=next(q for q in b.FindFootprintByReference(ref).Pads() if q.GetNumber()=='2');x,y=xy(q.GetPosition());assert valid(x,y);add(x,y);log.append(dict(reason=ref+' local decoupling ground',x=x,y=y))
for t in sorted([q for q in ts if isinstance(q,p.PCB_VIA) and q.GetNetname().startswith('HR_') and q.GetNetname()!='HR_1V8'],key=lambda t:-min(math.dist(xy(t.GetPosition()),q) for q in g)):
 a=xy(t.GetPosition());before=min(math.dist(a,q) for q in g)
 if before<=1.05:continue
 candidates=[]
 for radius in [.6,.7,.8,.9,1,1.1,1.2,1.4]:
  for k in range(0,360,15):
   x=round(a[0]+radius*math.cos(math.radians(k)),4);y=round(a[1]+radius*math.sin(math.radians(k)),4)
   if valid(x,y):candidates.append((radius,x,y))
  if candidates:break
 if candidates:
  _,x,y=candidates[0];add(x,y);log.append(dict(reason=t.GetNetname(),signal_via=a,previous_nearest_ground_mm=before,x=x,y=y))
 else:log.append(dict(reason=t.GetNetname(),signal_via=a,unresolved=True,nearest_ground_mm=before))
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(f),b);(r/'review/return-stitches-trial.json').write_text(json.dumps(log,indent=2)+'\n');print('Ground additions',sum('x' in a for a in log),'unresolved',sum(a.get('unresolved',False) for a in log),flush=True);os._exit(0)
