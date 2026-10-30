import pcbnew as p,pathlib,os
r=pathlib.Path('/home/jonathan/Macintosh/hardware/a200t_m2_hyperram_d2');f=r/'trial_allloops.kicad_pcb';b=p.LoadBoard(str(f))
for t in b.GetTracks():
 if isinstance(t,p.PCB_VIA) or t.GetNetname()!='HR_RWDS' or t.GetLayer()!=0:continue
 for get,setter in [(t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)]:
  q=get();x,y=p.ToMM(q.x),p.ToMM(q.y)
  if x<25 and y>27.5:q.y-=p.FromMM(.12)
  if abs(x-33.6375)<.001 and 25.5<y<27.0:q.x+=p.FromMM(.022)
  setter(q)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(f),b);os._exit(0)
