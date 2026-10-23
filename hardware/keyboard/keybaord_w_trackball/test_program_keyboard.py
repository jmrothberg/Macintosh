"""Exercise file selection and fail-closed validation without touching USB."""
from pathlib import Path
import importlib.util,unittest
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('trackball_programmer',HERE/'program_keyboard.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Selection(unittest.TestCase):
 def test_distinct_verified_images(self):
  if not (HERE.parents[2]/'archive/basic-recovery/keyboard/keyboard_bridge.bit').exists():self.skipTest('Optional recovery archive removed')
  candidate=m.select_firmware('trackball');recovery=m.select_firmware('recovery')
  self.assertNotEqual(candidate,recovery)
  self.assertEqual(m.sha(recovery),m.p.EXPECTED_SHA256)
 def test_check_never_opens_programmer(self):
  with patch.object(m.p,'program') as device,patch('sys.argv',['program_keyboard.py','--firmware','trackball','--check']):m.main();device.assert_not_called()
 def test_modified_source_is_rejected(self):
  actual=m.sha
  with patch.object(m,'sha',side_effect=lambda p:'invalid' if p.name=='keyboard_reports.sv' else actual(p)):
   with self.assertRaisesRegex(ValueError,'source changed'):m.select_firmware('trackball')
 def test_modified_recovery_is_rejected(self):
  with patch.object(m,'sha',return_value='invalid'):
   with self.assertRaisesRegex(ValueError,'checksum'):m.select_firmware('recovery')
if __name__=='__main__':unittest.main()
