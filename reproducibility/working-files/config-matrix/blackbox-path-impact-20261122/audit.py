from pathlib import Path
import json,sys
from collections import defaultdict,Counter
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
sweeps=['current-frontend-crossbar-baseline-20261120','library-rocket-expanded-baseline-20261120','library-rocc-memory-counter-crossbar-v3-20261120','chipyard-adapter-platforms-20261122','constellation-target-baseline-20261122']
sources=defaultdict(list);counts=Counter();pins={};checks=[]
for name in sweeps:
 for p in (out.parent/name/'rows').glob('*/result.json'):
  row=json.loads(p.read_text())
  if row['status']!='compiled':continue
  sources[row['input_dir']].append((p,row));counts[name]+=1
for directory,rows in sources.items():
 annotation=Path(directory)/'FireSim.anno.json';pins[str(annotation)]=matrix.digest(annotation)
 text=annotation.read_text()
 if 'firrtl.transforms.BlackBoxPathAnno' not in text:continue
 names=sorted({Path(a['path']).name for a in json.loads(text) if a.get('class')=='firrtl.transforms.BlackBoxPathAnno'})
 for p,row in rows:
  check=audit(Path(directory)/'FireSim.fir',annotation,p.parent/'candidate')
  checks.append({'receipt':str(p),'receipt_sha256':matrix.digest(p),'target':row['target'],'platform':row['platform'],'compiler_sha256':row['compiler_sha256'],'frontend_sha256':row['frontend_sha256'],'source_path_names':names,'resource_audit':check})
  print(row['target'],row['platform'],names,check['status'],flush=True)
assert all(matrix.digest(p)==h for p,h in pins.items())
result={'status':'audited','compiled_rows_scanned':dict(counts),'unique_input_sources':len(sources),'path_source_rows':checks,'source_annotation_sha256':pins,'scope':'Impact audit of finished compiled rows in five explicitly named source/compiler epochs. Only rows whose original annotations bind path sources receive full resource closure audit. Existing receipts and products unchanged. Other sweeps and pending/failed rows not covered.','full_matrix_complete':False}
(out/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print('Path-source impact:',dict(counts),'sources',len(sources),'path rows',len(checks),flush=True)
