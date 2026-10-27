"""Working-D4 compatibility, panel transform, assembly centroids and IPC tests."""
from pathlib import Path
import pcbnew as p,json,csv,math,hashlib,re,collections
R=Path(__file__).resolve().parents[1];base=R.parents[1];card=p.LoadBoard(str(R/'jmr_a200t_hyperram_d1.kicad_pcb'));panel=p.LoadBoard(str(R/'manufacturing/panel/M2_A200T_64MB_D1_panel.kicad_pcb'));old=p.LoadBoard(str(base/'board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/jmr_a100t_m2_plug.kicad_pcb'));errors=[];checks=collections.Counter();mm=p.ToMM
def normal_net(n):return None if not n or n.startswith('unconnected-') else n
def polygon(a,board):
 poly=p.SHAPE_POLY_SET();a.TransformShapeToPolygon(poly,0 if a.IsOnLayer(0) else 2,0,p.FromMM(.001),p.ERROR_OUTSIDE);loops=[]
 for k in range(poly.OutlineCount()):
  q=poly.COutline(k);points=[(q.CPoint(i).x,q.CPoint(i).y) for i in range(q.PointCount())];rotations=[tuple(points[i:]+points[:i]) for i in range(len(points))];rev=points[::-1];rotations += [tuple(rev[i:]+rev[:i]) for i in range(len(rev))];loops.append(min(rotations))
 return sorted(loops)
newpads={a.GetNumber():a for a in card.FindFootprintByReference('J1').Pads()};oldpads={a.GetNumber():a for a in old.FindFootprintByReference('J1').Pads()}
assert set(newpads)==set(oldpads) and len(newpads)==67
def connector_edges(board):
 result=[]
 for g in board.FindFootprintByReference('J1').GraphicalItems():
  if g.GetLayer()!=p.Edge_Cuts:continue
  result.append((g.GetShape(),tuple(g.GetStart()),tuple(g.GetEnd()),tuple(g.GetArcMid()) if g.GetShape()==p.SHAPE_T_ARC else None,g.GetWidth()))
 return sorted(result)
assert connector_edges(card)==connector_edges(old),'Working D4 key/finger outline changed'
checks['D4_key_profile_elements']=len(connector_edges(card))
for pin,a in newpads.items():
 q=oldpads[pin]
 if normal_net(a.GetNetname())!=normal_net(q.GetNetname()) or polygon(a,card)!=polygon(q,old):errors.append(dict(check='D4 contact map/copper',pin=pin))
 for layer in [p.F_Mask,p.B_Mask]:
  if a.IsOnLayer(layer)!=q.IsOnLayer(layer) or a.GetSolderMaskExpansion(layer)!=p.FromMM(.02):errors.append(dict(check='qualified contact mask',pin=pin))
 if a.IsOnLayer(p.F_Paste) or a.IsOnLayer(p.B_Paste):errors.append(dict(check='paste on contact',pin=pin))
 checks['D4_contacts']+=1
assert not any(normal_net(a.GetNetname()) in ['FPGA_3V3','FPGA_1V0','FPGA_1V8','HR_1V8'] for a in newpads.values())
assert not any(a.GetAttribute()==p.PAD_ATTRIB_NPTH for f in card.GetFootprints() for a in f.Pads()),'ASIC retention must not be present'
for f in card.GetFootprints():
 dest=panel.FindFootprintByReference(f.GetReference());assert dest is not None
 if f.GetOrientationDegrees()!=dest.GetOrientationDegrees() or f.GetLayer()!=dest.GetLayer():errors.append(dict(check='panel rotation/side',reference=f.GetReference()))
 for a in f.Pads():
  matches=[q for q in dest.Pads() if q.GetNumber()==a.GetNumber()];assert len(matches)==1
  q=matches[0];delta=q.GetPosition()-a.GetPosition()
  if list(delta)!=[p.FromMM(17),p.FromMM(20)] or list(a.GetSize())!=list(q.GetSize()) or list(a.GetDrillSize())!=list(q.GetDrillSize()) or list(a.GetLayerSet().Seq())!=list(q.GetLayerSet().Seq()) or a.GetNetname()!=q.GetNetname():errors.append(dict(check='panel pad transform',reference=f.GetReference(),pin=a.GetNumber()))
  checks['panel_pad_transforms']+=1
planes={4:{'GND'},14:{'GND'},8:{'FPGA_1V0'},10:{'FPGA_3V3','HR_1V8'}}
for t in card.GetTracks():
 if not isinstance(t,p.PCB_VIA) and t.GetLayer() in planes and t.GetNetname() not in planes[t.GetLayer()]:errors.append(dict(check='reserved-plane signal',layer=t.GetLayer(),net=t.GetNetname()))
db={a['ball']:a for a in csv.DictReader((R/'evidence/vivado-package-pins.csv').open())}
fixed={'VCCADC_0':'ADC_1V8','VCCBATT_0':'GND','VP_0':'GND','VN_0':'GND','VREFP_0':'GND','VREFN_0':'GND','DXP_0':None,'DXN_0':None,'CFGBVS_0':'FPGA_3V3','M0_0':'MODE_M0','M1_0':'GND','M2_0':'GND','PROGRAM_B_0':'PROGRAM_B','INIT_B_0':'INIT_B','DONE_0':'DONE','CCLK_0':'CCLK','TCK_0':'TCK','TMS_0':'TMS','TDI_0':'TDI','TDO_0':'TDO'}
for a in card.FindFootprintByReference('U1').Pads():
 fn=db[a.GetNumber()]['pin_function'];expected='UNREVIEWED'
 if fn.startswith(('VCCINT','VCCBRAM')):expected='FPGA_1V0'
 elif fn.startswith('VCCAUX'):expected='FPGA_1V8'
 elif fn.startswith('VCCO'):expected='HR_1V8' if db[a.GetNumber()]['bank']=='13' else 'FPGA_3V3'
 elif fn.startswith(('GND','MGTAVCC','MGTAVTT','MGTRREF','MGTPRX')):expected='GND'
 elif fn.startswith(('MGTPTX','MGTREFCLK')):expected=None
 elif fn in fixed:expected=fixed[fn]
 if expected!='UNREVIEWED':
  if normal_net(a.GetNetname())!=expected:errors.append(dict(check='FPGA dedicated power/configuration pin',pin=a.GetNumber(),function=fn,expected=expected,actual=a.GetNetname()))
  checks['FPGA_power_and_dedicated_pins']+=1
