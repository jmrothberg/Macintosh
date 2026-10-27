"""Preserve the working D4 contact escape topology in a reversible trial.
Its two internal signal layers map to the new card's two internal signal layers.
"""
from pathlib import Path
import pcbnew as p,shutil
R=Path(__file__).resolve().parents[1];b=p.LoadBoard(str(R/'review/edge-io-trial.kicad_pcb'))
old=p.LoadBoard(str(R.parents[1]/'board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/jmr_a100t_m2_plug.kicad_pcb'))
cut=36.7;remove_cut=36.7;mm=p.FromMM;removed=[]
names={a.GetNetname() for a in b.FindFootprintByReference('J1').Pads() if a.GetNetname() and not a.GetNetname().startswith('unconnected-')}
for t in list(b.GetTracks()):
 if t.GetNetname() in names and (max(p.ToMM(t.GetStart().y),p.ToMM(t.GetEnd().y))>=remove_cut or t.GetNetname()!='GND' and not t.IsLocked()):
  b.Remove(t);removed.append(t)
count=0
for t in old.GetTracks():
 if t.GetNetname() not in names:continue
 via=isinstance(t,p.PCB_VIA);aa=[p.ToMM(v) for v in t.GetStart()];cc=[p.ToMM(v) for v in t.GetEnd()]
 if max(aa[1],cc[1])<cut:continue
 if via:
  if aa[1]<cut:continue
  n=p.PCB_VIA(b);n.SetPosition(t.GetPosition());n.SetWidth(max(mm(.45),t.GetWidth(p.F_Cu)));n.SetDrill(max(mm(.2),t.GetDrill()));n.SetLayerPair(p.F_Cu,p.B_Cu);n.SetViaType(p.VIATYPE_THROUGH);n.SetIsFree(True)
 else:
  if min(aa[1],cc[1])<cut:
   hi,lo=(aa,cc) if aa[1]>=cut else (cc,aa);fraction=(cut-lo[1])/(hi[1]-lo[1]);end=[lo[0]+fraction*(hi[0]-lo[0]),cut]
   aa,cc=hi,end
  if aa==cc:continue
  n=p.PCB_TRACK(b);n.SetStart(p.VECTOR2I(mm(aa[0]),mm(aa[1])));n.SetEnd(p.VECTOR2I(mm(cc[0]),mm(cc[1])));n.SetWidth(max(mm(.1),t.GetWidth()));layer=old.GetStandardLayerName(t.GetLayer());n.SetLayer({'F.Cu':0,'In1.Cu':6,'In2.Cu':12,'B.Cu':2}[layer])
 n.SetNet(b.FindNet(t.GetNetname()));n.SetLocked(True);b.Add(n);count+=1
# The larger new drill needs 30/50 um extra separation from the neighboring
# contact/trace. Move the ground via and its connected endpoints together.
before=p.VECTOR2I(mm(17.4),mm(41.2));after=p.VECTOR2I(mm(17.37),mm(41.15))
for t in b.GetTracks():
 if t.GetNetname()!='GND':continue
 if isinstance(t,p.PCB_VIA):
  if t.GetPosition()==before:t.SetPosition(after)
 else:
  if t.GetStart()==before:t.SetStart(after)
  if t.GetEnd()==before:t.SetEnd(after)
# Bring the eleven bottom-edge launches above the restored connector topology.
eco=__import__('json').loads((R/'review/host-bank35-routing-eco.json').read_text())
u=b.FindFootprintByReference('U1')
for change in eco['changes']:
 net=change['net'];pad=next(a for a in u.Pads() if a.GetNetname()==net);pt=pad.GetPosition();end=p.VECTOR2I(pt.x,mm(36.29))
 n=p.PCB_TRACK(b);n.SetStart(pt);n.SetEnd(end);n.SetWidth(mm(.1));n.SetLayer(0);n.SetNet(pad.GetNet());n.SetLocked(True);b.Add(n)
 n=p.PCB_VIA(b);n.SetPosition(end);n.SetWidth(mm(.45));n.SetDrill(mm(.2));n.SetLayerPair(0,2);n.SetViaType(p.VIATYPE_THROUGH);n.SetIsFree(True);n.SetNet(pad.GetNet());n.SetLocked(True);b.Add(n)
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(R/'review/full-neck-trial.kicad_pcb'),b);shutil.copy2(R/'jmr_a200t_hyperram_d1.kicad_pro',R/'review/full-neck-trial.kicad_pro')
print('Inherited',count,'D4 connector routing items below y',cut,flush=True)
import os;os._exit(0)
