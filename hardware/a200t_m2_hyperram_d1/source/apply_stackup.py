"""Apply the JLC08081H-1080 construction read from JLCPCB's live quote UI.
Nominal finished thickness is 0.8 mm; listed copper/dielectric sum is 0.7566 mm.
The 0.0217 mm mask entries account for that nominal difference for visualization,
and are not a separately specified coating process requirement.
"""
from pathlib import Path
import sys,json
R=Path(__file__).resolve().parents[1];path=Path(sys.argv[1]) if len(sys.argv)>1 else R/'jmr_a200t_hyperram_d1.kicad_pcb'
from sexpr import parse,dump,child
construction=[('1080','prepreg',.0764,3.91),('FR4 core','core',.075,3.99),('2116','prepreg',.1088,4.16),('FR4 core','core',.075,3.99),('2116','prepreg',.1088,4.16),('FR4 core','core',.075,3.99),('1080','prepreg',.0764,3.91)]
layers=['F.Cu','In1.Cu','In2.Cu','In3.Cu','In4.Cu','In5.Cu','In6.Cu','B.Cu']
q=lambda x:'"'+x+'"'
lines=['(stackup','(layer "F.SilkS" (type "Top Silk Screen") (color "White"))','(layer "F.Paste" (type "Top Solder Paste"))','(layer "F.Mask" (type "Top Solder Mask") (thickness 0.0217) (color "Green") (epsilon_r 3.8))']
for i,layer in enumerate(layers):
 lines.append(f'(layer {q(layer)} (type "copper") (thickness {0.035 if i in [0,7] else 0.0152}))')
 if i<7:
  mat,kind,th,er=construction[i];lines.append(f'(layer "dielectric {i+1}" (type {q(kind)}) (thickness {th}) (material {q(mat)}) (epsilon_r {er}))')
lines.extend(['(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.0217) (color "Green") (epsilon_r 3.8))','(layer "B.Paste" (type "Bottom Solder Paste"))','(layer "B.SilkS" (type "Bottom Silk Screen") (color "White"))','(copper_finish "ENIG")','(dielectric_constraints no)','(edge_connector yes)','(castellated_pads no)','(edge_plating no)',')'])
s=path.read_text();b=parse(s);setup=child(b,'setup');old=child(setup,'stackup')
if old is not None:setup.remove(old)
setup.insert(1,parse('\n'.join(lines)))
def formatted(value):
 if not isinstance(value,list):return dump(value)
 if not any(isinstance(v,list) for v in value):return dump(value)
 return '('+str(value[0])+'\n'+'\n'.join(formatted(v) for v in value[1:])+')'
path.write_text(formatted(b)+'\n')
(R/'review/stackup.json').write_text(json.dumps({'name':'JLC08081H-1080','source':'https://cart.jlcpcb.com/quote','observed_date':'2026-10-26','nominal_finished_mm':.8,'listed_copper_dielectric_sum_mm':.7566,'outer_copper_mm':.035,'inner_copper_mm':.0152,'dielectrics':[{'material':m,'type':k,'thickness_mm':t,'epsilon_r':e} for m,k,t,e in construction],'mask_model_thickness_each_mm':.0217,'mask_note':'Visualization allocation of nominal thickness remainder; actual mask process remains manufacturer controlled.','surface_finish':'ENIG','order_submitted':False},indent=2)+'\n')
print('Applied JLC08081H-1080 / ENIG stack metadata')
