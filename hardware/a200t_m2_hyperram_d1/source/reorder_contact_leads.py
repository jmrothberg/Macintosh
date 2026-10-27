"""Resolve local back-face crossings by routing the blocked contacts first."""
from pathlib import Path
import pcbnew as p,json,shutil,os,subprocess
R=Path(__file__).resolve().parents[1];src=R/'review/connector-fanout-trial.kicad_pcb';out=R/'review/contact-reorder-trial.kicad_pcb';b=p.LoadBoard(str(src));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));removed=[]
failed=['VGA_R1','VGA_R3','STAT1','AUD_PWM'];neighbors=['AUD_SD','STAT2','STAT0','VGA_R2','VGA_R0'];names=failed+neighbors;host={a.GetNetname() for a in b.FindFootprintByReference('J1').Pads()}-{'GND',''}
for t in list(b.GetTracks()):
 if t.GetNetname() in neighbors and not isinstance(t,p.PCB_VIA) and t.GetLayer()==2 and min(t.GetStart().y,t.GetEnd().y)>=mm(37.4):b.Remove(t);removed.append(t)
fanout={a['net']:a for a in json.loads((R/'review/connector-fanout.json').read_text()) if a['side']==2};pairs=[]
for net in names:
 rec=fanout[net];end=v(*rec['via_mm']);existing=next((t for t in b.GetTracks() if isinstance(t,p.PCB_VIA) and t.GetNetname()==net and t.GetPosition()==end),None)
 if existing is None:
  via=p.SHAPE_SEGMENT(end,end,mm(.4));hole=p.SHAPE_SEGMENT(end,end,mm(.2))
  for t in list(b.GetTracks()):
   if t.GetNetname()==net:continue
   sh=t.GetEffectiveShape();clash=via.Collide(sh,mm(.105)) or hole.Collide(sh,mm(.255))
   if isinstance(t,p.PCB_VIA):clash=clash or via.Collide(p.SHAPE_SEGMENT(t.GetPosition(),t.GetPosition(),t.GetDrill()),mm(.255))
   if clash:
    assert t.GetNetname() in host and not t.IsLocked(),('Fixed collider',net,t.GetNetname());b.Remove(t);removed.append(t)
  existing=p.PCB_VIA(b);existing.SetPosition(end);existing.SetWidth(mm(.4));existing.SetDrill(mm(.2));existing.SetLayerPair(0,2);existing.SetViaType(p.VIATYPE_THROUGH);existing.SetIsFree(True);existing.SetLocked(True);existing.SetNet(b.FindNet(net));b.Add(existing)
 a=next(a for a in b.FindFootprintByReference('J1').Pads() if a.GetNetname()==net)
 pairs.append(dict(items=[dict(description='Pad '+a.GetNumber()+' ['+net+'] of J1 on B.Cu',pos=dict(x=p.ToMM(a.GetPosition().x),y=p.ToMM(a.GetPosition().y)),uuid=a.m_Uuid.AsString()),dict(description='Via ['+net+'] on F.Cu - B.Cu',pos=dict(x=rec['via_mm'][0],y=rec['via_mm'][1]),uuid=existing.m_Uuid.AsString())]))
b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());p.SaveBoard(str(out),b);shutil.copy2(src.with_suffix('.kicad_pro'),out.with_suffix('.kicad_pro'))
(R/'review/contact-reorder-pairs.json').write_text(json.dumps(pairs,indent=2)+'\n');print('Prepared local contact repair;',len(removed),'editable host segments removed',flush=True)
os._exit(0)
