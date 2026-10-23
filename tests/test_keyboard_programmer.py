import unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import importlib.util
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('current_programmer',ROOT/'hardware/keyboard/keybaord_w_trackball/program_keyboard.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
p=m.p
class SafetyTests(unittest.TestCase):
 def setUp(self):m.select_firmware('trackball')
 def test_wrong_or_multiple_targets_fail(self):
  for output in ['', 'idcode 0x012b2043', 'idcode 0x012ba043\nidcode 0x012ba043']:
   with self.assertRaises(RuntimeError):p.validate_detection(output)
 def test_exact_target(self):
  p.validate_detection('index 0:\n idcode 0x012ba043\n model LCMXO2-1200HC')
  # The board's openFPGALoader prints seven digits. Same ID as 0x012ba043.
  p.validate_detection('index 0:\n\tidcode 0x12ba043\n\tmodel LCMXO2-1200HC')
 def test_no_cable_prevents_process(self):
  with patch.object(p,'discover',return_value=[]),patch.object(p.subprocess,'run') as run,patch.object(p.shutil,'which',return_value='/usr/bin/openFPGALoader'):
   with self.assertRaises(RuntimeError):p.program()
   run.assert_not_called()
 def test_changed_connection_prevents_write(self):
  ok=p.subprocess.CompletedProcess([],0,'idcode 0x012ba043')
  with patch.object(p,'discover',side_effect=[['1:4'],['1:5']]),patch.object(p.subprocess,'run',return_value=ok) as run,patch.object(p.shutil,'which',return_value='/usr/bin/openFPGALoader'):
   with self.assertRaises(RuntimeError):p.program(log=lambda _:None)
   self.assertEqual(run.call_count,1)
 def test_detect_failure_prevents_write(self):
  fail=p.subprocess.CompletedProcess([],1,'USB access failed')
  with patch.object(p,'discover',return_value=['1:4']),patch.object(p.subprocess,'run',return_value=fail) as run,patch.object(p.shutil,'which',return_value='/usr/bin/openFPGALoader'):
   with self.assertRaises(RuntimeError):p.program(log=lambda _:None)
   self.assertEqual(run.call_count,1)
if __name__=='__main__':unittest.main()
