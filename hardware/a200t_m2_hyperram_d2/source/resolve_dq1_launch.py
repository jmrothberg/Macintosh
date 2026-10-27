from pathlib import Path
import pcbnew as p,json,subprocess,os
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d2.kicad_pcb';b=p.LoadBoard(str(path));held=[]
for t in list(b.GetTracks()):
 if t.GetNetname()=='HR_DQ0' and not isinstance(t,p.PCB_VIA) and t.GetLayer()!=p.F_Cu:b.Remove(t);held.append(t)
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(path),b)
def report():
 out=R/'review/dq1-resolution-drc.json';subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(out),str(path)],stdout=subprocess.DEVNULL,check=True);j=json.loads(out.read_text());assert not [x for x in j['violations'] if x['severity']=='error'];return j
report()
pad=next(a for a in b.FindFootprintByReference('U1').Pads() if a.GetNetname()=='HR_DQ1');src=next(t for t in b.GetTracks() if isinstance(t,p.PCB_VIA) and t.GetNetname()=='HR_DQ1' and abs(p.ToMM(t.GetPosition().x)-25.8)<.01);extid=next(a['via_uuid'] for a in json.loads((R/'review/memory-breakouts.json').read_text()) if a['net']=='HR_DQ1');ext=next(t for t in b.GetTracks() if t.m_Uuid.AsString()==extid)
def desc(q):return dict(description=('Pad AB13 [HR_DQ1] of U1 on F.Cu' if isinstance(q,p.PAD) else 'Via [HR_DQ1] on F.Cu - B.Cu'),pos={'x':p.ToMM(q.GetPosition().x),'y':p.ToMM(q.GetPosition().y)},uuid=q.m_Uuid.AsString())
for name,aa,cc,layers,width in [('front',pad,src,['0'],'.1072'),('inner',src,ext,['12','6'],'.1')]:
 pair=R/('review/dq1-'+name+'-pair.json');pair.write_text(json.dumps({'items':[desc(aa),desc(cc)]},indent=2)+'\n')
 for layer in layers:
  env=dict(os.environ,JMR_COMPONENT_ANCHORS='1',JMR_ROUTING_LAYERS=layer,JMR_FORCE_PAIR_JSON=str(pair),JMR_ACCEPT_LIMIT='1',JMR_ROUTE_MARGIN='.025',JMR_ROUTE_GRID='.025',JMR_SIGNAL_WIDTH=width)
  logfile=R/('review/dq1-resolved-'+name+'-'+layer+'.log')
  with logfile.open('w') as out:subprocess.run(['/usr/bin/python3',str(R/'source/patch_residual.py'),str(path),'HR_DQ1'],env=env,stdout=out,stderr=subprocess.STDOUT,check=True)
  lines=logfile.read_text();print(name,layer,'\n'.join(s for s in lines.splitlines() if s.startswith(('ACCEPTED','REJECTED','NO PATH','Remaining'))),flush=True)
  if 'ACCEPTED' in lines:break
 else:raise RuntimeError('Failed '+name)
report()
