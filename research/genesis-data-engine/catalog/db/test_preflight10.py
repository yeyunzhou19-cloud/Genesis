import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from preflight10 import check


class Deploy(unittest.TestCase):
    def test_absent(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            errors=check(p/'store',p/'raw',p/'backup')
            self.assertIn('backup is not mounted',errors)
            self.assertEqual(sum('shard:' in e for e in errors),3)
            self.assertEqual(list(p.iterdir()),[])

    def test_same_disk(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'store').mkdir(mode=0o700)
            (p/'backup/store').mkdir(mode=0o700,parents=True)
            (p/'store/CURRENT').write_text('invalid')
            with patch.object(Path,'is_mount',return_value=True):
                errors=check(p/'store',p,p/'backup')
            self.assertIn('backup shares store filesystem',errors)
            self.assertTrue(any('snapshot unavailable' in e for e in errors))
