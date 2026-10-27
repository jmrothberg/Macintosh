"""Prepare a reversible push/shove routing trial with the native rules intact."""
from pathlib import Path
import pcbnew as p, json, shutil
from sexpr import parse,dump,child,children,Q
R=Path(__file__).resolve().parents[1]
b=p.LoadBoard(str(R/'review/full-neck-trial.kicad_pcb'))
power={'GND','FPGA_1V0','FPGA_1V8','FPGA_3V3','HR_1V8','SW_1V0','FB_1V0','CORE_COMP','CORE_ZERO','CORE_RT','CORE_SS','CORE_BOOT'}
removed=[]
u=b.FindFootprintByReference('U1')
padpoints={tuple(a.GetPosition()) for a in u.Pads()}
fanout=set()
for t in b.GetTracks():
 if not isinstance(t,p.PCB_VIA) and t.GetLayer()==p.F_Cu and t.GetLength()<p.FromMM(1.2) and (tuple(t.GetStart()) in padpoints or tuple(t.GetEnd()) in padpoints):
  fanout.add(t.m_Uuid.AsString());fanout.add(tuple(t.GetStart()));fanout.add(tuple(t.GetEnd()))
for t in list(b.GetTracks()):
 fixed=t.GetNetname() in power or t.GetNetname().startswith('HR_') or (t.IsLocked() and max(t.GetStart().y,t.GetEnd().y)<p.FromMM(36.699)) or t.m_Uuid.AsString() in fanout or isinstance(t,p.PCB_VIA) and tuple(t.GetPosition()) in fanout
 if not fixed and not isinstance(t,p.PCB_VIA) and t.GetLayer() in [p.In3_Cu,p.In4_Cu]:
  b.Remove(t)
  removed.append(t)
  continue
 t.SetLocked(fixed)
 if isinstance(t,p.PCB_VIA):t.SetIsFree(True)
out=R/'review/neck-global-base.kicad_pcb';p.SaveBoard(str(out),b)
shutil.copy2(R/'jmr_a200t_hyperram_d1.kicad_pro',out.with_suffix('.kicad_pro'))
path=R/'review/neck-global.dsn';assert p.ExportSpecctraDSN(b,str(path))
s=parse(path.read_text().replace('(string_quote ")','(string_quote "QUOTE")'));st=child(s,'structure')
for layer in children(st,'layer'):
 if layer[1] in ['In1.Cu','In3.Cu','In4.Cu','In6.Cu']:child(layer,'type')[1]='power'
for img in children(child(s,'library'),'image'):
 if 'J1_D1' in img[1]:img[:]=[a for a in img if not(isinstance(a,list) and a[0]=='keepout')]
rule=child(st,'rule');rule[:]=['rule',['width','100'],['clearance','100']]
for kind in ['wire_via','pin_via','smd_via','via_via','area_via']:
 rule.append(['clearance','175',['type',kind]])
network=child(s,'network');nets=[n[1] for n in children(network,'net')]
classes=children(network,'class');default=classes[0]
usevia=child(child(default,'circuit'),'use_via')
for c in classes:network.remove(c)
def cl(name,names,width,layers=None):
 c=['class',name]+[Q(n) for n in names]+[['circuit',usevia.copy()],['rule',['width',str(width)],['clearance','100']]]
 if layers:child(c,'circuit').append(['use_layer']+[Q(a) for a in layers])
 network.append(c)
hr=[n for n in nets if n.startswith('HR_') and n not in power]
cl('FixedPower',[n for n in nets if n in power],150)
cl('HyperBus',[n for n in hr if n.startswith('HR_DQ') or n=='HR_RWDS' if n not in ['HR_DQ0','HR_DQ1']],107.2,['B.Cu'])
cl('HyperBusEscape',['HR_DQ0','HR_DQ1'],107.2)
cl('HyperControl',[n for n in hr if n in ['HR_CS_N','HR_RESET_N']],100)
cl('FixedClock',[n for n in hr if n.startswith('HR_CK')],102.1)
cl('default',[n for n in nets if n not in power and n not in hr],100)
# Use a legal 0.40/0.20 mm through via for new host routing.
import copy
lib=child(s,'library');template=next(x for x in children(lib,'padstack') if x[1]=='Via[0-7]_450:200_um');small=copy.deepcopy(template);small[1]=Q('Via[0-7]_400:200_um')
for sh in children(small,'shape'):child(sh,'circle')[2]='400'
lib.append(small);child(st,'via').append(Q(small[1]))
for cll in children(network,'class'):
 uv=child(child(cll,'circuit'),'use_via');uv[:]=['use_via',Q(small[1])]
path.write_text(dump(s).replace('(string_quote "QUOTE")','(string_quote ")'))
print('Exported reversible global trial; memory/power/fanouts locked; host routes movable.')
