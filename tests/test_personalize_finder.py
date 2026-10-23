import unittest
from pathlib import Path
from software.build_games import MFS
from software.personalize_finder import personalize_disk, TITLE, COPYRIGHT

class FinderPersonalizationTests(unittest.TestCase):
    def test_known_disk_changes_only_expected_finder_bytes(self):
        source = Path(__file__).resolve().parents[1] / 'disks/library/write-paint-missile.dsk'
        if not source.exists():
            self.skipTest('Original local disk not installed')
        original = source.read_bytes()
        result = personalize_disk(original)
        self.assertEqual(len(result), len(original))
        self.assertEqual(personalize_disk(result), result)
        before, after = MFS(original), MFS(result)
        for old, new in zip(before.entries, after.entries):
            self.assertEqual(old, new)
            self.assertEqual(before.fork(old), after.fork(new))
            a, b = before.fork(old, True), after.fork(new, True)
            if before.name(old) == 'Finder':
                self.assertIn(TITLE.encode(), b)
                self.assertIn(COPYRIGHT.encode(), b)
                self.assertEqual(a[:35408], b[:35408])
                self.assertEqual(b[35408:35410], bytes.fromhex('00dd'))
                self.assertEqual(a[35410:35412], b[35410:35412])
                self.assertEqual(a[35488:35546], b[35488:35546])
                self.assertEqual(a[35548:], b[35548:])
            else:
                self.assertEqual(a, b)
        self.assertEqual(source.read_bytes(), original)