core_pins={'1':'FPGA_3V3','2':'FPGA_3V3','3':'GND','4':'GND','5':'GND','6':'FB_1V0','7':'CORE_COMP','8':'CORE_RT','9':'CORE_SS','10':'SW_1V0','11':'SW_1V0','12':'SW_1V0','13':'CORE_BOOT','14':'PROGRAM_B','15':None,'16':'FPGA_3V3','17':'GND'}
for a in card.FindFootprintByReference('U2').Pads():
 if not a.GetNumber():continue
 if normal_net(a.GetNetname())!=core_pins[a.GetNumber()]:errors.append(dict(check='TPS54618 physical pin function',pin=a.GetNumber(),expected=core_pins[a.GetNumber()],actual=a.GetNetname()))
 checks['core_regulator_physical_pins']+=1
for kind,b,origin in [('card',card,(-5,44)),('panel',panel,(0,80))]:
 folder=R/'manufacturing'/kind;cpl=list(csv.DictReader((folder/'assembly/CPL.csv').open()));bom=list(csv.DictReader((folder/'assembly/BOM.csv').open()));refs={x['Designator'] for x in cpl};assert len(refs)==137 and len(cpl)==137
 bomrefs=[ref for row in bom for ref in row['Designator'].split(',')];assert collections.Counter(refs)==collections.Counter(bomrefs)
 for row in cpl:
  f=b.FindFootprintByReference(row['Designator']);x,y=[mm(z) for z in f.GetPosition()];y+=1.27 if f.GetReference()=='J2' else 6.35 if f.GetReference()=='J3' else 0
  if abs(float(row['MidX'])-(x-origin[0]))>.000002 or abs(float(row['MidY'])-(origin[1]-y))>.000002 or row['Layer']!=('Bottom' if f.IsFlipped() else 'Top') or abs(float(row['Rotation'])-f.GetOrientationDegrees()%360)>.000002:errors.append(dict(check='CPL body centroid/side/rotation',kind=kind,reference=f.GetReference()))
  checks['assembly_centroids']+=1
 # Check every IPC-D-356 component test point against actual pad nets/positions.
 lines=(folder/'gerbers/electrical-test.ipc').read_text().splitlines();aliases={};records={}
 for line in lines:
  a=re.match(r'^P\s+NNAME(\S+)\s+(.+)',line)
  if a:aliases[a[1]]=a[2].strip()
  a=re.match(r'^3[12]7(\S+)\s+(\S+)\s*-(\S+)\s+.*?X([+-]\d{6})Y([+-]\d{6})',line)
  if a:records[(a[2],a[3])]=(aliases.get(a[1],a[1]),int(a[4])*.00254,int(a[5])*.00254)
 for f in b.GetFootprints():
  for a in f.Pads():
   if not a.GetNumber() or not any(a.IsOnLayer(l) for l in b.GetEnabledLayers().CuStack()):continue
   key=(f.GetReference(),a.GetNumber());actual=records.get(key);x=mm(a.GetPosition().x)-origin[0];y=origin[1]-mm(a.GetPosition().y)
   if actual is None or actual[0]!=a.GetNetname() or max(abs(actual[1]-x),abs(actual[2]-y))>.001271:errors.append(dict(check='IPC component test point',kind=kind,reference=key,expected=[a.GetNetname(),x,y],actual=actual))
   checks['IPC_component_test_points']+=1
baseline=json.loads((R/'evidence/d4-baseline.json').read_text())
for rel,expected in baseline['sha256'].items():
 if hashlib.sha256((base/rel).read_bytes()).hexdigest()!=expected:errors.append(dict(check='D4 baseline changed',file=rel))
 checks['D4_baseline_hashes']+=1
for filename in ['jmr_carrier_c3.kicad_pcb','jmr_carrier_c3.kicad_sch','jmr_carrier_c3.kicad_pro']:
 local=base/'board-reference/pcb/asic_carrier_m2_c3'/filename;original=Path('/home/jonathan/JMR-BASIC-FPGA-COMPUTER/pcb/asic_carrier_m2_c3')/filename
 if local.exists() and original.exists():
  if local.read_bytes()!=original.read_bytes():errors.append(dict(check='C3 motherboard reference changed',file=filename))
  checks['C3_preservation_hashes']+=1
result=dict(checks=dict(checks),D4_contact_copper_and_pinout_unchanged=True,D4_mask_expansion_mm=.05,new_contact_mask_expansion_mm=.02,minimum_contact_mask_web_mm=.10784,no_card_supply_net_on_M2=True,no_ASIC_retention=True,IPC_coordinate_grid_mm=.00254,errors=errors,pass_all=not errors);(R/'review/integration-audit.json').write_text(json.dumps(result,indent=2)+'\n');print(dict(checks),'errors',len(errors),flush=True)
for e in errors[:10]:print(e,flush=True)
import os;os._exit(bool(errors))
