from pathlib import Path
import hashlib,json,shutil,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
compiler=load(out/'compiler.json');assert D(compiler['path'])==compiler['sha256']
fixture=out/'direct-protocol';assert load(fixture/'verification.json')['status']=='passed'
fir=fixture/'probe.fir';original=load(fixture/'probe.anno.json');rows=[]
for name in ['changed-helper','missing-helper','extra-file','duplicate-basename','reordered-valid']:
 dest=out/'source-contract-checks'/name;dest.mkdir(parents=True);(dest/'probe.fir').write_bytes(fir.read_bytes());annotations=load(fixture/'probe.anno.json')
 paths=[a for a in annotations if a.get('class')=='firrtl.transforms.BlackBoxPathAnno'];assert len(paths)==2
 for a in paths:
  src=Path(a['path']);copy=dest/src.name;shutil.copy2(src,copy);a['path']=str(copy)
 helper=next(a for a in paths if 'flow_control_loop_pipe' in a['path'])
 if name=='changed-helper':
  p=Path(helper['path']);p.write_bytes(p.read_bytes()+b'\n// Source identity must invalidate this contract.\n')
 if name=='missing-helper':annotations.remove(helper)
 if name=='extra-file':
  extra=dest/'Extra.v';extra.write_text('module Extra; endmodule\n');annotations.append(dict(helper,path=str(extra)))
 if name=='duplicate-basename':
  extra=dest/'other'/Path(helper['path']).name;extra.parent.mkdir();shutil.copy2(helper['path'],extra);annotations.append(dict(helper,path=str(extra)))
 if name=='reordered-valid':
  indices=[i for i,a in enumerate(annotations) if a.get('class')=='firrtl.transforms.BlackBoxPathAnno'];assert len(indices)==2
  annotations[indices[0]],annotations[indices[1]]=annotations[indices[1]],annotations[indices[0]]
 anno=dest/'probe.anno.json';anno.write_text(json.dumps(annotations,indent=2)+'\n')
 inputs={str(p):D(p) for p in dest.rglob('*') if p.is_file()};native=dest/'native';cmd=[compiler['path'],str(dest/'probe.fir'),'--annotation-file',str(anno),'--output-dir',str(native),'--rewrite-fame-model-graph-boundary']
 with (dest/'compile.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 text=(dest/'compile.log').read_text()
 if name=='reordered-valid':
  assert r.returncode==0,text
  assert D(native/'post-fame-model-graph-boundary.sv')==D(fixture/'native/post-fame-model-graph-boundary.sv')
 else:
  assert r.returncode!=0 and 'unresolved' in text and 'HLSGCDAccelBlackBox' in text,text
 assert all(D(p)==h for p,h in inputs.items())
 rows.append({'name':name,'command':cmd,'returncode':r.returncode,'expected_result_verified':True,'input_sha256':inputs,'log_sha256':D(dest/'compile.log')})
result={'status':'passed','compiler':compiler,'checks':rows,'scope':'Native actual original direct HLS boundary selects its catalogue only for the complete exact top/helper sources. Changed/missing/extra/ambiguous same-basename helpers retain opaque-blackbox rejection. Reordered original annotations produce identical native hardware. Source and clock semantics are validated separately by direct protocol test.','full_matrix_complete':False}
(out/'contract-negatives.json').write_text(json.dumps(result,indent=2)+'\n');print('Actual HLS native source binding: four opaque rejections + reorder hardware identity passed',flush=True)
