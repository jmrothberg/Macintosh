"""Verify the D4 U2 ECO against frozen D3; record evidence, never modify D3."""
from pathlib import Path
import csv, hashlib, json, pcbnew as p
r=Path(__file__).resolve().parents[1];o=r/'review'
old=p.LoadBoard(str(r.parent/'a100t_m2_plug_d3_3v3_jtag254/jmr_a100t_m2_plug.kicad_pcb'))
b=p.LoadBoard(str(r/'jmr_a100t_m2_plug.kicad_pcb'))
def fps(board):return {f.GetReference():f for f in board.GetFootprints()}
a,c=fps(old),fps(b);assert a.keys()==c.keys()
def nets(fs):return {(ref,x.GetNumber()):x.GetNetname() for ref,f in fs.items() for x in f.Pads()}
x,y=nets(a),nets(c)
changes=[{'ref':k[0],'pad':k[1],'old':x.get(k),'new':y.get(k)} for k in sorted(x.keys()|y.keys()) if x.get(k)!=y.get(k)]
assert changes==[{'ref':'U2','pad':'4','old':'FB_1V0','new':'FPGA_3V3'},{'ref':'U2','pad':'5','old':'FPGA_3V3','new':'FB_1V0'}],changes
assert all(a[k].GetPosition()==c[k].GetPosition() and a[k].GetOrientationDegrees()==c[k].GetOrientationDegrees() for k in a)
def outline(board):return sorted((z.GetShapeStr(),z.GetStart().x,z.GetStart().y,z.GetEnd().x,z.GetEnd().y) for z in board.GetDrawings() if z.GetLayer()==p.Edge_Cuts)
assert outline(old)==outline(b)
assert b.GetCopperLayerCount()==4 and b.GetDesignSettings().GetBoardThickness()==p.FromMM(.8)
for ref in c:
 for u,v in zip(sorted(a[ref].Pads(),key=lambda z:z.GetNumber()),sorted(c[ref].Pads(),key=lambda z:z.GetNumber())):
  assert u.GetNumber()==v.GetNumber() and u.GetPosition()==v.GetPosition() and u.GetSize()==v.GetSize(),ref
bom=list(csv.DictReader((o/'jlc-bom.csv').open()));cpl=list(csv.DictReader((o/'jlc-cpl.csv').open()))
assert len(bom)==len(cpl)==49
assert len({x['Designator'] for x in bom})==49
assert {x['Designator'] for x in bom}=={x['Designator'] for x in cpl}
assert all(x['Rotation']=='180' for x in cpl if x['Designator'] in ('U2','U4'))
for fn in ['full-drc.json','erc.json']:
 d=json.loads((o/fn).read_text());assert not d.get('violations',[]) and all(not sh['violations'] for sh in d.get('sheets',[])),fn
 if fn=='full-drc.json':assert not d['unconnected_items'] and not d['schematic_parity']
pins={ref:[{'pad':z.GetNumber(),'net':z.GetNetname(),'x_mm':p.ToMM(z.GetPosition().x),'y_mm':p.ToMM(z.GetPosition().y)} for z in sorted(c[ref].Pads(),key=lambda z:z.GetNumber())] for ref in ('U2','U4','U5','J2','J3')}
report={'revision':'D4-3V3-U2VIN','date':'2026-10-20','pad_net_changes':changes,'component_positions_and_pad_geometry_unchanged':True,'outline_unchanged':True,'layers':4,'thickness_mm':.8,'assembly_positions':49,'critical_pads':pins,'U2_datasheet':'https://www.ti.com/lit/ds/symlink/tlv62569.pdf','CAD_checks':'DRC/ERC/parity passed; generated passive schematic is not independent electrical validation','supplier_rotations':'U2/U4 180 preserved; actual D4 supplier placement NOT reviewed','pending':['Supplier login, quote and live stock','Both component-side assembly drawings and orientation review','Fabrication stackup / controlled-impedance assessment','Final total approval before payment','Hardware rail/startup and functional tests'],'manufacturing_release':False}
report['sha256']={str(f.relative_to(r)):hashlib.sha256(f.read_bytes()).hexdigest() for f in [r/'jmr_a100t_m2_plug.kicad_pcb',r/'jmr_a100t_m2_plug.kicad_sch',o/'JMR_A100T_D4_3V3_U2VIN_gerbers.zip',o/'jlc-bom.csv',o/'jlc-cpl.csv']}
(o/'u2-eco-audit.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS: only U2 pins 4/5 changed, 49 matched assembly positions, 0.8 mm / four layers. Not manufacturing released.')
