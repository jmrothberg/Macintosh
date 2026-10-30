import pcbnew as p,pathlib,shutil,os
r=pathlib.Path('/home/jonathan/Macintosh/hardware/a200t_m2_hyperram_d2');b=p.LoadBoard(str(r/'trial_direct.kicad_pcb'));out=r/'trial_dq4loop.kicad_pcb';held=[]
for t in list(b.GetTracks()):
 if t.GetNetname()=='HR_DQ4' and not isinstance(t,p.PCB_VIA) and t.GetLayer()==0 and p.ToMM(t.GetStart().x)>35:b.Remove(t);held.append(t)
v=lambda a:p.VECTOR2I(p.FromMM(a[0]),p.FromMM(a[1]));pts=[(36,26),(36.7,26.7),(37.5,26.7),(37.5,25),(36.9,25),(36.9,25.6293),(36.5293,26)]
for a,c in zip(pts,pts[1:]):
 t=p.PCB_TRACK(b);t.SetStart(v(a));t.SetEnd(v(c));t.SetWidth(p.FromMM(.1072));t.SetLayer(0);t.SetNet(b.FindNet('HR_DQ4'));b.Add(t)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(out),b);shutil.copy2(r/'jmr_a200t_hyperram_d2.kicad_pro',out.with_suffix('.kicad_pro'));os._exit(0)
