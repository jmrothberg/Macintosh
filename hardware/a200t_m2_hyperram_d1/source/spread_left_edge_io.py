"""Direct left-edge 3.3 V bank-16 exits for the last seven congested host nets."""
from pathlib import Path
import pcbnew as p,json,csv,shutil
R=Path(__file__).resolve().parents[1];b=p.LoadBoard(str(R/'review/bank35-trial.kicad_pcb'));u=b.FindFootprintByReference('U1');pads={a.GetNumber():a for a in u.Pads()};mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
parts=json.loads((R/'source/components.json').read_text());c=next(c for c in parts if c['ref']=='U1');plan=json.loads((R/'source/io_plan.json').read_text());db={a['ball']:a for a in csv.DictReader((R/'evidence/vivado-package-pins.csv').open())}
names=['GPIO_OUT3','AUD_PWM','STAT1','UART_RX','UART_TX','SD_SCK'];balls=['A13','A14','A15','A16','A18','A19'];host={a.GetNetname() for a in b.FindFootprintByReference('J1').Pads() if a.GetNetname() and not a.GetNetname().startswith('unconnected-')};removed=[];changes=[];reopened=set()
for net in names:
 for t in list(b.GetTracks()):
  if t.GetNetname()==net and min(t.GetStart().y,t.GetEnd().y)<mm(38.499):b.Remove(t);removed.append(t)
for net,ball in zip(names,balls):
 oldball=next(k for k,n in plan['assignments'].items() if n==net);assert c['pins'][ball] is None and db[ball]['bank']=='16' and db[ball]['pin_function'].startswith('IO_')
 a=pads[ball];ni=b.FindNet(net);x,y=[p.ToMM(z) for z in a.GetPosition()];c['pins'][oldball]=None;c['pins'][ball]=net;del plan['assignments'][oldball];plan['assignments'][ball]=net;pads[oldball].SetNetCode(0);a.SetNet(ni)
 chosen=None
 for vx,dy in [(xx,yy) for xx in [-.25,-.5,-.75,-1,-1.5,-2,-2.5,-3,-3.5,-4] for yy in [0,-.1,.1,-.2,.2,-.3,.3,-.4,.4,-.5,.5,-.6,.6,-.7,.7,-.8,.8]]:
  end=v(vx,y+dy);line=p.SHAPE_SEGMENT(a.GetPosition(),end,mm(.1));via=p.SHAPE_SEGMENT(end,end,mm(.45));hole=p.SHAPE_SEGMENT(end,end,mm(.2));bad=False;colliders=[]
  for f in b.GetFootprints():
   for pad in f.Pads():
    if pad.GetNetname()==net:continue
    layer=0 if pad.IsOnLayer(0) else 2 if pad.IsOnLayer(2) else None
    if layer is None:continue
    shape=pad.GetEffectiveShape(layer)
    if via.Collide(shape,mm(.105)) or hole.Collide(shape,mm(.255)) or pad.IsOnLayer(0) and line.Collide(shape,mm(.105)):bad=True;break
   if bad:break
  if bad:continue
  for t in b.GetTracks():
   if t.GetNetname()==net:continue
   shape=t.GetEffectiveShape();clash=via.Collide(shape,mm(.105)) or hole.Collide(shape,mm(.255)) or (isinstance(t,p.PCB_VIA) or t.GetLayer()==0) and line.Collide(shape,mm(.105))
   if clash:
    if t.GetNetname() in host and t.GetNetname()!='GND' and not t.IsLocked():colliders.append(t)
    else:bad=True;break
  if not bad:chosen=(end,colliders);break
 assert chosen,(net,ball,'no clean left-side escape')
 end,colliders=chosen
 for t in colliders:b.Remove(t);removed.append(t);reopened.add(t.GetNetname())
 t=p.PCB_TRACK(b);t.SetStart(a.GetPosition());t.SetEnd(end);t.SetLayer(0);t.SetWidth(mm(.1));t.SetNet(ni);t.SetLocked(True);b.Add(t)
 via=p.PCB_VIA(b);via.SetPosition(end);via.SetWidth(mm(.45));via.SetDrill(mm(.2));via.SetLayerPair(0,2);via.SetViaType(p.VIATYPE_THROUGH);via.SetNet(ni);via.SetIsFree(True);via.SetLocked(True);b.Add(via)
 changes.append(dict(net=net,old_ball=oldball,new_ball=ball,bank=16,escape_via_mm=[p.ToMM(z) for z in end]))
(R/'source/components.json').write_text(json.dumps(parts,indent=2)+'\n');(R/'source/io_plan.json').write_text(json.dumps(plan,indent=2)+'\n');(R/'review/host-bank16-routing-eco.json').write_text(json.dumps(dict(reason='Use spare powered 3.3 V bank-16 outer-edge pins and direct left-wing escapes; connector and memory pinouts unchanged.',changes=changes,reopened_nets=sorted(reopened)),indent=2)+'\n')
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(R/'review/edge-io-trial.kicad_pcb'),b);shutil.copy2(R/'jmr_a200t_hyperram_d1.kicad_pro',R/'review/edge-io-trial.kicad_pro');print('Created seven direct bank-16 exits; reopened neighbors:',sorted(reopened),flush=True)
import os;os._exit(0)
