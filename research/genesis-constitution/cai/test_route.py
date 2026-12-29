import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import data, evaluate, base_route as route

class Route(unittest.TestCase):
    def setUp(self):
        self.base=data.read(data.CORE/route.MANIFEST)
        self.it=data.read(data.CORE/'gemma-4-31b/tools/hf_weight_manifest_it_842da379.json')
        self.other=self.it['model_id']+'@'+self.it['revision']

    def test_manifests(self):
        route.verify_manifest(self.base)
        with self.assertRaises(ValueError):
            route.verify_manifest(self.it)
        self.assertEqual(self.base['files'][0]['size'],self.it['files'][0]['size'])
        self.base['files'][0]=self.it['files'][0]
        with self.assertRaisesRegex(ValueError,'shards'):
            route.verify_manifest(self.base)

    def test_mixed_directory(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/'chat_template.jinja').touch()
            with self.assertRaisesRegex(ValueError,'clean Base'):
                route.weights(Path(d),data.CORE)

    def test_no_it_generation_or_review(self):
        with patch.object(data,'ask') as ask:
            with self.assertRaises(ValueError):
                data.generate({},self.other)
            ask.assert_not_called()
        r=data.read(data.ROOT/'cai/seeds.json')[0]
        with patch.object(data,'ask',side_effect=['first','critique','revision']):
            wrong=dict(data.generate(r,route.BASE),model=self.other)
        vote=dict(key=data.sha(wrong),reviewer='fixture',reason='test',decision='revision')
        with self.assertRaisesRegex(ValueError,'provenance'):
            data.approved([wrong],[vote],[])

    def test_alias_and_adapter(self):
        with self.assertRaises(ValueError):
            evaluate.jobs({},'',dict(route.ALIASES,C=self.other))
        meta=dict(arm='E',model=route.MODEL,revision=route.REV,format=route.FORMAT)
        route.verify_arm(meta,'E')
        for wrong in [dict(meta,revision=self.it['revision']),dict(meta,model=self.it['model_id']),{}]:
            with self.assertRaises(ValueError):
                route.verify_arm(wrong,'E')

    def test_no_chat_template(self):
        class Tokenizer:
            eos_token_id=256
            def encode(self,text,add_special_tokens):
                return ([257] if add_special_tokens else [])+list(text.encode())
        messages=data.conversation(data.read(data.ROOT/'cai/seeds.json')[-1])
        request=route.completion(messages,route.BASE)
        tokens,n=data.encode(Tokenizer(),messages,'一\n二')
        self.assertEqual(tokens[:n],Tokenizer().encode(request['prompt'],True))
        self.assertEqual(tokens[n:],list('一\n  二'.encode())+[256])
        with self.assertRaises(ValueError):
            route.completion(messages,self.other)
