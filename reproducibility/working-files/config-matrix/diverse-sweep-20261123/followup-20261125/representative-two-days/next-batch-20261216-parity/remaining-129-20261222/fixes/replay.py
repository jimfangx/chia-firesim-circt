"""Replay 11 repaired combinations with the combined frontend in a fresh directory."""
from retry import *
import argparse

available=[32,*range(75,81),95,96,127,128]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('output',type=Path)
parser.add_argument('--elaborate-only',action='store_true')
parser.add_argument('--prepared',type=Path)
parser.add_argument('--compiler',type=Path,default=D/'goldengate-circt')
parser.add_argument('--indices',type=int,nargs='+',choices=available,default=available)
args=parser.parse_args()
out=args.output.resolve()
out.mkdir(parents=True,exist_ok=False)
jar=D/'frontend.jar'
sha=matrix.digest(jar)
require(sha==read(D/'frontend.json')['frontend_sha256'],'assembly changed')
compiler=args.compiler.resolve(strict=True)
native=matrix.digest(compiler)
env.update(JAVA_TOOL_OPTIONS='-Djava.io.tmpdir='+str(out),
           VEXIIRISCV_GENERATOR_CLASSPATH=(D/'vex-build/classpath').read_text())
def hardware(file):
    h=hashlib.sha256()
    with file.open('rb') as f:
        for line in f:
            if line.startswith((b'  extmodule ',b'  module ')):
                h.update(line.split(b' @[',1)[0].rstrip()+b'\n')
                break
        for line in f:
            h.update(line.split(b' @[',1)[0].rstrip()+b'\n')
    return h.hexdigest()

def elaborate(row, d):
    spec=data['frontends'][row['dependency']]
    cmd=spec['command'].copy()
    cmd[1]='-Xmx10G'
    cmd[3]=str(HERE/'classes')+':'+str(jar)
    cmd[6]=str(d)
    r=matrix.execute(cmd,d,1200,env)
    write(d/'elaboration.json',r)
    require(r['returncode']==0 and not r['timeout'],r['stderr_tail'][:800])
    products,resources=matrix.snapshot_blackboxes(d)
    for f in ['FireSim.fir','FireSim.anno.json']:
        products[f]=matrix.digest(d/f)
    r.update(products=products,resources=resources,configs=cmd[-1].split(','),
             status='elaborated',input_schema=matrix.INPUT_SCHEMA,frontend_sha256=sha,
             target=row['case']['target'])
    write(d/'result.json',r)
    actual=inspect_inputs(d,r['target'])
    ref=D/'direct'/row['dependency']
    if not ref.exists():
        ref=Path(row['input_dir'])
    def bridges(directory):
        return Counter((x['class'],x.get('target'),x.get('widgetClass')) for x in read(directory/'FireSim.anno.json')
                       if 'MemModel' in x['class'] or 'Threading' in x['class'] or x.get('widgetClass'))
    checks=dict(hardware=hardware(d/'FireSim.fir')==hardware(ref/'FireSim.fir'),
                bridges=bridges(d)==bridges(ref),regions=actual==inspect_inputs(ref,r['target']))
    if 'Vexii' in r['target']:
        checks['rtl']=matrix.digest(D/'vex-build/rtl/VexiiRiscvTilelink.v') in products.values()
    write(d/'checks.json',checks)
    print(d.name,checks,flush=True)
    require(all(checks.values()),checks)

for i in dict.fromkeys(args.indices):
    row=copy.deepcopy(data['tests'][i])
    d=out/'inputs'/row['dependency']
    if args.prepared:
        d=args.prepared.resolve()/'inputs'/row['dependency']
        require(read(d/'result.json')['frontend_sha256']==sha,d)
        require(all(read(d/'checks.json').values()),d)
    elif not d.exists():
        elaborate(row,d)
    if args.elaborate_only:
        continue
    n,_=inspect_inputs(d,row['case']['target'])
    require(n<=row['available_bytes'] and row['requested_bytes'] in (None,n),n)
    work=out/f'test-{i:03}'
    row.update(input_dir=str(d),work=str(work))
    cmd=row['argv']
    cmd[0]=str(compiler)
    cmd[1]=str(d/'FireSim.fir')
    cmd[3]=str(d/'FireSim.anno.json')
    cmd[5]=str(work/'candidate')
    if i==32:
        cmd.append('--host-memory-id-reuse=2,7')
    r=previous['execute'](row,env)
    r.update(index=i,case=row['case'],compiler_sha256=native,actual_bytes=n,receipt=matrix.digest(d/'result.json'))
    write(work/'result.json',r)
    print(i,r['status'],flush=True)
    require(r['status']=='audited',r.get('diagnostic'))
