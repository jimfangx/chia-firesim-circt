from generate import *
from statistics import median
old={r['case']['target'] for d in [MAIN,*MAIN.glob('next-batch*')] if (d/'cases.jsonl').is_file() and d!=OUT for r in lines(d/'cases.jsonl')}
folders=[BASELINES,ARA,'library-rocket-expanded-baseline-20261120','unittest-platforms-20261122','chipyard-adapter-platforms-20261122','current-source-remaining-baseline-20261120','vitis-current-baseline-20261120','constellation-platform-baseline-20261122','constellation-target-baseline-20261122','noceval-native-baselines-20261122','additional-unit-workload-platforms-20261122','library-cluster-platforms-20261120']
out={}
for f in folders:
 records=defaultdict(dict)
 for p in (LOCAL/f).glob('rows/*/result.json'):
  x=read(p)
  if f==BASELINES and FOCUS.get(x['target'].split('.')[-1])=='compiler_gaps' and x['platform'] in ('f2','u250') and x['status']=='compile_failed':
   # No successful timing available. Reserve 1000s per accelerator case.
   records[x['input_dir']][x['platform']]=200 if 'Cospike' in x['target'] else 1000
  if x['status']=='compiled':records[x['input_dir']][x['platform']]=x.get('seconds')
 for d,boards in sorted(records.items()):
  p=Path(d)
  if not (p/'result.json').exists():continue
  r=read(p/'result.json')
  t=r['target']
  if t.split('.')[-1] not in FOCUS or r['input_schema']!=matrix.INPUT_SCHEMA: continue
  anno=read(p/'FireSim.anno.json')
  mem,regions=capacity(anno)
  widgets=Counter(a.get('widgetClass','').split('.')[-1] for a in anno)
  flags=Counter(a['class'].split('.')[-1] for a in anno if any(s in a['class'] for s in ('AutoCounter','Print','MultiThread','FpgaDebug','DebugROB')))
  v=dict(boards=boards,target=t,mem=mem//(1<<20),regions=regions,widgets=widgets,flags=flags,folder=f,mb=(p/'FireSim.fir').stat().st_size>>20)
  out[d]=v
  if f in folders[:5]:print(t, len(boards), int(median(boards.values())),v['mb'],len(regions),mem>>20,dict(flags))
write(OUT/'inventory.json',out)
