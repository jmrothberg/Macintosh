"""One-shot A200T power-network ECO. Preserve host connector and 3.3 V input contract."""
from pathlib import Path
import pcbnew as p,json,math
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d1.kicad_pcb';b=p.LoadBoard(str(path));parts=json.loads((R/'source/components.json').read_text());by={c['ref']:c for c in parts};held=[];mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
def ls(*layers):
 s=p.LSET()
 for layer in layers:s.AddLayer(layer)
 return s
assert by['U2']['mpn']=='TLV62569DBVR','ECO already applied'
for name in ['CORE_BOOT','CORE_COMP','CORE_ZERO','CORE_SS','CORE_RT']:
 b.Add(p.NETINFO_ITEM(b,name))
# Remove routed copper in the changing support area and old feedback/switch network.
for t in list(b.GetTracks()):
 a,z=t.GetStart(),t.GetEnd();xx=[p.ToMM(a.x),p.ToMM(z.x)];yy=[p.ToMM(a.y),p.ToMM(z.y)]
 if t.GetNetname() in ['SW_1V0','FB_1V0'] or (min(xx)<22 and max(xx)>-5 and min(yy)<11 and max(yy)>-9):b.Remove(t);held.append(t)
for ref in ['U2','L1']:
 f=b.FindFootprintByReference(ref);b.Remove(f);held.append(f)
def install(ref,fp,val,mpn,pins,pos,side='F',angle=0,section='power',custom=None):
 assert ref not in by or ref in ['U2','L1']
 if custom is None:
  lib,name=fp.split(':');f=p.FootprintLoad('/usr/share/kicad/footprints/'+lib+'.pretty',name)
 else:f=custom
 assert f,ref
 f.SetReference(ref);f.SetValue(val);f.SetFPID(p.LIB_ID('Card',ref+'_D1'));f.SetPosition(v(*pos));f.SetOrientationDegrees(angle);b.Add(f)
 if side=='B':f.Flip(f.GetPosition(),False)
 for a in f.Pads():
  net=pins.get(a.GetNumber());a.SetNetCode(b.FindNet(net).GetNetCode() if net else 0)
 f.Reference().SetLayer(p.B_Fab if side=='B' else p.F_Fab);f.Reference().SetTextSize(v(.6,.6));f.Value().SetVisible(False)
 c=dict(ref=ref,value=val,mpn=mpn,lcsc='',pins=pins,names={},types={},section=section,footprint='Card:'+ref+'_D1',xy=list(pos),side=side,angle=angle)
 if ref in by:parts.remove(by[ref])
 parts.append(c);by[ref]=c;return f
# Reconstruct TI RTE0016F recommended land pattern, 4219119/A, visually inspected.
u=p.FootprintLoad('/usr/share/kicad/footprints/Package_DFN_QFN.pretty','WQFN-16-1EP_3x3mm_P0.5mm_EP1.68x1.68mm')
for pad in list(u.Pads()):
 if not pad.GetNumber():u.Remove(pad);held.append(pad);continue
 if pad.GetNumber()=='17':pad.SetSize(v(1.65,1.65));pad.SetLayerSet(ls(p.F_Cu,p.F_Mask))
 else:
  sx,sy=p.ToMM(pad.GetSize().x),p.ToMM(pad.GetSize().y);pad.SetSize(v(.6,.24) if sx>sy else v(.24,.6))
 pad.SetLocalSolderMaskMargin(mm(.05))
pa=p.PAD(u);pa.SetAttribute(p.PAD_ATTRIB_SMD);pa.SetShape(p.PAD_SHAPE_ROUNDRECT);pa.SetRoundRectRadiusRatio(.033);pa.SetNumber('');pa.SetSize(v(1.51,1.51));pa.SetPosition(v(0,0));pa.SetLayerSet(ls(p.F_Paste));u.Add(pa)
up={'1':'FPGA_3V3','2':'FPGA_3V3','3':'GND','4':'GND','5':'GND','6':'FB_1V0','7':'CORE_COMP','8':'CORE_RT','9':'CORE_SS','10':'SW_1V0','11':'SW_1V0','12':'SW_1V0','13':'CORE_BOOT','14':'PROGRAM_B','15':None,'16':'FPGA_3V3','17':'GND'}
install('U2','', 'TPS54618','TPS54618RTER',up,(6,-5.7),custom=u)
# Coilcraft XAL5030: 3.31 CENTER pitch; 1.18 x 4.70 pads. Stripe/short lead faces SW.
f=p.FOOTPRINT(b)
for num,x in [('1',-1.655),('2',1.655)]:
 a=p.PAD(f);a.SetNumber(num);a.SetAttribute(p.PAD_ATTRIB_SMD);a.SetShape(p.PAD_SHAPE_ROUNDRECT);a.SetRoundRectRadiusRatio(.1);a.SetPosition(v(x,0));a.SetSize(v(1.18,4.70));a.SetLayerSet(ls(p.F_Cu,p.F_Mask,p.F_Paste));f.Add(a)
