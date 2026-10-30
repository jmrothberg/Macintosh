"""Human assembly views only; never modifies the source PCB or fabrication plots."""
from pathlib import Path
import pcbnew as p,subprocess,os
R=Path(__file__).resolve().parents[1]
for kind,src in [('card',R/'jmr_a200t_hyperram_d2.kicad_pcb'),('panel',R/'manufacturing/panel/M2_A200T_64MB_D2_panel.kicad_pcb')]:
 b=p.LoadBoard(str(src));out=R/'manufacturing'/kind/'assembly'
 for f in b.GetFootprints():
  ref=f.GetReference();f.Value().SetVisible(False)
  for graphic in list(f.GraphicalItems()):
   if isinstance(graphic,p.PCB_TEXT) and graphic.GetLayer() in [p.F_Fab,p.B_Fab]:graphic.SetText('')
  t=f.Reference();t.SetVisible(ref not in ['J1','TP1','TP2','LOGO1']);t.SetLayer(p.B_Fab if f.IsFlipped() else p.F_Fab)
  t.SetPosition(p.VECTOR2I(f.GetPosition().x,f.GetPosition().y+p.FromMM(1.27 if ref=='J2' else 6.35 if ref=='J3' else 0)))
  size=.3 if ref.startswith(('R','C')) and ref not in ['C84','C85'] else .5
  t.SetTextSize(p.VECTOR2I(p.FromMM(size),p.FromMM(size)));t.SetTextThickness(p.FromMM(.045 if size==.3 else .07));t.SetTextAngle(p.EDA_ANGLE());t.SetMirrored(f.IsFlipped())
 snapshot=out/'assembly-view.kicad_pcb';p.SaveBoard(str(snapshot),b)
 for side,layer in [('top','F.Fab'),('bottom','B.Fab')]:
  cmd=['kicad-cli','pcb','export','svg','--layers',layer+',Edge.Cuts','--page-size-mode','2','--exclude-drawing-sheet','--black-and-white','--mode-single','--output',str(out/(side+'.svg'))]
  if side=='bottom':cmd.append('--mirror')
  subprocess.run(cmd+[str(snapshot)],check=True,stdout=subprocess.DEVNULL)
 snapshot.unlink()
 print(kind,'clean monochrome assembly views exported',flush=True)
os._exit(0)
