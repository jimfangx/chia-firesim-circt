from pathlib import Path
import sys,json,subprocess,shutil,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'automation/config_matrix'));import verify_blackboxes as base
import verify_resource_headers as revised
D=base.digest;load=lambda p:json.loads(Path(p).read_text());assert load(out/'native-export.json')['returncode']==0;candidate=out/'candidate';source=out/'source.fir';annos=out/'source.anno.json';pins={str(p):D(p) for p in [Path(__file__),out/'native-export.json',out/'fixture.mlir',source,annos,Path(base.__file__),Path(revised.__file__)]};old=base.audit(source,annos,candidate);assert old['status']=='resource_gap';assert {e['file'] for e in old['errors']}=={'offset.vh','extra.svh','helper.h'};positive=revised.audit(source,annos,candidate);assert positive['status']=='passed' and len(positive['header_only_resources'])==3
checks=[]
commands=[('verilator',[str(root/'.conda-env/bin/verilator'),'--lint-only','--top-module','HeaderProbe','-Wno-fatal','-I'+str(candidate),str(candidate/'FireSim-generated.sv'),str(candidate/'header_bb.sv')]),('cxx',['/usr/bin/c++','-std=c++17','-fsyntax-only','-I'+str(candidate),str(candidate/'helper.cpp')])]
for name,cmd in commands:
 r=subprocess.run(cmd,cwd=root,capture_output=True,text=True);(out/(name+'.log')).write_text(r.stdout+r.stderr);checks.append({'name':name,'command':cmd,'returncode':r.returncode});assert r.returncode==0,r.stderr
negative=[]
for name in ['missing_header','changed_header','missing_unit','duplicate_unit','escaping_header']:
 dest=out/name;dest.mkdir(exist_ok=False)
 for n in ['FireSim-generated.sv','header_bb.sv','helper.cpp','offset.vh','extra.svh','helper.h','custom.mems.conf']:shutil.copy2(candidate/n,dest/n)
 listing=dest/'firrtl_black_box_resource_files.f';units=['header_bb.sv','helper.cpp','custom.mems.conf'];listing.write_text(''.join(str(dest/n)+'\n' for n in units))
 if name=='missing_header':(dest/'offset.vh').unlink()
 elif name=='changed_header':(dest/'helper.h').write_text((dest/'helper.h').read_text().replace('return 8','return 9'))
 elif name=='missing_unit':listing.write_text(str(dest/'helper.cpp')+'\n'+str(dest/'custom.mems.conf')+'\n')
 elif name=='duplicate_unit':listing.write_text(listing.read_text()+str(dest/'helper.cpp')+'\n')
 elif name=='escaping_header':
  (dest/'offset.vh').unlink();(dest/'offset.vh').symlink_to(candidate/'offset.vh')
 result=revised.audit(source,annos,dest);assert result['status']=='resource_gap',name;negative.append({'name':name,'errors':result['errors']});(dest/'verification.json').write_text(json.dumps(result,indent=2)+'\n')
assert all(D(p)==h for p,h in pins.items());record={'status':'passed_actual_native_header_export_include_compiles_and_fault_controls','input_sha256':pins,'original_auditor_errors':old['errors'],'native_header_resources':positive['header_only_resources'],'positive_resource_audit':positive,'consumer_checks':checks,'negative_controls':negative,'scope':'Actual linked CIRCT1.75 pipeline exports headers beside SV/C++ units while intentionally omitting headers from the compilation-unit list. Actual Verilator and C++ consumers resolve both kinds of includes. Missing/changed/escaping headers and missing/duplicate compilation units remain failures. Does not establish full Radiance include closure or FPGA correctness.','full_matrix_complete':False};(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],flush=True)