for layer,size in [(p.F_Fab,(5.28,5.48)),(p.F_CrtYd,(5.98,6.18))]:
 a=p.PCB_SHAPE(f);a.SetShape(p.SHAPE_T_RECT);a.SetStart(v(-size[0]/2,-size[1]/2));a.SetEnd(v(size[0]/2,size[1]/2));a.SetLayer(layer);a.SetWidth(mm(.05 if layer==p.F_CrtYd else .1));f.Add(a)
install('L1','', '0.8uH','XAL5030-801MEC',{'1':'SW_1V0','2':'FPGA_1V0'},(12,-5.5),custom=f)
# Keep the existing 1.8 V LDO architecture; make room for bulk core capacitors.
for ref,pos in [('U4',(3,5)),('C10',(3,9)),('C20',(3,-.5)),('R11',(17,9.5))]:b.FindFootprintByReference(ref).SetPosition(v(*pos))
# 0.799 V reference, 25.0k/100k -> 0.99875 V nominal.
by['R1'].update(value='25.0k',mpn='RC0402FR-0725KL');b.FindFootprintByReference('R1').SetValue('25.0k')
# Compensator: 9.09k, 100n series zero, 470p high pole, ~5 kHz crossover.
for ref,val,mpn,pins,pos in [
 ('R18','9.09k','RC0402FR-079K09L',{'1':'CORE_COMP','2':'CORE_ZERO'},(5,-2.5)),
 ('R19','402k','RC0402FR-07402KL',{'1':'CORE_RT','2':'GND'},(6.5,-.5)),
 ('C86','100n','CL05B104KO5NNNC',{'1':'CORE_ZERO','2':'GND'},(5,-.8)),
 ('C87','470p','CL05C471JB5NNNC',{'1':'CORE_COMP','2':'GND'},(3.5,-2.5)),
 ('C88','100n','CL05B104KO5NNNC',{'1':'CORE_BOOT','2':'SW_1V0'},(8.5,-7)),
 ('C89','10n','CL05B103KO5NNNC',{'1':'CORE_SS','2':'GND'},(8.5,-2.5))]:
 install(ref,('Resistor_SMD:R_0402_1005Metric' if ref.startswith('R') else 'Capacitor_SMD:C_0402_1005Metric'),val,mpn,pins,pos,side='B' if ref!='C88' else 'F')
# Two 680uF polymer capacitors cover both the 680uF VCCINT and 100uF VCCBRAM bulk requirement.
for ref,pos in [('C84',(12,0)),('C85',(12,6))]:
 f=p.FOOTPRINT(b)
 for num,x in [('1',-3.05),('2',3.05)]:
  a=p.PAD(f);a.SetNumber(num);a.SetAttribute(p.PAD_ATTRIB_SMD);a.SetShape(p.PAD_SHAPE_ROUNDRECT);a.SetRoundRectRadiusRatio(.1);a.SetPosition(v(x,0));a.SetSize(v(2.1,2.8));a.SetLayerSet(ls(p.F_Cu,p.F_Mask,p.F_Paste));f.Add(a)
 for layer,size in [(p.F_Fab,(7.3,4.3)),(p.F_CrtYd,(8.7,5.1))]:
  s=p.PCB_SHAPE(f);s.SetShape(p.SHAPE_T_RECT);s.SetStart(v(-size[0]/2,-size[1]/2));s.SetEnd(v(size[0]/2,size[1]/2));s.SetLayer(layer);s.SetWidth(mm(.05 if layer==p.F_CrtYd else .1));f.Add(s)
 install(ref,'','680u','2R5TPF680M6L',{'1':'FPGA_1V0','2':'GND'},pos,custom=f)
# Revalue only FPGA bypass capacitors, retaining dedicated 100n memory/ADC/input bypass.
counts={};selection={}
for rail,needed in [('FPGA_1V0',17),('FPGA_1V8',5),('FPGA_3V3',20),('HR_1V8',4)]:
 caps=[c for c in parts if c['ref'].startswith('C') and c['value']=='100n' and c['pins'].get('1')==rail and c['ref'] not in ['C6','C20','C53','C54','C55','C57','C86','C88']]
 if rail=='HR_1V8':caps=[c for c in caps if c['ref'] in ['C74','C75','C76','C77']]
 for c in caps[:needed]:c.update(value='470n',mpn='CL05A474KP5NNNC',lcsc='C47339');b.FindFootprintByReference(c['ref']).SetValue('470n')
 counts[rail]=max(0,needed-len(caps[:needed]));selection[rail]=[c['ref'] for c in caps[:needed]]
