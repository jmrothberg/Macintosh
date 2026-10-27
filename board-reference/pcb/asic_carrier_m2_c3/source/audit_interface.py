"""Compare ASIC socket and all external connector pad maps against ordered C2 CAD."""
from pathlib import Path
import pcbnew as p,json,hashlib
R=Path(__file__).resolve().parents[1];base=R.parent/'asic_carrier_m2_c2/jmr_carrier_c2.kicad_pcb';candidate=R/'jmr_carrier_c3.kicad_pcb'
a=p.LoadBoard(str(base));b=p.LoadBoard(str(candidate));af={f.GetReference():f for f in a.GetFootprints()};bf={f.GetReference():f for f in b.GetFootprints()};diff=[]
refs=['U5','H5','J1','J2','J3','J4','J5','J7','J8','J9','J11','SW1','SW2','JP1','JP2','JP3']
def pads(f):return sorted((q.GetNumber(),('' if q.GetNetname().startswith('unconnected-') else q.GetNetname()),q.GetPosition().x,q.GetPosition().y,q.GetSize().x,q.GetSize().y,q.GetDrillSize().x,q.GetDrillSize().y) for q in f.Pads())
for ref in refs:
 if pads(af[ref])!=pads(bf[ref]):diff.append(ref)
assert not diff,diff
baseline_sha=hashlib.sha256(base.read_bytes()).hexdigest();assert baseline_sha=='d5903797d8ef9d72691cdce3a0084fd0b56c49089c2a8ec24a04216c9e86d815'
report={'check':'PASS','NC_normalization':'Empty and KiCad single-pin unconnected-* names are electrically equivalent','compared_refs':refs,'changes_to_pad_map_position_size_drill':diff,'C2_board_sha256':baseline_sha,'C3_board_sha256':hashlib.sha256(candidate.read_bytes()).hexdigest(),'C3_changes_asic_RTL':False}
(R/'review/interface-preservation.json').write_text(json.dumps(report,indent=2)+'\n');print('PASS: ASIC socket, retention, edge connectors, switches and jumpers preserve C2 pad maps and geometry')
