import pcbnew as p,pathlib,shutil,os
r=pathlib.Path('/home/jonathan/Macintosh/hardware/a200t_m2_hyperram_d2');b=p.LoadBoard(str(r/'trial_dq4loop.kicad_pcb'));out=r/'trial_combined.kicad_pcb';held=[];v=lambda a:p.VECTOR2I(p.FromMM(a[0]),p.FromMM(a[1]))
for t in list(b.GetTracks()):
 n=t.GetNetname()
 if isinstance(t,p.PCB_VIA):continue
 if n=='HR_DQ1' and t.GetLayer()==2:
  for get,setter in [(t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)]:
   q=get();x,y=p.ToMM(q.x),p.ToMM(q.y)
   if 26.64<x<26.86 and 24.94<y<25.37:setter(p.VECTOR2I(q.x-p.FromMM(1.1),q.y))
   if 28.07<x<28.89 and 25.86<y<26.08:setter(p.VECTOR2I(q.x,q.y+p.FromMM(.65)))
 if n=='HR_DQ2' and t.GetLayer()==0 and 26.09<=p.ToMM(t.GetStart().x)<28.02:b.Remove(t);held.append(t)
 if n=='HR_DQ0' and t.GetLayer()==0 and p.ToMM(t.GetLength())>5:b.Remove(t);held.append(t);a=(p.ToMM(t.GetStart().x),p.ToMM(t.GetStart().y));c=(p.ToMM(t.GetEnd().x),p.ToMM(t.GetEnd().y))
for net,pts in [('HR_DQ2',[(26.1,24),(27.7,26.65),(28.02,26.68)]),('HR_DQ0',[a,(26,25),c])]:
 for aa,cc in zip(pts,pts[1:]):
  t=p.PCB_TRACK(b);t.SetStart(v(aa));t.SetEnd(v(cc));t.SetWidth(p.FromMM(.1072));t.SetLayer(0);t.SetNet(b.FindNet(net));b.Add(t)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(out),b);shutil.copy2(r/'jmr_a200t_hyperram_d2.kicad_pro',out.with_suffix('.kicad_pro'));os._exit(0)
