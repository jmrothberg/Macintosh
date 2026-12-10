"""Prepare a separate routing working copy; never erase a routed board on rebuild."""
from pathlib import Path
import pcbnew as p
r=Path(__file__).resolve().parents[1];b=p.LoadBoard(str(r/'jmr_carrier_c2.kicad_pcb'));mm=p.FromMM
v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
# Tighten converter placement before routing; footprints retain existing nets.
fs={f.GetReference():f for f in b.GetFootprints()}
poses={'U1':(43,43,0),'L1':(49,43,0),'C1':(39,40.5,180),'C2':(39,44,180),'C3':(45,39,0),'C4':(54,40.5,0),'C5':(54,45.5,0),
'U2':(63,43,0),'C6':(68,38,0),'C7':(63,49,0),'R3':(71,43,90),
'U4':(145,43,90),'D2':(149,27,90),'U12':(135,38,0),
'C26':(131,38,90),'C27':(135,42,0),'C28':(144,38,0),
'U13':(135,47,0),'U14':(145,51,0),'C29':(131,47,90),'C30':(150,51,90)}
for ref,(x,y,a) in poses.items():fs[ref].SetPosition(v(x,y));fs[ref].SetOrientationDegrees(a)
def bbox(f):
 q=f.GetBoundingBox(False,False);return [p.ToMM(q.GetX())-.25,p.ToMM(q.GetY())-.25,p.ToMM(q.GetRight())+.25,p.ToMM(q.GetBottom())+.25]
def clash(a,c):return a[0]<c[2] and a[2]>c[0] and a[1]<c[3] and a[3]>c[1]
fixed=set(poses)|{ref for ref in fs if ref.startswith(('J','H','SW'))}|{'U5','U8','U9','U11','U17','JP1','JP2','JP3'}
occupied=[bbox(fs[x]) for x in fixed]+[(78,52,122,99),(155,29,183,69),(158,77,183,94),(23,72,65,96),(53,97,76,111),(23,46,35,60),(47,115,66,131)]
for f in sorted((f for ref,f in fs.items() if ref not in fixed),key=lambda f:-(bbox(f)[2]-bbox(f)[0])*(bbox(f)[3]-bbox(f)[1])):
 ox,oy=p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)
 for dx,dy in sorted([(x,y) for x in range(-100,101) for y in range(-90,91)],key=lambda q:q[0]**2+q[1]**2):
  f.SetPosition(v(ox+dx,oy+dy));q=bbox(f)
  if q[0]<20 or q[1]<37 or q[2]>182 or q[3]>129:continue
  if not any(clash(q,c) for c in occupied):occupied.append(q);break
 else:raise RuntimeError(f.GetReference())
# Main ground/power and functional-isolation domain: routing review must check returns.
net=b.GetNetsByName()
def zone(name,layer,pts):
 z=p.ZONE(b);z.SetLayer(layer);z.SetNetCode(net[name].GetNetCode());z.SetLocalClearance(mm(.25));z.SetThermalReliefGap(mm(.25));z.SetThermalReliefSpokeWidth(mm(.3));z.SetPadConnection(p.ZONE_CONNECTION_FULL)
 o=z.Outline();o.NewOutline()
 for x,y in pts:o.Append(mm(x),mm(y))
 b.Add(z)
main=[(18.6,18.6),(183.4,18.6),(183.4,30),(153,30),(153,117),(183.4,117),(183.4,131.4),(18.6,131.4)]
iso=[(156,33),(183.4,33),(183.4,114),(156,114)]
zone('GND',p.In1_Cu,main);zone('ISO_GND',p.In1_Cu,iso)
zone('VDD_IO',p.In2_Cu,main);zone('ISO_3V3',p.In2_Cu,iso)
# Short, fixed switching-converter connections, retained by the autorouter.
def track(name,pts,width):
 for a,c in zip(pts,pts[1:]):
  t=p.PCB_TRACK(b);t.SetStart(v(*a));t.SetEnd(v(*c));t.SetWidth(mm(width));t.SetLayer(p.F_Cu);t.SetNetCode(net[name].GetNetCode());t.SetLocked(True);b.Add(t)
track('BUCK_SW',[(44.1375,43),(46.75,43)],.6)
track('BUCK_SW',[(45.775,39),(46.75,39.975),(46.75,43)],.3)
track('BUCK_BST',[(44.225,39),(44.225,41.9625),(44.1375,42.05)],.2)
track('V5',[(39.775,44),(41.8125,44),(41.8625,43.95),(41.8625,43)],.4)
track('V5',[(39.95,40.5),(40.3,40.5),(40.3,43),(41.8625,43)],.4)
track('VDD_IO',[(51.25,43),(53.05,43),(53.05,40.5)],.6)
track('VDD_IO',[(53.05,43),(53.05,45.5)],.6)
for item in b.GetDrawings():
 if isinstance(item,p.PCB_TEXT) and item.GetText()=='VGA MONITOR':item.SetPosition(v(109,36.5))
b.BuildConnectivity();p.SaveBoard(str(r/'review/routing/pre-route.kicad_pcb'),b)
assert p.ExportSpecctraDSN(b,str(r/'review/routing/carrier.dsn'))
# Explicit exported routing classes; board netclasses are also recorded in project.
import sys
sys.path.insert(0,str(r.parent/'asic_carrier_rev_c/source'))
from sexpr import parse,dump,child,children,Q
path=r/'review/routing/carrier.dsn';doc=parse(path.read_text().replace('(string_quote ")','(string_quote "QUOTE")'));network=child(doc,'network');default=child(network,'class')
groups={'Power5V':(['V5','V5_FUSED','VBUS_IN','KB_5V'],.6),'PowerRails':(['VDD_CORE','VCORE_REG','VDD_IO','ISO_3V3','ISO_5V'],.3)}
for name,(nets,width) in groups.items():
 default[:]=[x for x in default if isinstance(x,list) or x not in nets]
 network.append(['class',name]+nets+[['circuit',['use_via',Q('Via[0-3]_600:300_um')]],['rule',['width',int(width*1000)],['clearance',150]]])
# Signals use 0.15 mm clearance and 0.20 mm tracks; manufacturer supports both.
child(child(default,'rule'),'clearance')[1]=150
structure=child(doc,'structure')
for rule in children(child(structure,'rule'),'clearance'):rule[1]=150
path.write_text(dump(doc).replace('(string_quote "QUOTE")','(string_quote ")'))
print('Routing working copy exported with explicit power widths')
