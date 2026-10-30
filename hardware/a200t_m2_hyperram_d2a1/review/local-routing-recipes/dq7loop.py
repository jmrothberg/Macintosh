import pcbnew as p,pathlib,shutil,os
r=pathlib.Path('/home/jonathan/Macintosh/hardware/a200t_m2_hyperram_d2');b=p.LoadBoard(str(r/'trial_combined.kicad_pcb'));out=r/'trial_allloops.kicad_pcb';held=[];v=lambda a:p.VECTOR2I(p.FromMM(a[0]),p.FromMM(a[1]))
for t in list(b.GetTracks()):
 if isinstance(t,p.PCB_VIA) or t.GetLayer()!=0:continue
 n=t.GetNetname();a=(p.ToMM(t.GetStart().x),p.ToMM(t.GetStart().y));c=(p.ToMM(t.GetEnd().x),p.ToMM(t.GetEnd().y))
 remove=n=='HR_DQ7' and a[0]>30
 remove|=n=='HR_DQ0' and abs(a[0]-21.7466)<.001 and abs(a[1]-24)<.001
 remove|=n=='HR_1V8' and all(31.59<=x<=32.53 and 26.67<=y<=32.51 for x,y in [a,c])
 if remove:b.Remove(t);held.append(t)
for ref in ['C54','C55']:
 pad=next(q for q in b.FindFootprintByReference(ref).Pads() if q.GetNumber()=='1');pos=pad.GetPosition()
 planes=[z for z in b.Zones() if z.GetNetname()=='HR_1V8' and any(z.IsOnLayer(l) and z.GetFilledPolysList(l).Contains(pos) for l in [8,10])];print(ref,'plane',len(planes),flush=True);assert planes
 t=p.PCB_VIA(b);t.SetPosition(pos);t.SetWidth(p.FromMM(.4));t.SetDrill(p.FromMM(.2));t.SetLayerPair(0,2);t.SetViaType(p.VIATYPE_THROUGH);t.SetNet(b.FindNet('HR_1V8'));b.Add(t)
for net,pts in [('HR_DQ0',[(21.7466,24),(22.35,24.6),(26,25)]),('HR_DQ7',[(32,27),(31.9,27.1),(31.9,27.6),(32.3,28),(32.3,29.8),(32.9,29.8),(32.9,28),(32.6,27.7),(32.4138,27.3651)])]:
 for aa,cc in zip(pts,pts[1:]):
  t=p.PCB_TRACK(b);t.SetStart(v(aa));t.SetEnd(v(cc));t.SetWidth(p.FromMM(.1072));t.SetLayer(0);t.SetNet(b.FindNet(net));b.Add(t)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(out),b);shutil.copy2(r/'jmr_a200t_hyperram_d2.kicad_pro',out.with_suffix('.kicad_pro'));os._exit(0)
