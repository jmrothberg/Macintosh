"""Finish used contact paths and move an imported keepout into board coordinates."""
from pathlib import Path
import pcbnew as p,json
R=Path(__file__).resolve().parents[1];path=R/'jmr_a200t_hyperram_d1.kicad_pcb';b=p.LoadBoard(str(path));mm=p.FromMM;v=lambda x,y:p.VECTOR2I(mm(x),mm(y));removed=[]
for t in list(b.GetTracks()):
 if isinstance(t,p.PCB_VIA):continue
 if t.GetStart()==t.GetEnd():b.Remove(t);removed.append(t);continue
 if t.m_Uuid.AsString()=='b033cb6c-b1a5-4284-a752-c8ee03e0b965':t.SetEnd(v(12.55,39.2))
 if t.m_Uuid.AsString()=='5f58c431-5ba5-40f8-804f-49b79cbf1a65':t.SetEnd(v(10.05,39.35))
j=b.FindFootprintByReference('J1');oldzones=[]
for z in list(j.Zones()):j.Remove(z);oldzones.append(z)
z=p.ZONE(b);z.SetIsRuleArea(True);z.SetDoNotAllowZoneFills(True);z.SetDoNotAllowTracks(False);z.SetDoNotAllowVias(False);z.SetDoNotAllowPads(False);z.SetDoNotAllowFootprints(False);ls=p.LSET()
for layer in b.GetEnabledLayers().CuStack():ls.AddLayer(layer)
z.SetLayerSet(ls);z.Outline().NewOutline()
for x,y in [(-.1,40.44),(22.1,40.44),(22.1,44.1),(-.1,44.1)]:z.Outline().Append(mm(x),mm(y))
b.Add(z);b.BuildConnectivity();fill=p.ZONE_FILLER(b);fill.Fill(b.Zones());pr=path.with_suffix('.kicad_pro').read_bytes();p.SaveBoard(str(path),b);path.with_suffix('.kicad_pro').write_bytes(pr);p.FootprintSave(str(R/'library/Card.pretty'),j)
(R/'review/connector-pour-keepout.json').write_text(json.dumps(dict(reason='Imported footprint keepout was offset twice by the footprint transform. Keep the D4 contact no-pour intent as an explicit native board rule on all eight copper layers.',region_mm=[-.1,40.44,22.1,44.1],pads_tracks_vias_allowed=True,contact_geometry_and_net_assignments_unchanged=True),indent=2)+'\n');print('Removed unused contact tails and corrected the imported pour keepout',flush=True)
import os;os._exit(0)
