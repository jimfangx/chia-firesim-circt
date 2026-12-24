from pathlib import Path
import json,shlex,subprocess,sys,time
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
source=out/'inputs';observer=json.loads((source/'observer-receipt.json').read_text());assert observer['status']=='passed' and observer['module_definitions_byte_identical'] and observer['new_source_printf_selections']==9 and observer['imported_source_assertion_operations']==72
assert all(matrix.digest(p)==h for p,h in observer['source_input_sha256'].items())
compiler=json.loads((root/'.local/config-matrix/comb-dependency-stack-20261122/compiler.json').read_text());assert matrix.digest(compiler['path'])==compiler['sha256']
plans=[('csv-f2','f2','WithAutoCounter_BaseF2Config',True,False,False),('printf-f2','f2','WithPrintfSynthesis_BaseF2Config',False,True,False),('counter-printf-asserts-f2','f2','WithAutoCounterPrintf_WithSynthAsserts_BaseF2Config',False,True,True),('csv-printf-asserts-vitis','vitis','WithAutoCounter_WithSynthAsserts_WithPrintfSynthesis_BaseVitisConfig',True,True,True)]
pins={str(p):matrix.digest(p) for p in [Path(__file__),source/'FireSim.fir',source/'FireSim.anno.json',source/'observer-receipt.json',Path(compiler['path']),root/'automation/config_matrix/unit_test_observers.py',root/'automation/config_matrix/verify_blackboxes.py']}
record={'compiler':compiler,'input_sha256':pins,'cases':[],'all_invocations_finished':False,'scope':'Four real observer-annotated originalECC unit-test feature profiles. Original module definitions byte-identical, embedded/sidecar annotation mirrors updated together; source success-high cycle event and9actual source PrintFOp selections;72original assertions retained;81source printf declarations recorded. Actual nonempty CSV/print/assert hosts, complete native/SDK/resource checks required; compiler flag names alone are not passes. Full matrix remains incomplete.','full_matrix_complete':False}
def save():
 assert all(matrix.digest(p)==h for p,h in pins.items());matrix.write_json(out/'results.json',record)
save()
for name,platform,profile,csv,prints,asserts in plans:
 dest=out/name;assert not dest.exists();cmd=[compiler['path'],str(source/'FireSim.fir'),'--annotation-file',str(source/'FireSim.anno.json'),'--output-dir',str(dest),'--compile-baseline','--platform-config',profile,'--output-filename-base','FireSim-generated'];print('OriginalECC actual observer features starting',name,flush=True);start=time.monotonic()
 with (out/(name+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 products,error=matrix.complete_files(dest,platform) if not r.returncode else ({},'native failed')
 entry={'name':name,'platform':platform,'profile':profile,'command':cmd,'native_returncode':r.returncode,'seconds':round(time.monotonic()-start,3),'products':products,'output_error':error,'expected_csv':csv,'expected_prints':prints,'expected_asserts':asserts,'status':'compiled' if not r.returncode and not error else 'native_failed'}
 if entry['status']=='compiled':
  debug=json.loads((dest/'post-debug-synthesis-all.json').read_text());bridges=[a for a in debug if 'widgetClass' in a]
  counts={k:sum(a['widgetClass']==k for a in bridges) for k in ['midas.widgets.AutoCounterBridgeModule','midas.widgets.PrintBridgeModule','midas.widgets.AssertBridgeModule']};entry['actual_bridge_counts']=counts
  assert bool(counts['midas.widgets.AutoCounterBridgeModule'])==csv and bool(counts['midas.widgets.PrintBridgeModule'])==prints and bool(counts['midas.widgets.AssertBridgeModule'])==asserts,counts
  if csv:assert any('configmatrix_unit_success_cycles' in json.dumps(a) for a in bridges if a['widgetClass']=='midas.widgets.AutoCounterBridgeModule')
  if prints:assert any(a.get('widgetConstructorKey',{}).get('printFormats') or a.get('widgetConstructorKey',{}).get('printFormatStrings') or 'Started UnitTest' in json.dumps(a) for a in bridges if a['widgetClass']=='midas.widgets.PrintBridgeModule')
  resource=audit(source/'FireSim.fir',source/'FireSim.anno.json',dest);assert resource['status']=='passed',resource['errors'];entry['resource_audit']=resource
  probe=out/(name+'-sdk.cpp');probe.write_bytes((root/'.local/config-matrix/lbp32/header-probe.cc').read_bytes());dep=probe.with_suffix('.d')
  sdk=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check','-I'+str(dest),'-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/include'),str(probe)]
  with probe.with_suffix('.log').open('w') as log:s=subprocess.run(sdk,cwd=root,stdout=log,stderr=subprocess.STDOUT)
  entry.update(sdk_command=sdk,sdk_returncode=s.returncode)
  if not s.returncode:
   dependencies=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);entry['sdk_input_sha256']={str(Path(p).resolve()):matrix.digest(p) for p in dependencies}
  else:entry['status']='sdk_failed'
 record['cases'].append(entry);save();print('Actual originalECC observer feature terminal',name,entry['status'],flush=True)
record['all_invocations_finished']=True;save()
