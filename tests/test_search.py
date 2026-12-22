import unittest
import tomllib
from pathlib import Path
from lab.search import grid, rank
from lab.dashboard import render


class SearchTest(unittest.TestCase):
    def setUp(self):
        self.plan = tomllib.loads((Path(__file__).parents[1]/"lab/search.toml").read_text())

    def test_limits(self):
        self.assertEqual(len(grid(self.plan)), 12)
        for key, value in [("max_jobs",35), ("seeds",[1,1]), ("rates",[float("nan")])]:
            with self.assertRaises(ValueError):
                grid(dict(self.plan, **{key:value}))

    def test_complete_seeds_only(self):
        rows = [dict(model="ctm", width=16, lr=.001, seed=s, validation=1,
                     params=10, seconds=1) for s in self.plan["seeds"]]
        self.assertFalse(rank(rows[:-1],self.plan))
        self.assertEqual(rank(rows,self.plan)[0]["score"],1)
        rows[1]["validation"] = float("inf")
        self.assertFalse(rank(rows,self.plan))

    def test_variance_penalty(self):
        rows = [dict(model="gru", width=w, lr=.001, seed=s, validation=v,
                     params=20, seconds=1) for w,values in [(16,[1,1,1]),(32,[.1,.9,1.4])]
                for s,v in zip(self.plan["seeds"],values)]
        self.assertEqual(rank(rows,self.plan)[0]["width"],16)

    def test_html(self):
        self.assertNotIn("</script><script>",render({"a":"</script><script>"}))
