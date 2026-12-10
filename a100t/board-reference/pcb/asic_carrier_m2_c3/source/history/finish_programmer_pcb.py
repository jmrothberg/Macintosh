"""One-time C3 incremental update: TDO output-enable and bypass location."""
from pathlib import Path
import pcbnew as p,json,sys
R=Path(__file__).resolve().parents[1];P=R/'jmr_carrier_c2.kicad_pcb'
sys.path.insert(0,str(R.parent/'asic_carrier_rev_c/source'));from build import uid
b=p.LoadBoard(str(P));f={x.GetReference():x for x in b.GetFootprints()};mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));keep=[]
cs={c['ref']:c for c in json.loads((R/'source/selected-parts.json').read_text())}
if 'R109' in f:raise SystemExit('Already applied; do not rerun')
for pad in [f['U31'].FindPadByNumber('1'),*f['C104'].Pads()]:
 for t in b.GetTracks():
  if t.GetNetCode()==pad.GetNetCode() and (pad.HitTest(t.GetStart()) or pad.HitTest(t.GetEnd())):keep.append(t);b.Remove(t)
b.Add(p.NETINFO_ITEM(b,'PROG_TDO_OE_N'));net=b.FindNet('PROG_TDO_OE_N')
f['U31'].FindPadByNumber('1').SetNet(net);f['U4'].FindPadByNumber('21').SetNet(net)
f['C104'].SetPosition(v(*cs['C104']['xy']))
c=cs['R109'];fp=c['footprint'].split(':')[1];r=p.FootprintLoad(str(R/'library/JMR.pretty'),fp);r.SetReference(c['ref']);r.SetValue(c['value']);r.SetFPID(p.LIB_ID('JMR',fp));r.SetPosition(v(*c['xy']));r.Reference().SetLayer(p.F_Fab);r.Value().SetVisible(False)
path=p.KIID_PATH()
for u in ['ec3c26b4-233a-55f7-a91e-b310f3cd887c',uid('14_usb_programmer_2'),uid('R109')]:path.push_back(p.KIID(u))
r.SetPath(path)
for pad in r.Pads():pad.SetNet(b.FindNet(c['pins'][pad.GetNumber()]))
b.Add(r);b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(P),b)
