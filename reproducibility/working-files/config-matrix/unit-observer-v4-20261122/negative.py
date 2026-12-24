from pathlib import Path
import json,re,shutil,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from unit_test_observers import instrument
positive=json.loads((out/'inputs/observer-receipt.json').read_text());source=Path(next(iter(positive['source_input_sha256']))).parent
compiler=json.loads((root/'.local/config-matrix/comb-dependency-stack-20261122/compiler.json').read_text())['path']
results=[]
for name in ['wrong_success_type','duplicate_printf_target','unnamed_printf','different_annotation_mirrors','apply_twice']:
 dest=out/'negative'/name;dest.parent.mkdir(exist_ok=True);shutil.copytree(out/'inputs' if name=='apply_twice' else source,dest)
 fir=dest/'FireSim.fir';annotations=dest/'FireSim.anno.json';text=fir.read_text()
 if name=='wrong_success_type':
  text,n=re.subn(r'(output io\s*:\s*\{\s*success\s*:\s*)UInt<1>',r'\g<1>UInt<2>',text);assert n==1;fir.write_text(text)
 elif name=='duplicate_printf_target':
  text,n=re.subn(r'(\)\s*:\s*)printf_1(?=\s)',r'\g<1>printf',text,count=1);assert n==1;fir.write_text(text)
 elif name=='unnamed_printf':
  text,n=re.subn(r'(\)\s*): printf(?=\s+@)',r'\g<1>',text,count=1);assert n==1;fir.write_text(text)
 elif name=='different_annotation_mirrors':
  d=json.loads(annotations.read_text());d.append({'class':'example.PreserveOriginalDistinctPayload'});annotations.write_text(json.dumps(d)+'\n')
 before={str(p):matrix.digest(p) for p in [fir,annotations]}
 try:instrument(dest,compiler)
 except ValueError as e:
  assert all(matrix.digest(p)==h for p,h in before.items());results.append({'case':name,'rejected':True,'reason':str(e),'input_sha256':before})
 else:raise AssertionError('Invalid observer input accepted:'+name)
assert all(matrix.digest(p)==h for p,h in positive['source_input_sha256'].items())
record={'status':'passed','cases':results,'input_sha256':{str(p):matrix.digest(p) for p in [Path(__file__),root/'automation/config_matrix/unit_test_observers.py',out/'input-equivalence.json']},'scope':'Fiveprivate invalid observer inputs rejected without changing FIRRTL or annotation payloads. Wrong success type, ambiguous/unnamed printf targets, distinct embedded annotation mirrors and duplicate application are not silently reinterpreted. Immutable original elaborations unchanged.'}
matrix.write_json(out/'negative-verification.json',record);print('Unit observer five negative checks passed',flush=True)
