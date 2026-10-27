from pathlib import Path
import sys,json,subprocess
import pcbnew as p
path=Path(sys.argv[1]);report=path.parent/'cleanup-drc.json';pro=path.with_suffix('.kicad_pro');pr=pro.read_bytes()
def drc():
 subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(report),str(path)],check=True,stdout=subprocess.DEVNULL)
 return json.loads(report.read_text())
rejected=set();alive=[]
for _ in range(20):
 d=drc();items=[i for i in d['violations'] if i['type'] in ['track_dangling','via_dangling'] and i['items'][0]['uuid'] not in rejected]
 if not items:break
 uid=items[0]['items'][0]['uuid'];backup=path.read_bytes();b=p.LoadBoard(str(path));t={q.m_Uuid.AsString():q for q in b.GetTracks()}[uid];b.Remove(t);alive.extend([b,t]);b.BuildConnectivity();p.ZONE_FILLER(b).Fill(b.Zones());p.SaveBoard(str(path),b);pro.write_bytes(pr);after=drc()
 if len(after['unconnected_items'])>len(d['unconnected_items']):path.write_bytes(backup);rejected.add(uid);print('Keep/trim',items[0]['items'][0]['description'])
 else:print('Removed',items[0]['items'][0]['description'])
print('Final',len(drc()['violations']),'violations')
