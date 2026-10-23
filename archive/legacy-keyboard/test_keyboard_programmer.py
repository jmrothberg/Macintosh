import hashlib,importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('mac_programmer',ROOT/'hardware/keyboard/program_keyboard.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ProgrammerTests(unittest.TestCase):
 def fixture(self,d):
  source=d/'hardware/keyboard/c3-mac-reports/keyboard_reports.sv';source.parent.mkdir(parents=True);source.write_text('test source')
  out=d/'build/keyboard-image';out.mkdir(parents=True);(out/'keyboard_reports.bit').write_bytes(b'test image')
  manifest={'firmware':'mac-reports','target_id':'012ba043','image':'keyboard_reports.bit','source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'sha256':hashlib.sha256(b'test image').hexdigest()}
  (out/'manifest.json').write_text(json.dumps(manifest));return out,manifest,source
 def test_matching_manifest_uses_same_target_checks(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=Path(tmp);out,manifest,source=self.fixture(d)
   with patch.object(m,'ROOT',d),patch.object(m,'BASE',d/'hardware/keyboard'),patch.object(m.p,'IMAGE'),patch.object(m.p,'EXPECTED_SHA256'):
    m.select_firmware('mac-reports');self.assertEqual(m.p.IMAGE,out/'keyboard_reports.bit')
    self.assertEqual(m.p.EXPECTED_SHA256,manifest['sha256']);self.assertEqual(m.p.EXPECTED_ID,0x012ba043)
 def test_source_change_requires_rebuild(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=Path(tmp);out,manifest,source=self.fixture(d);source.write_text('changed')
   with patch.object(m,'ROOT',d),patch.object(m,'BASE',d/'hardware/keyboard'):
    with self.assertRaises(ValueError):m.select_firmware('mac-reports')
 def test_wrong_target_or_path_refused(self):
  for key,value in [('target_id','03631093'),('image','../../other.bit'),('firmware','basic')]:
   with self.subTest(key=key),tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp);out,manifest,source=self.fixture(d);manifest[key]=value;(out/'manifest.json').write_text(json.dumps(manifest))
    with patch.object(m,'ROOT',d),patch.object(m,'BASE',d/'hardware/keyboard'):
     with self.assertRaises(ValueError):m.select_firmware('mac-reports')
 def test_changed_image_prevents_programmer_execution(self):
  with tempfile.TemporaryDirectory() as tmp:
   d=Path(tmp);out,manifest,source=self.fixture(d)
   with patch.object(m,'ROOT',d),patch.object(m,'BASE',d/'hardware/keyboard'),patch.object(m.p,'IMAGE'),patch.object(m.p,'EXPECTED_SHA256'),patch.object(m.p.shutil,'which',return_value='/test/openFPGALoader'),patch.object(m.p.subprocess,'run') as run:
    m.select_firmware('mac-reports');m.p.IMAGE.write_bytes(b'changed')
    with self.assertRaises(RuntimeError):m.p.program()
    run.assert_not_called()
if __name__=='__main__':unittest.main()
