"""Verify current-source assembly tests and compare RTL with isolated retry builds."""
from retry import *
from itertools import zip_longest
compiler=LOCAL.parent/'goldengate-circt-tests/goldengate-circt'
sha=matrix.digest(compiler)
frontend=read(D/'frontend.json')['frontend_sha256']
require(matrix.digest(D/'frontend.jar')==frontend,'frontend jar')
for src,h in read(D/'current-source/source.json').items():
    require(matrix.digest(Path(src))==h,src)
def sv_text(path):
    with path.open('rb') as f:
        for line in f:
            yield line.split(b'\t//',1)[0].rstrip()

result=dict(compiler_sha256=sha,frontend_sha256=frontend,inputs={},audited=[],identical_rtl_ignoring_locations=[])
for i in [32,75,76,77,78,79,80,95,96,127,128]:
    row=data['tests'][i]
    dep=row['dependency']
    src=D/'jar-check/inputs'/dep
    if dep not in result['inputs']:
        checks=read(src/'checks.json')
        require(all(checks.values()) and read(src/'result.json')['frontend_sha256']==frontend,dep)
        result['inputs'][dep]=checks
    if i>=127:
        continue
    w=D/('standard-multinoc' if i==32 else 'standard')/f'test-{i:03}'
    if not (w/'result.json').exists():
        continue
    x=read(w/'result.json')
    require(x['status']=='audited' and x['compiler_sha256']==sha and x['case']==row['case'],w)
    require(matrix.digest(src/'result.json')==x['receipt'],src)
    for name,h in x['audit']['products'].items():
        require(matrix.digest(w/'candidate'/name)==h,(w,name))
    result['audited'].append(i)
    sv='candidate/FireSim-generated.sv'
    for n,(a,b) in enumerate(zip_longest(sv_text(D/w.name/sv),sv_text(w/sv))):
        if a!=b:
            print(i,'different at',n+1,str(a)[:150],str(b)[:150])
            break
    else:
        result['identical_rtl_ignoring_locations'].append(i)
for name in ['idreuse/verification.json',*[f'cva{s}/{doc}.json' for s in (4,8) for doc in
        ('exact-parameter-verification','synthesis-verification','fame-probe/rtl-verification')]]:
    require(read(D/name)['passed'],name)
result['note']='The two 64-hart compiles are covered by report.py with inputs checked against the same packaged frontend here.'
write(D/'rebuild.json',result)
print(result['audited'],result['identical_rtl_ignoring_locations'])
