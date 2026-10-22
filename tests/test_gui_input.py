import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

spec=importlib.util.spec_from_file_location('mac_gui',Path(__file__).resolve().parents[1]/'GUI.py')
gui=importlib.util.module_from_spec(spec);spec.loader.exec_module(gui)

class InputTests(unittest.TestCase):
    def test_motion_coalesces_without_crossing_button_edges(self):
        q=gui.InputQueue()
        for i in range(1000):q.put(('mouse',1,-1,0))
        q.put(('mouse',0,0,1));q.put(('mouse',10,20,1));q.put(('mouse',0,0,0))
        self.assertEqual(q.qsize(),4)
        self.assertEqual(q.get_nowait(),('mouse',1000,-1000,0))
        self.assertEqual(q.get_nowait(),('mouse',0,0,1))
        self.assertEqual(q.get_nowait(),('mouse',10,20,1))
        self.assertEqual(q.get_nowait(),('mouse',0,0,0))

    def test_button_edge_is_delivered_before_following_drag(self):
        # The button request itself must not be merged with later movement.
        q=gui.InputQueue();q.put(('mouse',0,0,1));q.put(('mouse',10,0,1))
        steps=gui.InputSequencer(q).steps()
        self.assertEqual(next(steps)[0],'MOUSE 0 0 1')
        self.assertEqual(next(steps)[0],'MOUSE 10 0 1')

    def test_motion_steps_are_bounded_and_preserve_distance(self):
        q=gui.InputQueue();q.put(('mouse',100,-70,0));steps=gui.InputSequencer(q).steps();x=y=0
        while True:
            step=next(steps)
            if step is None:break
            command,cycles=step;_,dx,dy,button=command.split();dx=int(dx);dy=int(dy)
            self.assertLessEqual(max(abs(dx),abs(dy)),32)
            self.assertLessEqual(cycles,640000);x+=dx;y+=dy
        self.assertEqual((x,y),(100,-70))

    def test_first_click_activates_and_escape_releases(self):
        app=gui.App.__new__(gui.App);app.captured=False;app.last=None;app.dx=app.dy=0;app.buttons=0;app.held=set()
        app.backend=SimpleNamespace(commands=gui.InputQueue())
        app.screen=SimpleNamespace(canvas=SimpleNamespace(focus_set=lambda:None,config=lambda **kw:None))
        app.input_help=SimpleNamespace(set=lambda text:None)
        e=SimpleNamespace(x=100,y=100)
        app.button(e,1);app.button(e,0)
        self.assertTrue(app.captured);self.assertEqual(app.backend.commands.qsize(),0)
        app.button(e,1)
        self.assertEqual(app.backend.commands.get_nowait(),('mouse',0,0,1))
        app.key(SimpleNamespace(keysym='Escape'),1)
        self.assertFalse(app.captured)
        self.assertEqual(app.backend.commands.get_nowait(),('mouse',0,0,0))
        app.motion(SimpleNamespace(x=500,y=500));self.assertEqual((app.dx,app.dy),(0,0))

if __name__=='__main__':unittest.main()
