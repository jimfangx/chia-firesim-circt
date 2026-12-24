import json,hashlib,gzip,shutil
from pathlib import Path
ROOT=Path('/scratch/jfx/fsim-circt');REF=ROOT/'.local/config-matrix/dmi-bridge/reference';OUT=ROOT/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/DMIBridge';OUT.mkdir(parents=True,exist_ok=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):p.write_text(json.dumps(d,indent=2)+'\n')
compile_receipt=json.loads((REF/'compile.json').read_text());runs=json.loads((REF/'runs.json').read_text());assert compile_receipt['returncode']==0 and compile_receipt['inputs_unchanged'] and runs['all_invocations_finished'] and runs['inputs_unchanged']
expected=['in_bits_addr','in_bits_data','in_bits_op','in_valid','in_ready','out_bits_data','out_bits_resp','out_valid','out_ready','step_size','done','start']
records=[]
for row in runs['cases']:
 assert row['passed']
 out=REF/row['name']
 if row['expected_upstream_rejection']:
  log=(out/'generation.log').read_text();assert 'Widget.scala:128' in log and 'DMIBridge.scala:41' in log
  shutil.copyfile(out/'generation.log',OUT/'addr33-rejection.log');continue
 for name,h in row['products'].items():assert sha(out/name)==h
 lines=(out/'registers.tsv').read_text().splitlines()[1:];assert len(lines)==len(row['widths'])*12
 for i,width in enumerate(row['widths']):
  assert lines[i*12:(i+1)*12]==[f'{i}\t{width}\t{name}\t{j*4}' for j,name in enumerate(expected)]
 header=(out/'reference.const.h').read_text()
 assert header.count('registry.get_widget<loadmem_t>()')==len(row['widths'])
 assert header.count('.in_bits_addr = ')==len(row['widths'])
 assert ('true\n' if row['region'] else 'false\n') in header
 if row['memory_offset']:assert str(row['memory_offset'])+'ULL' in header
 filename=row['name']+'.v.gz';data=(out/'DMIBridgeReference.v').read_bytes();(OUT/filename).write_bytes(gzip.compress(data,mtime=0))
 copy=dict(row);copy['compressed_file']=filename;copy['compressed_sha256']=sha(OUT/filename);records.append(copy)
 for name in ['registers.tsv','reference.const.h']:
  dst=OUT/row['name']/name;dst.parent.mkdir(exist_ok=True);shutil.copyfile(out/name,dst)
sources={}
for f,h in compile_receipt['input_sha256'].items():
 p=Path(f)
 if p.suffix!='.scala':continue
 assert sha(p)==h
 dst=OUT/'source'/p.relative_to(ROOT);dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dst);sources[str(p)]={'sha256':h,'snapshot':str(dst.relative_to(OUT))}
write(OUT/'runs.json',{'all_invocations_finished':True,'inputs_unchanged':True,'cases':records,'upstream_rejection':{'address_bits':33,'file':'addr33-rejection.log','sha256':sha(OUT/'addr33-rejection.log'),'reason':'Widget.genAndAttachReg requires width <= 32-bit control bus'},'scope':'Complete unchanged original DMI widgets and actual MCRFile; generation and schema proof only, native support is separate.'})
write(OUT/'provenance.json',{'compile':compile_receipt,'runs_sha256':sha(OUT/'runs.json'),'source_snapshots':sources,'reference_builder_sha256':sha(REF/'build-original.py'),'widths':[1,7,12,32],'instance_counts':[1,2,4]})
write(REF/'verification.json',{'passed':True,'positive_cases':len(records),'original_widget_instances':sum(len(r['widths']) for r in records),'expected_source_rejections':1,'register_schemas_checked':sum(len(r['widths']) for r in records),'frozen_runs':str(OUT/'runs.json'),'frozen_runs_sha256':sha(OUT/'runs.json'),'native_support_verified':False,'full_matrix_complete':False})
print('Verified six original cases, ten instance schemas, headers and upstream 33-bit rejection; froze six RTL oracles.')
