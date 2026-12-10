"""Native KiCad fanout, inherited D4 switching loop, planes, DSN export."""
from pathlib import Path
import json,math,xml.etree.ElementTree as E
import pcbnew as p
from sexpr import parse,dump,child,children
R=Path(__file__).resolve().parents[1];N='jmr_a200t_hyperram_d2';mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
b=p.LoadBoard(str(R/(N+'.kicad_pcb')));fs={f.GetReference():f for f in b.GetFootprints()}
netdoc=E.parse(R/'review/card.net.xml')
for net in netdoc.findall('.//nets/net'):
 name=net.attrib['name'];ni=b.FindNet(name)
 if ni is None:ni=p.NETINFO_ITEM(b,name);b.Add(ni)
 for node in net.findall('node'):
  ref=node.attrib['ref'];pin=node.attrib['pin'];f=fs.get(ref)
  if f:
   for pad in f.Pads():
    if pad.GetNumber()==pin:
     old=pad.GetNetname()
     assert not old or old==name,(ref,pin,old,name)
     pad.SetNet(ni)
nets=b.GetNetsByName()
def xy(a):return (p.ToMM(a.GetPosition().x),p.ToMM(a.GetPosition().y))
def tr(net,pts,width=.15,layer=p.F_Cu):
 for a,z in zip(pts,pts[1:]):
  if a==z:continue
  t=p.PCB_TRACK(b);t.SetStart(v(*a));t.SetEnd(v(*z));t.SetWidth(mm(width));t.SetLayer(layer);t.SetNetCode(nets[net].GetNetCode());t.SetLocked(True);b.Add(t)
def via(net,pt,dia=.45,drill=.2):
 t=p.PCB_VIA(b);t.SetPosition(v(*pt));t.SetWidth(mm(dia));t.SetDrill(mm(drill));t.SetLayerPair(p.F_Cu,p.B_Cu);t.SetNetCode(nets[net].GetNetCode());t.SetLocked(True);b.Add(t)
# All copper is regenerated, but the known-good U2 SW loop geometry is reused.
old=p.LoadBoard(str(R.parents[1]/'board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/jmr_a100t_m2_plug.kicad_pcb'))
for t0 in old.GetTracks():
 if t0.GetNetname()!='SW_1V0' or isinstance(t0,p.PCB_VIA):continue
 tr('SW_1V0',[(p.ToMM(t0.GetStart().x),p.ToMM(t0.GetStart().y)-9),(p.ToMM(t0.GetEnd().x),p.ToMM(t0.GetEnd().y)-9)],p.ToMM(t0.GetWidth()),t0.GetLayer())
poly=[(-4.75,-8.75),(40.75,-8.75),(40.75,37.75),(21.75,37.75),(21.75,42.2),(.25,42.2),(.25,37.75),(-4.75,37.75)]
for layer,net in [(p.In1_Cu,'GND'),(p.In3_Cu,'FPGA_1V0'),(p.In4_Cu,'FPGA_3V3'),(p.In6_Cu,'GND')]:
 z=p.ZONE(b);z.SetLayer(layer);z.SetNetCode(nets[net].GetNetCode());z.SetLocalClearance(mm(.15));z.SetPadConnection(p.ZONE_CONNECTION_FULL);z.SetMinThickness(mm(.1));o=z.Outline();o.NewOutline()
 for x,y in poly:o.Append(mm(x),mm(y))
 b.Add(z)
# Full connected BGA fanout, conventional through vias placed BETWEEN solder balls.
for ref in ['U1','U6']:
 for pad in fs[ref].Pads():
  net=pad.GetNetname()
  if not net or net.startswith('unconnected-'):continue
  x,y=xy(pad);pt=(x+.5,y+.5)
  tr(net,[(x,y),pt],.15);via(net,pt)
# Relocate underside bypass to avoid through-via dogbones and header solder tails.
def bbox(f):
 q=f.GetBoundingBox(False,False);return [p.ToMM(q.GetLeft()),p.ToMM(q.GetTop()),p.ToMM(q.GetRight()),p.ToMM(q.GetBottom())]
def clash(a,z,g=.12):return a[0]<z[2]+g and a[2]>z[0]-g and a[1]<z[3]+g and a[3]>z[1]-g
occ=[]
for t in b.GetTracks():
 if isinstance(t,p.PCB_VIA):
  x,y=xy(t);occ.append((x-.23,y-.23,x+.23,y+.23))
occ.extend(bbox(fs[ref]) for ref in ['J2','J3','U5'])
capindices={}
for f in fs.values():
 if not f.IsFlipped() or f.GetReference()=='U5':continue
 ox,oy=xy(f)
 if f.GetReference().startswith('C') and f.GetValue()=='100n':
  supply=next((a.GetNetname() for a in f.Pads() if a.GetNetname()!='GND'),None)
  targets=[a for a in fs['U1'].Pads() if a.GetNetname()==supply]
  if targets:
   index=capindices.get(supply,0);ox,oy=xy(targets[index%len(targets)]);capindices[supply]=index+1
 for dx,dy in sorted([(i*.25,j*.25) for i in range(-64,65) for j in range(-64,65)],key=lambda a:a[0]**2+a[1]**2):
  f.SetPosition(v(ox+dx,oy+dy));q=bbox(f)
  if q[0]<-4.5 or q[2]>40.5 or q[1]<-8.5 or q[3]>37.5:continue
  if not any(clash(q,z) for z in occ):occ.append(q);break
 else:raise RuntimeError(f.GetReference())
b.BuildConnectivity();filler=p.ZONE_FILLER(b);filler.Fill(b.Zones())
p.SaveBoard(str(R/'review/pre-route.kicad_pcb'),b)
(R/'review/pre-route.kicad_pro').write_bytes((R/(N+'.kicad_pro')).read_bytes())
assert p.ExportSpecctraDSN(b,str(R/'review/card.dsn'))
path=R/'review/card.dsn';s=parse(path.read_text().replace('(string_quote ")','(string_quote "QUOTE")'));structure=child(s,'structure')
for layer in children(structure,'layer'):
 if layer[1] in ['In1.Cu','In3.Cu','In4.Cu','In6.Cu']:child(layer,'type')[1]='power'
for img in children(child(s,'library'),'image'):
 if 'J1_D1' in img[1]:img[:]=[a for a in img if not (isinstance(a,list) and a[0]=='keepout')]
network=child(s,'network');default=child(network,'class');rule=child(default,'rule');child(rule,'width')[1]=150;child(rule,'clearance')[1]=100
for rr in children(child(structure,'rule'),'clearance'):rr[1]=100
for name,ns,width in [('AuxPower',['FPGA_1V8','HR_1V8'],300)]:
 default[:]=[x for x in default if isinstance(x,list) or x not in ns]
 network.append(['class',name]+ns+[['circuit',child(default,'circuit')[1]],['rule',['width',width],['clearance',100]]])
path.write_text(dump(s).replace('(string_quote "QUOTE")','(string_quote ")'))
print('Prepared native planes/fanout and router input')
