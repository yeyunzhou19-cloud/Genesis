import json, sys, tempfile, unittest
from pathlib import Path
from collections import Counter
from unittest.mock import patch
import validate as v

class ValidationTest(unittest.TestCase):
    def test_blind(self):
        def fixture(path,data=None):
            if path=="models":
                return {"data":[{"id":v.BASE}]}
            self.assertEqual(path,'completions')
            self.assertEqual(data['model'],v.BASE)
            self.assertIn('prompt',data)
            return {"choices":[{"text":"fake","finish_reason":"stop"}]}
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/'system').write_text('fixture')
            args=['validate','--model',v.BASE,'--system-file',str(p/'system'),'--out',str(p/'test')]
            with patch.object(sys,'argv',args), patch.object(v,'local',fixture):
                v.main()
            def rows(f):
                return [json.loads(x) for x in (p/'test'/f).read_text().splitlines()]
            a,b=rows('blind.jsonl'),rows('private.jsonl')
            self.assertEqual(len(a),148)
            self.assertTrue(all(set(x)=={'n','prompt','answer'} for x in a))
            self.assertEqual([x['n'] for x in a],[x['n'] for x in b])
            self.assertEqual(Counter(x['arm'] for x in b),{'A':74,'B':74})
