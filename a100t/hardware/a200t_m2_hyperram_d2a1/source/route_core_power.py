"""Explicit core power loop copper; native DRC verifies each final geometry."""
from pathlib import Path
import pcbnew as p
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d2.kicad_pcb';b=p.LoadBoard(str(path));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
b.FindFootprintByReference('C88').SetOrientationDegrees(-90)
def zone(net,points):
 z=p.ZONE(b);z.SetLayer(p.F_Cu);z.SetNet(b.FindNet(net));z.SetAssignedPriority(5);z.SetLocalClearance(mm(.15));z.SetPadConnection(p.ZONE_CONNECTION_FULL);z.SetMinThickness(mm(.1));o=z.Outline();o.NewOutline()
 for x,y in points:o.Append(mm(x),mm(y))
 b.Add(z)
def track(net,pts,w=.6,layer=p.F_Cu):
 for a,c in zip(pts,pts[1:]):
  t=p.PCB_TRACK(b);t.SetStart(v(*a));t.SetEnd(v(*c));t.SetWidth(mm(w));t.SetLayer(layer);t.SetNet(b.FindNet(net));b.Add(t)
def via(net,pt,dia=.6,drill=.25):
 t=p.PCB_VIA(b);t.SetPosition(v(*pt));t.SetWidth(mm(dia));t.SetDrill(mm(drill));t.SetLayerPair(p.F_Cu,p.B_Cu);t.SetNet(b.FindNet(net));b.Add(t)
zone('SW_1V0',[(7.5,-6.6),(8.1,-6.6),(8.8,-6.2),(11.4,-6.2),(11.4,-5),(7.5,-5)])
zone('FPGA_1V0',[(13.4,-7.9),(14.9,-7.9),(15.8,-6.9),(15.8,-4),(16.9,-4),(16.9,-2.7),(15.8,-2.7),(15.8,7.5),(14.3,7.5),(14.3,-2.8),(13.4,-3.7)])
track('FPGA_1V0',[(14.155,-5.5),(15.8,-4.425),(16.8,-4.425)],.6)
for pt in [(15,-3),(15.7,-3)]:via('FPGA_1V0',pt)
zone('FPGA_3V3',[(4.45,-6.9),(4.45,-8.55),(6.1,-8.55),(6.1,-7),(5,-6.9),(5,-5.6),(4.45,-5.6)])
via('FPGA_3V3',(4.45,-7.1));track('FPGA_3V3',[(2.3,-6.8),(3.5,-7.5),(4.45,-7.1)],.5)
track('FPGA_3V3',[(3.825,-8),(3.825,-7.725),(4.45,-7.1)],.4,p.B_Cu)
via('GND',(6.7,-8));track('GND',[(5.375,-8),(6.7,-8)],.4,p.B_Cu);track('GND',[(6.18,-8.2),(6.7,-8)],.25)
for y in [.5,6.5]:
 for x in [8.6,9.3]:
  pt=(x,y-2.1);via('GND',pt);track('GND',[(8.95,y),pt],.6)
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b)
