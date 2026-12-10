"""Local layout corrections before native-rule routing closure. No rule changes."""
from pathlib import Path
import pcbnew as p,json,math
R=Path(__file__).resolve().parents[1];N='jmr_a200t_hyperram_d2';mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y))
path=R/(N+'.kicad_pcb');b=p.LoadBoard(str(path));fs={f.GetReference():f for f in b.GetFootprints()};removed=[]
parts=json.loads((R/'source/components.json').read_text());by={c['ref']:c for c in parts}
old=p.LoadBoard(str(R.parents[1]/'board-reference/pcb/a100t_m2_plug_d4_3v3_u2vin/jmr_a100t_m2_plug.kicad_pcb'))
def xy(q):return p.ToMM(q.x),p.ToMM(q.y)
def box(f):
 q=f.GetBoundingBox(False,False);return [p.ToMM(q.GetLeft())-1,p.ToMM(q.GetTop())-1,p.ToMM(q.GetRight())+1,p.ToMM(q.GetBottom())+1]
boxes=[box(fs[x]) for x in ['R1','R2','U5','C51']]
for ref in ['R1','R2']:
 f0=old.FindFootprintByReference(ref);x,y=xy(f0.GetPosition());fs[ref].SetPosition(v(x,y-9))
if fs['U5'].IsFlipped():fs['U5'].Flip(fs['U5'].GetPosition(),False)
fs['C51'].SetPosition(v(37,15.5))
for ref in ['R1','R2','U5','C51']:boxes.append(box(fs[ref]))
for t in list(b.GetTracks()):
 a,z=xy(t.GetStart()),xy(t.GetEnd())
 hit=any(max(a[0],z[0])>=q[0] and min(a[0],z[0])<=q[2] and max(a[1],z[1])>=q[1] and min(a[1],z[1])<=q[3] for q in boxes)
 if hit or t.GetNetname() in ['FB_1V0','FCS_B','DIN','MOSI','CCLK']:
  b.Remove(t);removed.append(t)
# Native hole-to-copper rule is stricter than the router's initial clearance.
report=json.loads((R/'review/routed-drc.json').read_text());bad=set()
for item in report['violations']:
 if item['type']=='hole_clearance':
  bad.update(a['uuid'] for a in item['items'] if a['description'].startswith('Track'))
for t in list(b.GetTracks()):
 if t.m_Uuid.AsString() in bad and not t.IsLocked():b.Remove(t);removed.append(t)
# Reuse D4's complete, checked feedback loop in its translated power section.
for t0 in old.GetTracks():
 if t0.GetNetname()!='FB_1V0' or isinstance(t0,p.PCB_VIA):continue
 t=p.PCB_TRACK(b);t.SetStart(t0.GetStart()+v(0,-9));t.SetEnd(t0.GetEnd()+v(0,-9));t.SetWidth(t0.GetWidth());t.SetLayer(t0.GetLayer());t.SetNet(b.FindNet('FB_1V0'));t.SetLocked(True);b.Add(t)
# New documented 2-pin header uses the same electrical pinout and mating pitch.
by['J2']['mpn']='TSW-102-07-T-S';by['J2']['lcsc']=''
for ref in ['J2','J3']:
 for pad in fs[ref].Pads():pad.SetDrillSize(v(1.02,1.02))
fs['LOGO1'].SetPosition(v(34.5,35))
for txt,x,y,size in [('JMR Enterprise',34.5,37.3,.8),('JMR A200T D1',29,-8.1,.9),('3.3V ONLY',7,-8.1,.8),('1 3V3',-1.8,-6.8,.7),('2 GND',-1.8,-4.26,.7),('64 MiB HyperRAM',33,19,.8)]:
 t=p.PCB_TEXT(b);t.SetText(txt);t.SetPosition(v(x,y));t.SetTextSize(v(size,size));t.SetTextThickness(mm(.12));t.SetLayer(p.F_SilkS);b.Add(t)
for i,label in enumerate(['1 3V3','2 GND','3 TCK','4 TMS','5 TDI','6 TDO']):
 t=p.PCB_TEXT(b);t.SetText(label);t.SetPosition(v(24,-7+i*2.54));t.SetTextSize(v(.7,.7));t.SetTextThickness(mm(.11));t.SetLayer(p.F_SilkS);b.Add(t)
for ref,c in by.items():
 f=fs[ref];c.update(xy=xy(f.GetPosition()),angle=f.GetOrientationDegrees(),side='B' if f.IsFlipped() else 'F');f.SetField('MPN',c['mpn']);f.GetField('MPN').SetVisible(False)
(R/'source/components.json').write_text(json.dumps(parts,indent=2)+'\n')
b.BuildConnectivity();filler=p.ZONE_FILLER(b);filler.Fill(b.Zones());p.SaveBoard(str(path),b)
print('Refined feedback placement, top-side flash, memory bypass, and header drill fit; removed',len(removed),'route objects for correction')
