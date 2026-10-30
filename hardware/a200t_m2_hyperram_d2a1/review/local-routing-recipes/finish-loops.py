import pcbnew as p,pathlib,os
r=pathlib.Path('/home/jonathan/Macintosh/hardware/a200t_m2_hyperram_d2');f=r/'trial_allloops.kicad_pcb';b=p.LoadBoard(str(f));held=[]
for t in list(b.GetTracks()):
 if isinstance(t,p.PCB_VIA) or t.GetLayer()!=0:continue
 if t.GetNetname()=='HR_1V8' and abs(p.ToMM(t.GetStart().x)-31.6)<.001 and abs(p.ToMM(t.GetStart().y)-26.675)<.001:b.Remove(t);held.append(t)
 if t.GetNetname()=='HR_RWDS':
  for get,setter in [(t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)]:
   q=get()
   if p.ToMM(q.x)<25 and p.ToMM(q.y)>27.5:setter(p.VECTOR2I(q.x,q.y+p.FromMM(.12)))
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(f),b);os._exit(0)
