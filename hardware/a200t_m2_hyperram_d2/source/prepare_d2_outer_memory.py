from pathlib import Path
import pcbnew as p,json
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d2.kicad_pcb';b=p.LoadBoard(str(path))
nets={t.GetNetname() for t in b.GetTracks() if t.GetNetname().startswith('HR_') and t.GetNetname()!='HR_1V8'}
tracks=list(b.GetTracks());pads=[a for f in b.GetFootprints() for a in f.Pads() if a.GetNetname() in nets]
keep=set();ends=set()
for a in pads:
 for t in tracks:
  if isinstance(t,p.PCB_VIA) or t.GetNetCode()!=a.GetNetCode() or t.GetLayer()!=p.F_Cu:continue
  if (t.GetStart()==a.GetPosition() or t.GetEnd()==a.GetPosition()) and t.GetLength()<=p.FromMM(1.1):
   keep.add(t.m_Uuid.AsString());ends.add((t.GetNetname(),tuple(t.GetStart())));ends.add((t.GetNetname(),tuple(t.GetEnd())))
for t in tracks:
 if isinstance(t,p.PCB_VIA) and (t.GetNetname(),tuple(t.GetPosition())) in ends:keep.add(t.m_Uuid.AsString())
# Preserve existing clock pair only while routing other signals; its complete
# source/load topology is rebuilt and audited in a subsequent step.
for t in tracks:
 if t.GetNetname() in ['HR_CK_P','HR_CK_N']:keep.add(t.m_Uuid.AsString())
removed=[]
for t in tracks:
 if t.GetNetname() in nets and t.m_Uuid.AsString() not in keep:b.Remove(t);removed.append(t)
b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(path),b)
(R/'review/d2-change-log.json').write_text(json.dumps({'baseline':'A200T D1 on hold','change':'Replace long memory inner-layer routes with outer controlled-impedance routes','removed_items':len(removed),'rules_relaxed':False},indent=2))
print('Removed',len(removed),'memory tracks/vias; retained pad escapes and all nonmemory copper.')
