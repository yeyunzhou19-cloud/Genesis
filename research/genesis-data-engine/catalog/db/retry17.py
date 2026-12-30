from batch17 import CODE,verify,Runner
from pathlib import Path
import re,json,sys,tempfile
import pyarrow.parquet as pq
def retry(file,archive):
    verify(file,CODE)
    row=pq.ParquetFile(file).read(columns=['output','unit_tests']).slice(20576,1).to_pylist()[0]
    source='\n'.join(re.findall(r'```python[ \t]*\n([\s\S]*?)```',row['output']))
    with tempfile.TemporaryDirectory() as folder:
        runner=Runner(archive,Path(folder))
        runner.selftest()
        print(json.dumps({'row':20576,'single_instance_per_test':runner.evaluate(source,json.loads(row['unit_tests']))}))
if __name__=='__main__':retry(*map(Path,sys.argv[1:]))
