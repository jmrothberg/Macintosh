"""Isolated outer-layer data-bus routing trial; all other copper fixed."""
from pathlib import Path
import pcbnew as p,shutil,copy,os
from sexpr import parse,dump,child,children,Q
R=Path(__file__).resolve().parents[1];W=R/'review/data-front-global';W.mkdir(exist_ok=True)
b=p.LoadBoard(str(R/'jmr_a200t_hyperram_d2.kicad_pcb'))
nets={'HR_RWDS'}|{'HR_DQ'+str(i) for i in range(8)};removed=[]
for t in list(b.GetTracks()):
 if t.GetNetname() in nets:b.Remove(t);removed.append(t)
 else:t.SetLocked(True)
 for_via=isinstance(t,p.PCB_VIA)
 if for_via:
  t.SetIsFree(True)
  t.SetWidth(max(t.GetWidth(0),t.GetDrill()+p.FromMM(.3)))
P=W/'base.kicad_pcb';p.SaveBoard(str(P),b);shutil.copy2(R/'jmr_a200t_hyperram_d2.kicad_pro',P.with_suffix('.kicad_pro'))
path=W/'data.dsn';assert p.ExportSpecctraDSN(b,str(path))
s=parse(path.read_text().replace('(string_quote ")','(string_quote "QUOTE")'));st=child(s,'structure')
for img in children(child(s,'library'),'image'):
 if 'J1_D1' in img[1]:img[:]=[a for a in img if not(isinstance(a,list) and a[0]=='keepout')]
rule=child(st,'rule');rule[:]=['rule',['width','100'],['clearance','100']]
for kind in ['wire_via','pin_via','smd_via','via_via','area_via']:rule.append(['clearance','100',['type',kind]])
network=child(s,'network');classes=children(network,'class');default=classes[0];uv=child(child(default,'circuit'),'use_via')
lib=child(s,'library');template=next(x for x in children(lib,'padstack') if 'Via[0-7]' in x[1]);small=copy.deepcopy(template);small[1]=Q('Via[0-7]_500:200_um')
for sh in children(small,'shape'):child(sh,'circle')[2]='500'
if not any(x[1]==small[1] for x in children(lib,'padstack')):lib.append(small)
if small[1] not in child(st,'via'):child(st,'via').append(Q(small[1]))
for c in classes:network.remove(c)
allnets=[n[1] for n in children(network,'net')]
network.append(['class','MemoryData']+[Q(n) for n in allnets if n in nets]+[['circuit',['use_via',Q(small[1])],['use_layer',Q('F.Cu'),Q('B.Cu')]],['rule',['width','107.2'],['clearance','100']]])
network.append(['class','Fixed']+[Q(n) for n in allnets if n not in nets]+[['circuit',uv.copy()],['rule',['width','100'],['clearance','100']]])
st.append(['keepout',Q('outer_memory_corridor'),['rect',Q('B.Cu'),'24500','-31000','29500','-22000']])
path.write_text(dump(s).replace('(string_quote "QUOTE")','(string_quote ")'))
print('Isolated routing trial exported; 9 data signals movable, other copper locked.',flush=True);os._exit(0)