# Place new medium/high-frequency bypass under the FPGA near corresponding supply balls.
def bbox(f):
 q=f.GetBoundingBox(False,False);return [p.ToMM(q.GetLeft()),p.ToMM(q.GetTop()),p.ToMM(q.GetRight()),p.ToMM(q.GetBottom())]
def clash(a,z,g=.12):return a[0]<z[2]+g and a[2]>z[0]-g and a[1]<z[3]+g and a[3]>z[1]-g
occ=[bbox(f) for f in b.GetFootprints() if f.IsFlipped()]
for t in b.GetTracks():
 if isinstance(t,p.PCB_VIA):
  x,y=p.ToMM(t.GetPosition().x),p.ToMM(t.GetPosition().y);occ.append([x-.23,y-.23,x+.23,y+.23])
occ.extend(bbox(b.FindFootprintByReference(ref)) for ref in ['J2','J3'])
new_index=90
for rail,n,val,mpn in [(rail,n,'4.7u','CL10A475KO8NNNC') for rail,n in [('FPGA_1V0',12),('FPGA_1V8',3),('FPGA_3V3',10),('HR_1V8',2)]]+[(rail,n,'470n','CL05A474KP5NNNC') for rail,n in counts.items() if n]:
 targets=[a for a in b.FindFootprintByReference('U1').Pads() if a.GetNetname()==rail]
 for i in range(n):
  ref='C'+str(new_index);new_index+=1;fp='Capacitor_SMD:'+('C_0603_1608Metric' if val=='4.7u' else 'C_0402_1005Metric');f=install(ref,fp,val,mpn,{'1':rail,'2':'GND'},(35,12),side='B',section='decoupling')
  ox,oy=(p.ToMM(targets[i%len(targets)].GetPosition().x),p.ToMM(targets[i%len(targets)].GetPosition().y))
  for dx,dy in sorted([(j*.25,k*.25) for j in range(-80,81) for k in range(-80,81)],key=lambda q:q[0]**2+q[1]**2):
   f.SetPosition(v(ox+dx,oy+dy));bb=bbox(f)
   if bb[0]<-4.5 or bb[2]>40.5 or bb[1]<-8.5 or bb[3]>37.5:continue
   if not any(clash(bb,o) for o in occ):occ.append(bb);break
  else:raise RuntimeError('No location '+ref)
# 47uF bulk: VCCAUX; bank 0; two shared groups of 3.3V banks; memory bank 13.
for rail,pos in [('FPGA_1V8',(3,7)),('FPGA_3V3',(24,0)),('FPGA_3V3',(24,6)),('FPGA_3V3',(24,9.5)),('HR_1V8',(38.5,18.8))]:
 ref='C'+str(new_index);new_index+=1;install(ref,'Capacitor_SMD:C_0805_2012Metric','47u','CL21A476MQYNNNE',{'1':rail,'2':'GND'},pos,section='decoupling')
# Thermal vias are bottom-tented; follow TI's 0.58-mm grid, not via-in-pad signal escapes.
for x,y in [(-.58,-.58),(-.58,.58),(.58,-.58),(.58,.58),(0,0)]:
 a=p.PCB_VIA(b);a.SetPosition(v(6+x,-5.7+y));a.SetWidth(mm(.45));a.SetDrill(mm(.2));a.SetLayerPair(p.F_Cu,p.B_Cu);a.SetNetCode(b.FindNet('GND').GetNetCode());b.Add(a)
# Export native pad metadata and freeze every changed library footprint.
for f in b.GetFootprints():
 ref=f.GetReference()
 if ref in by:
  c=by[ref];c.update(xy=[p.ToMM(f.GetPosition().x),p.ToMM(f.GetPosition().y)],side='B' if f.IsFlipped() else 'F',angle=f.GetOrientationDegrees());f.SetField('MPN',c['mpn']);f.GetField('MPN').SetVisible(False)
 p.PCB_IO_MGR.FindPlugin(p.PCB_IO_MGR.KICAD_SEXP).FootprintSave(str(R/'library/Card.pretty'),f)
(R/'source/components.json').write_text(json.dumps(parts,indent=2)+'\n');(R/'review/power-bypass-selection.json').write_text(json.dumps(dict(existing_revalued=selection,new_deficit=counts,parts=len(parts)),indent=2)+'\n')
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b)
print('Power ECO applied;',len(parts),'components')
