"""Merge only verified memory-track changes from the coordinated isolated review.
Preserves every live footprint, via, rule, mask feature and non-memory track.
"""
from pathlib import Path
import pcbnew as p,json,collections,shutil,hashlib
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d2.kicad_pcb';trial=Path('/tmp/a200t-independent-release-review/jmr_a200t_hyperram_d2.kicad_pcb');delta_path=trial.parent/'routing-only-delta.json';delta=json.loads(delta_path.read_text());b=p.LoadBoard(str(path));m=p.LoadBoard(str(trial));names={a['net'] for a in delta['added']};assert names=={'HR_RWDS','HR_DQ0','HR_DQ2','HR_DQ3','HR_DQ5','HR_DQ6','HR_DQ7'}
def geometry(t):
 return (t.GetNetname(),t.GetLayer(),t.GetWidth(p.F_Cu) if isinstance(t,p.PCB_VIA) else t.GetWidth(),t.GetDrill() if isinstance(t,p.PCB_VIA) else 0,tuple(t.GetStart()),tuple(t.GetEnd()))
assert collections.Counter(geometry(t) for t in b.GetTracks() if isinstance(t,p.PCB_VIA))==collections.Counter(geometry(t) for t in m.GetTracks() if isinstance(t,p.PCB_VIA)),'Reviewer changed vias'
for f in b.GetFootprints():
 q=m.FindFootprintByReference(f.GetReference());assert q is not None and f.GetPosition()==q.GetPosition() and f.GetOrientationDegrees()==q.GetOrientationDegrees() and f.GetLayer()==q.GetLayer(),('Reviewer changed placement',f.GetReference())
nonmemory_before=collections.Counter(geometry(t) for t in b.GetTracks() if t.GetNetname() not in names)
for ext in ['.kicad_pcb','.kicad_pro']:shutil.copy2(path.with_suffix(ext),R/('review/before-qualified-memory-merge'+ext))
removed=[];added=[]
for t in list(b.GetTracks()):
 if not isinstance(t,p.PCB_VIA) and t.GetNetname() in names:b.Remove(t);removed.append(t)
for t in m.GetTracks():
 if isinstance(t,p.PCB_VIA) or t.GetNetname() not in names:continue
 n=p.PCB_TRACK(b);n.SetStart(t.GetStart());n.SetEnd(t.GetEnd());n.SetLayer(t.GetLayer());n.SetWidth(t.GetWidth());n.SetNet(b.FindNet(t.GetNetname()));n.SetLocked(True);b.Add(n);added.append(n)
assert nonmemory_before==collections.Counter(geometry(t) for t in b.GetTracks() if t.GetNetname() not in names)
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());pr=path.with_suffix('.kicad_pro').read_bytes();p.SaveBoard(str(path),b);path.with_suffix('.kicad_pro').write_bytes(pr);shutil.copy2(delta_path,R/'review/qualified-memory-routing-delta.json')
(R/'review/qualified-memory-merge.json').write_text(json.dumps(dict(source=str(trial),source_sha256=hashlib.sha256(trial.read_bytes()).hexdigest(),nets=sorted(names),replaced_tracks=len(removed),imported_tracks=len(added),all_vias_unchanged=True,all_placements_unchanged=True,all_other_copper_unchanged=True,note='Replaces the interrupted shared-root RWDS candidate with the independently completed route; preserves the live mask and metadata.'),indent=2)+'\n');print('Merged qualified memory routing:',len(removed),'tracks replaced by',len(added),flush=True)
import os;os._exit(0)
