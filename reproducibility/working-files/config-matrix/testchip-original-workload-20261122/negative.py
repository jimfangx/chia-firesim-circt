from pathlib import Path
import json,re,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from freeze_testchip_tables import freeze,MODULE,TABLE,EXPECTED
base=root/'.local/config-matrix/additional-unit-fidelity-20261122';original=base/'TestChipUnitTestConfig-original/FireSim.fir';adapted=base/'TestChipUnitTestConfig-firesim/FireSim.fir'
before=adapted.read_text();lines=before.splitlines(keepends=True);module=None;other=None;table=None
for i,line in enumerate(lines):
 if m:=MODULE.match(line):module=m[1]
 if module in EXPECTED:
  if TABLE.match(line) and table is None:table=i
  if not TABLE.match(line) and re.search(r'UInt<(\d+)>\(0h[0-9a-fA-F]+\)',line) and other is None:other=i
assert other is not None and table is not None
cases={}
v=lines.copy();m=re.search(r'UInt<(\d+)>\(0h([0-9a-fA-F]+)\)',v[other]);assert int(m[1])>0;v[other]=v[other][:m.start(2)]+format(int(m[2],16)^1,'x')+v[other][m.end(2):];cases['unrelated_hardware_constant']=''.join(v)
v=lines.copy();v[table]=re.sub(r'UInt<(\d+)>',lambda m:'UInt<'+str(int(m[1])-1)+'>',v[table],count=1);cases['table_width_changed']=''.join(v)
v=lines.copy();v.pop(table);cases['table_entry_missing']=''.join(v)
v=lines.copy();v.insert(table,v[table]);cases['table_entry_duplicated']=''.join(v)
results=[]
for name,text in cases.items():
 p=out/'negative-v2'/name/'input.fir';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(text);dest=p.with_name('output.fir')
 try:freeze(original,p,dest)
 except ValueError as e:
  assert not dest.exists() and not dest.with_name(dest.name+'.staged').exists();results.append({'case':name,'rejected':True,'reason':str(e)})
 else:raise AssertionError('Bad source rewrite accepted:'+name)
record={'status':'passed','negative_cases':results,'input_sha256':{str(p):matrix.digest(p) for p in [Path(__file__),original,adapted,root/'automation/config_matrix/freeze_testchip_tables.py']},'scope':'Private inputs only; unrelated target constant changes and random-table width/missing/duplicate entries are rejected without publishing an adapted output. Original files remain untouched.'}
matrix.write_json(out/'negative-v2-verification.json',record);print('Original-workload freezing negative checks passed',len(results),flush=True)
