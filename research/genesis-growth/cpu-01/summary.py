import sys
import json
import numpy as np

with open(sys.argv[1] if len(sys.argv)>1 else 'results.json') as f:
    data = json.load(f)
rows = data['runs']
print(data['params'], 'base',np.mean([r['base'] for r in rows],0))
for arm in list(rows[0])[2:]:
    values = np.array([r[arm]['after'] for r in rows])
    print(arm,rows[0][arm]['steps'],rows[0][arm]['macs'],np.mean([r[arm]['before'] for r in rows],0),
          np.mean([r[arm]['step45'] for r in rows],0),values.mean(0),values.mean())
