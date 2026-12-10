from pathlib import Path
import sys
import pcbnew as p
r=Path(__file__).resolve().parents[1]
b=p.LoadBoard(sys.argv[1]);path=Path(sys.argv[2])
assert p.ExportSpecctraDSN(b,str(path))
sys.path.insert(0,str(r.parent/'asic_carrier_rev_c/source'))
from sexpr import parse,dump,child,children,Q
doc=parse(path.read_text().replace('(string_quote ")','(string_quote "QUOTE")'));network=child(doc,'network');default=child(network,'class')
groups={'Power5V':(['V5','V5_FUSED','VBUS_IN','KB_5V'],.6),'PowerRails':(['VDD_CORE','VCORE_REG','VDD_IO','ISO_3V3','ISO_5V'],.3)}
for name,(nets,width) in groups.items():
 default[:]=[x for x in default if isinstance(x,list) or x not in nets]
 network.append(['class',name]+nets+[['circuit',['use_via',Q('Via[0-3]_600:300_um')]],['rule',['width',int(width*1000)],['clearance',150]]])
# Signals use 0.15 mm clearance and 0.20 mm tracks; manufacturer supports both.
child(child(default,'rule'),'clearance')[1]=150
structure=child(doc,'structure')
for rule in children(child(structure,'rule'),'clearance'):rule[1]=150
path.write_text(dump(doc).replace('(string_quote "QUOTE")','(string_quote ")'))
print(path)
