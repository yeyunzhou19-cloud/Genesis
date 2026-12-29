from pathlib import Path
import json
import tempfile
import unittest
import language as m

torch = m.torch


class Language(unittest.TestCase):
    def setUp(self):
        torch.manual_seed(57)

    def test_future_mask(self):
        net = m.LM()
        x = torch.randint(256,(2,64))
        y = x.clone()
        y[:,25:] = (x[:,25:]+1)%256
        torch.testing.assert_close(net(x)[:,:25],net(y)[:,:25],rtol=0,atol=0)

    def test_targets(self):
        x,y = m.windows(torch.arange(143))
        self.assertTrue(torch.equal(x.flatten()+1,y))
        self.assertEqual(len(y),128)

    def test_checkpoint_and_training(self):
        parent = m.LM()
        x = torch.randint(256,(2,64))
        y = parent(x).detach()
        with tempfile.TemporaryDirectory() as d:
            child = m.checkpoint(m.expand(parent),Path(d)/'model.pt',4)
        self.assertTrue(torch.equal(child(x),y))
        m.fit(child,[m.corpus(l)[0] for l in ('en','zh')],27,4,2)
        self.assertTrue(torch.equal(parent(x),y))
        for layer in ('qkv','out','up','down'):
            self.assertFalse(torch.equal(getattr(child.blocks[3],layer).weight,
                                         getattr(m.expand(parent).blocks[3],layer).weight))

    def test_results(self):
        data = json.loads(Path(__file__).with_name('results.json').read_text())
        for l in ('en','zh'):
            train,test,digest = m.corpus(l)
            raw = bytes(train.tolist())
            self.assertFalse(any(bytes(x.tolist()) in raw for x in m.windows(test)[0]))
            info = data['corpus'][l]
            self.assertEqual((len(train),len(test),digest),(info['train'],info['held'],info['sha256']))
        self.assertEqual([r['seed'] for r in data['runs']],list(m.SEEDS))
        for r in data['runs']:
            self.assertEqual(r['identity']['max_difference'],0)
            self.assertGreater(r['copy']['max_difference'],0)
            arms = r['arms']
            self.assertEqual(set(arms),{'identity','same_budget','same_steps','copy','no_replay'})
            self.assertLess(abs(arms['same_budget']['macs']/arms['identity']['macs']-1),.002)
            for a in arms.values():
                self.assertEqual(a['mean'],(a['en']+a['zh'])/2)
