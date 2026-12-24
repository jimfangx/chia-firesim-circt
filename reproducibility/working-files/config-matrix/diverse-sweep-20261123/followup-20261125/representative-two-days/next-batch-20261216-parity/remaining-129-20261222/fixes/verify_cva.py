from retry import *
base=LOCAL/'cva6-blackbox'
for size in (4,8):
 work=D/f'cva{size}'
 probe=work/'fame-probe'
 for kind in ['valid','mixed','other','stale']:
  out=work/kind
  out.mkdir(exist_ok=True)
  source=probe/'probe.fir'
  annotations=base/'stock/fame-probe/probe.anno.json'
  if kind in ['mixed','other']:
   original=source.read_text()
   modified=original.replace('BHT_ENTRIES = 16','BHT_ENTRIES = 32') if kind=='other' else original.replace('EXEC_REG_SZ_0 = '+str(size<<30),'EXEC_REG_SZ_0 = '+str((12-size)<<30))
   assert modified!=original
   source=out/'probe.fir'
   source.write_text(modified)
  if kind=='stale':
   a=read(annotations)
   for x in a:
    if 'path' in x:
     stale=out/'stale.sv'
     stale.write_bytes(Path(x['path']).read_bytes()+b'\n// changed\n')
     x['path']=str(stale)
   annotations=out/'probe.anno.json'
   write(annotations,a)
  r=matrix.execute([str(D/'goldengate-circt'),str(source),'--annotation-file',str(annotations),'--output-dir',str(out),'--rewrite-fame-model-graph-boundary'],out,60,env)
  write(out/'result.json',r)
  rtl=out/'post-fame-model-graph-boundary.sv'
  print(size,kind,r['returncode'],r['stderr_tail'][-140:])
  if kind=='valid':
   assert r['returncode']==0 and rtl.read_bytes()==(probe/'native.sv').read_bytes()
  else:
   assert r['returncode']==1 and 'unresolved combinational dependencies' in r['stderr_tail'] and not rtl.exists()
