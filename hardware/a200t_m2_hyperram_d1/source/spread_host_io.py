"""Use the larger FPGA's spare 3.3 V bank to give difficult host nets direct exits.
Connector pinout, memory bank, configuration pins, and supply voltages unchanged.
"""
from pathlib import Path
import pcbnew as p,json,shutil,csv
R=Path(__file__).resolve().parents[1];b=p.LoadBoard(str(R/'review/d4-neck-trial.kicad_pcb'));u=b.FindFootprintByReference('U1');pads={a.GetNumber():a for a in u.Pads()};mm=p.FromMM
parts=json.loads((R/'source/components.json').read_text());c=next(c for c in parts if c['ref']=='U1');plan=json.loads((R/'source/io_plan.json').read_text())
names=['VGA_G0','VGA_B0','VGA_HSYNC','VGA_G3','SD_MOSI','VGA_R2','SD_CS_N','STAT0','STAT2','GPIO_OUT4','GPIO_OUT6']
balls=['A1','B1','D1','E1','F1','G1','J1','K1','L1','M1','P1'];db={a['ball']:a for a in csv.DictReader((R/'evidence/vivado-package-pins.csv').open())}
host={a.GetNetname() for a in b.FindFootprintByReference('J1').Pads() if a.GetNetname() and not a.GetNetname().startswith('unconnected-')};removed=[];old=list(b.GetTracks())
for t in old:
 if t.GetNetname() in host and t.GetNetname()!='GND' and not t.IsLocked():b.Remove(t);removed.append(t)
changes=[]
for net,ball in zip(names,balls):
 oldball=next(k for k,n in plan['assignments'].items() if n==net)
 assert c['pins'][ball] is None and db[ball]['bank']=='35' and db[ball]['pin_function'].startswith('IO_')
 # Only old FPGA escape copper is removed; retain the D4 connector exit.
 for t in list(b.GetTracks()):
  if t.GetNetname()==net and max(t.GetStart().y,t.GetEnd().y)<mm(38.499):b.Remove(t);removed.append(t)
 c['pins'][oldball]=None;c['pins'][ball]=net;del plan['assignments'][oldball];plan['assignments'][ball]=net
 pads[oldball].SetNetCode(0);a=pads[ball];a.SetNet(b.FindNet(net));start=a.GetPosition();end=p.VECTOR2I(start.x,mm(37.4))
 t=p.PCB_TRACK(b);t.SetStart(start);t.SetEnd(end);t.SetLayer(0);t.SetWidth(mm(.1));t.SetNet(a.GetNet());t.SetLocked(True);b.Add(t)
 via=p.PCB_VIA(b);via.SetPosition(end);via.SetWidth(mm(.45));via.SetDrill(mm(.2));via.SetLayerPair(0,2);via.SetViaType(p.VIATYPE_THROUGH);via.SetNet(a.GetNet());via.SetIsFree(True);via.SetLocked(True);b.Add(via)
 changes.append(dict(net=net,old_ball=oldball,new_ball=ball,bank=35,source_mm=[p.ToMM(start.x),p.ToMM(start.y)],escape_via_mm=[p.ToMM(end.x),p.ToMM(end.y)]))
(R/'source/components.json').write_text(json.dumps(parts,indent=2)+'\n');(R/'source/io_plan.json').write_text(json.dumps(plan,indent=2)+'\n');(R/'review/host-bank35-routing-eco.json').write_text(json.dumps(dict(reason='Direct south-edge exits avoid dense bank-34 escape congestion; all bank-35 VCCO pins already powered at 3.3 V.',connector_pinout_changed=False,changes=changes),indent=2)+'\n')
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(R/'review/bank35-trial.kicad_pcb'),b);shutil.copy2(R/'jmr_a200t_hyperram_d1.kicad_pro',R/'review/bank35-trial.kicad_pro');print('Mapped eleven host signals to direct bank-35 exits',flush=True)
import os;os._exit(0)
