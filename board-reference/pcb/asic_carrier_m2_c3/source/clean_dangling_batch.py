"""Remove disconnected routing stubs in batches; reject any loss of connectivity."""
from pathlib import Path
import sys,json,subprocess,pcbnew as p
path=Path(sys.argv[1]);out=path.parent/'review/cleanup-drc.json';pro=path.with_suffix('.kicad_pro');pr=pro.read_bytes();alive=[]
def drc():
 subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(out),str(path)],check=True,stdout=subprocess.DEVNULL)
 return json.loads(out.read_text())
for iteration in range(40):
 before=drc();uids={i['items'][0]['uuid'] for i in before['violations'] if i['type'] in ['track_dangling','via_dangling']}
 if not uids:break
 backup=path.read_bytes();b=p.LoadBoard(str(path));keep=[t for t in b.GetTracks() if t.m_Uuid.AsString() in uids]
 for t in keep:b.Remove(t)
 alive.extend([b,*keep]);p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(path),b);pro.write_bytes(pr);after=drc()
 if len(after['unconnected_items'])>len(before['unconnected_items']):path.write_bytes(backup);raise SystemExit('Batch rejected: would remove useful connectivity')
 print('Removed',len(keep),'stubs;',len(after['violations']),'violations;',len(after['unconnected_items']),'unconnected',flush=True)
else:raise SystemExit('Cleanup needs more passes')
