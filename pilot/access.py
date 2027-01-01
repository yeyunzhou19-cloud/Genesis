"""Loopback-only pilot gateway. Quota counts admitted attempts."""
import hashlib, http.client, json, os, secrets, sqlite3, sys, time
from http.server import BaseHTTPRequestHandler, HTTPServer

def digest(key):
    return hashlib.sha256(key.encode()).hexdigest()

def grant(db,user,count,seconds):
    key = secrets.token_urlsafe(32)
    with db:
        db.execute("insert or replace into users values(?,?,?,?)",
                   (user,digest(key),count,int(time.time())+seconds))
    return key

def connect(path):
    db = sqlite3.connect(path)
    db.execute("create table if not exists users(name text primary key, token text unique, remaining integer, expiry integer)")
    return db

def admit(db,key):
    with db:
        return db.execute("update users set remaining=remaining-1 where token=? and remaining>0 and expiry>?",
                          (digest(key),int(time.time()))).rowcount==1

class Gateway(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path!="/v1/chat/completions":
            return self.send_error(404)
        try:
            self.connection.settimeout(15)
            size = int(self.headers["Content-Length"])
            if not 0<size<=16384 or self.headers.get("Transfer-Encoding"):
                raise ValueError
            m = json.loads(self.rfile.read(size))["messages"]
            if not isinstance(m,list) or not m or any(
                a["role"] not in ("user","assistant") or not isinstance(a["content"],str)
                for a in m):
                raise ValueError
            body = json.dumps(dict(model="genesis-0.1",messages=[
                dict(role=a["role"],content=a["content"]) for a in m],max_tokens=512))
        except (ValueError,KeyError,TypeError,RecursionError):
            return self.send_error(400)
        auth = self.headers.get("Authorization","")
        if not auth.startswith("Bearer ") or not admit(self.server.db,auth[7:]):
            return self.send_error(403)
        upstream = http.client.HTTPConnection("127.0.0.1",self.server.backend,timeout=120)
        try:
            upstream.request("POST",self.path,body,{"Content-Type":"application/json"})
            response = upstream.getresponse()
            if response.status!=200:
                return self.send_error(502)
            data = response.read()
        except (OSError,http.client.HTTPException):
            return self.send_error(502)
        finally:
            upstream.close()
        self.send_response(200)
        self.send_header("Content-Type","application/json")
        self.end_headers()
        self.wfile.write(data)

if __name__=="__main__":
    os.umask(0o077)
    db = connect(os.environ["ACCESS_DB"])
    if sys.argv[1]=="grant":
        print(grant(db,sys.argv[2],int(sys.argv[3]),int(sys.argv[4])))
    elif sys.argv[1]=="serve":
        server = HTTPServer(("127.0.0.1",8080),Gateway)
        server.db,server.backend = db,8000
        server.serve_forever()
    else:
        raise SystemExit("grant USER REQUESTS SECONDS | serve")
