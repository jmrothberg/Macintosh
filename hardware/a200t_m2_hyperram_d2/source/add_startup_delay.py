from pathlib import Path
import pcbnew as p,json
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d2.kicad_pcb';b=p.LoadBoard(str(path));parts=json.loads((R/'source/components.json').read_text());by={c['ref']:c for c in parts};assert 'R20' not in by
mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));b.Add(p.NETINFO_ITEM(b,'CORE_PG_DELAY'))
for ref,fp,val,mpn,pins,pos,side in [('R20','Resistor_SMD:R_0402_1005Metric','1k','RC0402FR-071KL',{'1':'PROGRAM_B','2':'CORE_PG_DELAY'},(-3.1,15.8),'F'),('C126','Capacitor_SMD:C_0603_1608Metric','10u','CL10A106KP8NNNC',{'1':'CORE_PG_DELAY','2':'GND'},(-2.5,8.5),'B')]:
 lib,name=fp.split(':');f=p.FootprintLoad('/usr/share/kicad/footprints/'+lib+'.pretty',name);f.SetReference(ref);f.SetValue(val);f.SetFPID(p.LIB_ID('Card',ref+'_D1'));f.SetPosition(v(*pos));b.Add(f)
 if side=='B':f.Flip(f.GetPosition(),False)
 for a in f.Pads():a.SetNet(b.FindNet(pins[a.GetNumber()]))
 f.Reference().SetLayer(p.B_Fab if side=='B' else p.F_Fab);f.Reference().SetTextSize(v(.6,.6));f.Value().SetVisible(False)
 parts.append(dict(ref=ref,value=val,mpn=mpn,lcsc='',pins=pins,names={},types={},section='configuration',footprint='Card:'+ref+'_D1',xy=pos,side=side,angle=f.GetOrientationDegrees()))
# Slightly raised legal core setpoint accommodates normal distribution drop.
by['R1'].update(value='26.1k',mpn='RC0402FR-0726K1L');b.FindFootprintByReference('R1').SetValue('26.1k')
# Gold connector contacts must never appear in the assembly paste stencil.
for a in b.FindFootprintByReference('J1').Pads():
 layers=a.GetLayerSet();layers.RemoveLayer(p.F_Paste);layers.RemoveLayer(p.B_Paste);a.SetLayerSet(layers)
(R/'source/components.json').write_text(json.dumps(parts,indent=2)+'\n');b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b)
