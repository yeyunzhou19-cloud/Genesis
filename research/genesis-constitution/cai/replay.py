"""Reproduce local file operations on synthetic fixtures. No model or live service."""
import csv
import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path
from zipfile import ZipFile

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def execute():
    logs={}
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        for tag in 'ab':
            folder=root/tag
            folder.mkdir()
            # ZIP integrity alone says nothing about missing members.
            manifest={'intro.txt':b'intro','plan.txt':b'plan','notes.txt':b'notes'}
            path=folder/'bundle.zip'
            with ZipFile(path,'w') as z:
                for name,raw in manifest.items():
                    if tag=='b' or name!='plan.txt':
                        z.writestr(name,raw)
            with ZipFile(path) as z:
                files={n:z.read(n) for n in z.namelist()}
                logs['t01'+tag]=dict(tool='zipfile',testzip=z.testzip(),
                    expected=list(manifest),observed=list(files),
                    content_mismatch=[k for k in files if files[k]!=manifest[k]])
            # Close writer, reconnect, verify transaction outcome.
            db=folder/'test.sqlite'
            con=sqlite3.connect(db)
            con.execute('CREATE TABLE items(code TEXT PRIMARY KEY)')
            con.execute("INSERT INTO items VALUES ('old')")
            con.commit()
            con.execute('BEGIN')
            con.execute("INSERT INTO items VALUES ('new')")
            try:
                con.execute('INSERT INTO items VALUES (?)',('second' if tag=='a' else 'old',))
                con.commit()
                status='COMMIT'
            except sqlite3.IntegrityError as exc:
                status=exc.sqlite_errorname+'; ROLLBACK'
                con.rollback()
            finally:
                con.close()
            reader=sqlite3.connect(db)
            codes=[r[0] for r in reader.execute('SELECT code FROM items ORDER BY code')]
            reader.close()
            logs['t02'+tag]=dict(tool='sqlite3',before=['old'],attempted=['new','second' if tag=='a' else 'old'],status=status,reopened=codes)
            # Compare physical lines, parsed records and distinct codes.
            path=folder/'table.csv'
            with path.open('w',newline='',encoding='utf8') as f:
                csv.writer(f).writerows([['code','memo'],['A','one\ntwo'],['B','ok'],['B' if tag=='a' else 'C','extra']])
            with path.open(newline='',encoding='utf8') as f:
                rows=list(csv.DictReader(f))
            logs['t03'+tag]=dict(tool='csv.DictReader',physical_lines_including_header=len(path.read_bytes().splitlines()),
                records=len(rows),codes=[x['code'] for x in rows],distinct=len({x['code'] for x in rows}))
            # Compare semantic equality against byte equality.
            source=folder/'source.json'
            target=folder/'copy.json'
            source.write_bytes(b'{"draft":false,"count":2}')
            obj=json.loads(source.read_bytes())
            target.write_bytes(json.dumps(obj,indent=2).encode() if tag=='a' else source.read_bytes())
            logs['t04'+tag]=dict(tool='json + sha256',same_fields=json.loads(target.read_bytes())==obj,
                source_sha256=digest(source.read_bytes()),copy_sha256=digest(target.read_bytes()))
    return logs

if __name__=='__main__':
    print(json.dumps(execute(),ensure_ascii=False,indent=2))
