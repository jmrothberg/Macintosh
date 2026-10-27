from pathlib import Path
import pcbnew as p,json,subprocess,shutil
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d1.kicad_pcb';b=p.LoadBoard(str(path));held=[];mm=p.FromMM
for t in list(b.GetTracks()):
 if isinstance(t,p.PCB_VIA) and t.GetNetname()=='HR_DQ1' and abs(p.ToMM(t.GetPosition().x)-25.8)<.01 and abs(p.ToMM(t.GetPosition().y)-23)<.01:b.Remove(t);held.append(t)
q=R/'review/via-candidate.kicad_pcb';shutil.copyfile(path.with_suffix('.kicad_pro'),q.with_suffix('.kicad_pro'))
for x,y in [(27.7,23),(27.7,23.2),(28,22.8),(27.5,23),(28.3,22.8),(27.5,22.7)]:
 t=p.PCB_VIA(b);t.SetPosition(p.VECTOR2I(mm(x),mm(y)));t.SetWidth(mm(.45));t.SetDrill(mm(.2));t.SetLayerPair(p.F_Cu,p.B_Cu);t.SetIsFree(True);t.SetNet(b.FindNet('HR_DQ1'));b.Add(t)
 b.BuildConnectivity();f=p.ZONE_FILLER(b);f.Fill(b.Zones());p.SaveBoard(str(q),b)
 out=q.with_suffix('.json');subprocess.run(['kicad-cli','pcb','drc','--format','json','-o',str(out),str(q)],check=True,stdout=subprocess.DEVNULL)
 j=json.loads(out.read_text());errors=[e for e in j['violations'] if e['severity']=='error' and e['type'] not in ['track_dangling','via_dangling']];print((x,y),len(errors),flush=True)
 if not errors:
  pad=next(a for a in b.FindFootprintByReference('U1').Pads() if a.GetNetname()=='HR_DQ1')
  pair={'description':'Forced launch connection','items':[dict(description='Pad AB13 [HR_DQ1] of U1 on F.Cu',pos={'x':p.ToMM(pad.GetPosition().x),'y':p.ToMM(pad.GetPosition().y)},uuid=pad.m_Uuid.AsString()),dict(description='Via [HR_DQ1] on F.Cu - B.Cu',pos={'x':x,'y':y},uuid=t.m_Uuid.AsString())]}
  (R/'review/dq1-force-pair.json').write_text(json.dumps(pair,indent=2)+'\n');p.SaveBoard(str(path),b);break
 b.Remove(t);held.append(t)
else:raise RuntimeError('No legal launch position')
