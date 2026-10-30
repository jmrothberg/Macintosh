import pcbnew as p,pathlib,shutil,os
r=pathlib.Path('/home/jonathan/Macintosh/hardware/a200t_m2_hyperram_d2');b=p.LoadBoard(str(r/'trial_triangle_safe.kicad_pcb'));out=r/'trial_direct.kicad_pcb';held=[]
for t in list(b.GetTracks()):
 if t.GetNetname()!='HR_DQ2':continue
 if isinstance(t,p.PCB_VIA):
  if abs(p.ToMM(t.GetPosition().x)-28.02)<.001:b.Remove(t);held.append(t)
 elif t.GetLayer()==2 and 24.13<=p.ToMM(t.GetStart().x)<28.1:b.Remove(t);held.append(t)
v=lambda a:p.VECTOR2I(p.FromMM(a[0]),p.FromMM(a[1]))
for layer,points in [(2,[(24.1319,23.844),(26.1,24.0)]),(0,[(26.1,24.0),(27.4,25.2),(27.4,26.65),(27.8,26.65),(28.02,26.68)])]:
 for a,c in zip(points,points[1:]):
  t=p.PCB_TRACK(b);t.SetStart(v(a));t.SetEnd(v(c));t.SetWidth(p.FromMM(.1072));t.SetLayer(layer);t.SetNet(b.FindNet('HR_DQ2'));b.Add(t)
t=p.PCB_VIA(b);t.SetPosition(v((26.1,24.0)));t.SetWidth(p.FromMM(.4));t.SetDrill(p.FromMM(.2));t.SetLayerPair(0,2);t.SetViaType(p.VIATYPE_THROUGH);t.SetNet(b.FindNet('HR_DQ2'));b.Add(t)

for t in list(b.GetTracks()):
 if t.GetNetname()=='HR_RESET_N' and not isinstance(t,p.PCB_VIA) and t.GetLayer()==0 and abs(p.ToMM(t.GetStart().x)-25)<.001 and abs(p.ToMM(t.GetStart().y)-24)<.001:
  b.Remove(t);held.append(t)
pts=[(25,24),(25.45,23.55),(26.9,23.55),(27.35,24)]
for a,c in zip(pts,pts[1:]):
 t=p.PCB_TRACK(b);t.SetStart(v(a));t.SetEnd(v(c));t.SetWidth(p.FromMM(.1072));t.SetLayer(0);t.SetNet(b.FindNet('HR_RESET_N'));b.Add(t)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(out),b);shutil.copy2(r/'jmr_a200t_hyperram_d2.kicad_pro',out.with_suffix('.kicad_pro'));os._exit(0)
