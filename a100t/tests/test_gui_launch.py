import importlib.util
from pathlib import Path
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('gui_launch',ROOT/'GUI.py')
gui=importlib.util.module_from_spec(spec);spec.loader.exec_module(gui)

class LaunchTests(unittest.TestCase):
    def test_working_copy_preserves_source_and_saved_edits(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);source=d/'original.dsk';data=b'LK'+bytes(409598);source.write_bytes(data)
            working=gui.prepare_working_disk(source,working_dir=d/'working')
            self.assertNotEqual(source,working);self.assertEqual(working.read_bytes(),data)
            changed=bytearray(data);changed[2000]=42;working.write_bytes(changed)
            self.assertEqual(gui.prepare_working_disk(source,working_dir=d/'working').read_bytes(),changed)
            self.assertEqual(source.read_bytes(),data)

    def test_macpaint_has_separate_startup_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);source=d/'original.dsk';source.write_bytes(b'LK'+bytes(409598))
            normal=gui.prepare_working_disk(source,working_dir=d/'working')
            paint=gui.prepare_working_disk(source,True,d/'working')
            self.assertNotEqual(normal,paint)
            self.assertEqual(paint.read_bytes()[90:106],b'\x08MacPaint'+bytes(7))
            self.assertEqual(normal.read_bytes(),source.read_bytes())

    def test_invalid_existing_disk_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);source=d/'original.dsk';source.write_bytes(bytes(409600))
            folder=d/'working';folder.mkdir();bad=folder/source.name;bad.write_bytes(b'bad')
            with self.assertRaises(ValueError):gui.prepare_working_disk(source,working_dir=folder)
            self.assertEqual(bad.read_bytes(),b'bad')

    def test_backend_requests_writable_mode(self):
        backend=gui.Backend.__new__(gui.Backend)
        backend.attach_server=None;backend.disk=Path('/tmp/test-working.dsk');backend.closed=False
        # Stop at process creation: no ROM, guest or display is needed to verify mode.
        with patch.object(gui.subprocess,'Popen',side_effect=RuntimeError('test stop')) as launch, patch.object(Path,'open'):
            backend.worker()
        args=launch.call_args.args[0]
        self.assertEqual(args[1:],['/tmp/test-working.dsk','--writable'])

    def test_existing_card_does_not_create_or_replace_working_disks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);card=root/'saved.card.img';card.write_bytes(b'preserved')
            with patch.object(gui,'ROOT',root), patch.object(gui.os.sys,'argv',['GUI.py','--card',str(card)]), patch.object(gui,'prepare_working_disk') as prepare, patch.object(gui.subprocess,'run') as build, patch.object(gui.os,'execv',side_effect=SystemExit) as launch:
                with self.assertRaises(SystemExit):gui.main()
                prepare.assert_not_called()
                self.assertIn(str(card),launch.call_args.args[1])
                self.assertEqual(card.read_bytes(),b'preserved')
                build.assert_called_once()

    def test_shell_launcher_forwards_options_from_another_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);stub=d/'python3'
            stub.write_text('#!/bin/sh\npwd\nprintf "%s\\n" "$@"\n');stub.chmod(0o755)
            result=subprocess.run([str(ROOT/'run_gui.sh'),'--disk','a disk.dsk','--macpaint'],cwd=d,env={**os.environ,'PATH':str(d)+os.pathsep+os.environ['PATH']},text=True,capture_output=True,check=True)
            self.assertEqual(result.stdout.splitlines(),[str(ROOT),'GUI.py','--disk','a disk.dsk','--macpaint'])

if __name__=='__main__':unittest.main()
