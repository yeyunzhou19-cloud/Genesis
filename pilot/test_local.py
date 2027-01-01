import unittest, tempfile, json, threading, http.client
from pathlib import Path
from access import grant, connect, Gateway, HTTPServer, BaseHTTPRequestHandler
from model import check, read, encode

class Stub(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{}')

class Tests(unittest.TestCase):
    def test_data(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"tiny"
            p.write_text('{"prompt":"A","answer":"B"}')
            a = read(p)
            with self.assertRaises(ValueError):
                check(a,a)
            p.write_text('{"prompt":"C","answer":"D"}')
            check(a,read(p))
            p.write_text('{"messages":[{"role":"user","content":"A"}]}')
            with self.assertRaises(ValueError):
                read(p)

    def test_labels(self):
        class Tok:
            eos_token_id=0
            def apply_chat_template(self,*args,**kw):
                return "X"
            def encode(self,s,**kw):
                return list(s.encode())
        self.assertEqual(encode(Tok(),[{"content":"Y"}]),([88,89,0],[-100,89,0]))

    def test_gateway(self):
        with HTTPServer(("127.0.0.1",0),Stub) as stub, HTTPServer(("127.0.0.1",0),Gateway) as g:
            threading.Thread(target=stub.serve_forever,daemon=True).start()
            g.backend = stub.server_port
            g.db = connect(":memory:")
            expired = grant(g.db,"old",1,-1)
            revoked = grant(g.db,"new",1,60)
            key = grant(g.db,"new",1,60)
            for k,status in [("wrong",403),(expired,403),(revoked,403),(key,200),(key,403)]:
                c = http.client.HTTPConnection("127.0.0.1",g.server_port,timeout=3)
                c.request("POST","/v1/chat/completions",json.dumps(dict(messages=[
                    dict(role="user",content="hello")])),{"Authorization":"Bearer "+k})
                g.handle_request()
                self.assertEqual(c.getresponse().status,status)
                c.close()
            self.assertEqual(stub.body["model"],"genesis-0.1")
            stub.shutdown()
            g.db.close()
