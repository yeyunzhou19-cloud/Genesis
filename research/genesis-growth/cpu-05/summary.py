import json, statistics, sys

with open(sys.argv[1] if len(sys.argv)>1 else 'results.json') as f:
    data = json.load(f)
print(data['params'],data['corpus'])
runs = data['runs']
for name in ['base','identity','copy']:
    print('before',name,[round(statistics.mean(r[name][l] for r in runs),5)
                         for l in ('en','zh','mean')])
for name,a in runs[0]['arms'].items():
    print('after',name,a['steps'],a['macs'],
          [round(statistics.mean(r['arms'][name][l] for r in runs),5)
           for l in ('en','zh','mean')],[round(r['arms'][name]['mean'],5) for r in runs])
