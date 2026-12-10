from pathlib import Path
import subprocess
r=Path(__file__).resolve().parents[1];b=str(r/'jmr_carrier_c3.kicad_pcb');v=r/'review/final-views';ger=r/'manufacturing/gerbers'
def run(args):subprocess.run(['kicad-cli']+args,check=True,stdout=subprocess.DEVNULL)
run(['pcb','export','gerbers','--layers','F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts','--use-drill-file-origin','--subtract-soldermask','-o',str(ger)+'/',b])
run(['pcb','export','drill','--drill-origin','plot','--excellon-separate-th','--generate-map','--generate-report','-o',str(ger)+'/',b])
for name,layers in [('assembly-top','F.Fab,F.Silkscreen,Edge.Cuts'),('layer-1-top','F.Cu,Edge.Cuts'),('layer-2-ground','In1.Cu,Edge.Cuts'),('layer-3-power','In2.Cu,Edge.Cuts'),('layer-4-bottom','B.Cu,Edge.Cuts')]:
 run(['pcb','export','svg','--layers',layers,'--mode-single','--page-size-mode','2','--exclude-drawing-sheet','--black-and-white','--sketch-pads-on-fab-layers','-o',str(v/(name+'.svg')),b])
run(['pcb','export','pdf','--layers','F.Fab,F.Silkscreen,Edge.Cuts','--mode-single','--sketch-pads-on-fab-layers','--black-and-white','-o',str(v/'assembly-top.pdf'),b])
run(['pcb','export','pdf','--layers','F.Cu,In1.Cu,In2.Cu,B.Cu','--common-layers','Edge.Cuts','--mode-multipage','--black-and-white','--include-border-title','-o',str(r/'review/layer-pdf-stage')+'/',b])
(v/'copper-layers.pdf').write_bytes((r/'review/layer-pdf-stage/jmr_carrier_c3.pdf').read_bytes())
run(['sch','export','pdf','-o',str(v/'schematic.pdf'),str(r/'jmr_carrier_c3.kicad_sch')])
print('Gerbers, drills, assembly, four layers and 15-sheet schematic exported')
