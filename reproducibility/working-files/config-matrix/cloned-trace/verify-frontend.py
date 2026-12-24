from pathlib import Path
import datetime,hashlib,json,shutil,sys
r=Path.cwd();w=r/'.local/config-matrix/cloned-trace';sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=json.loads((w/'frontend-build.json').read_text());assert len(build['class_sha256'])==6 and build['unchanged_entries_verified']==56456 and sha(build['frontend'])==build['frontend_sha256'];assert sha(build['base'])==build['base_sha256'];assert json.loads((w/'selected-parameters.json').read_text())['returncode']==0
source=r/'generators/chipyard/src/main/scala/config/fragments/TileFragments.scala';scalac=json.loads((w/'scalac.json').read_text());assert scalac['returncode']==0 and scalac['source_sha256'][str(source)]==sha(source)
old=json.loads((r/'.local/config-matrix/multi-tsi/catalog/inventory.json').read_text());assert old['sources'][str(source.relative_to(r))]==sha(w/'TileFragments.before.scala')
inputs=[next((w/'corigine/inputs').glob('*/result.json')),w/'v4-elaboration/result.json'];rows=[]
for receipt in inputs:
 result=json.loads(receipt.read_text());assert result['returncode']==0 and result['status']=='elaborated'
 for name,digest in result['products'].items():assert sha(receipt.parent/name)==digest
 assert matrix.adaptation_error(receipt.parent) is None
 annotations=json.loads((receipt.parent/'FireSim.frontend.anno.json').read_text());traces=[x for x in annotations if x.get('widgetClass','').endswith('TracerVBridgeModule')];assert len(traces)==64
 constructors=[x['widgetConstructorKey'] for x in traces];assert all(x==constructors[0] for x in constructors) and constructors[0]['wdataWidth']==64
 suffix='f395ef7fc9fa2f53c8340e34bfb2c7b9ef34f6074e34327e32e303aac49bc21b' if result['target'].endswith('V3Config') else 'a98bdfd7d011dd7e5dbb7f41fa974cc9ef68107a153468bf7373f2f27feab6c4'
 before=r/'.local/config-matrix/baseline-corigine-cva6-current/inputs'/suffix/'stderr.log';assert 'Left Record missing field (wdata)' in before.read_text()
 rows.append(dict(target=result['target'],receipt=str(receipt),receipt_sha256=sha(receipt),prior_failure=str(before),prior_failure_sha256=sha(before),trace_bridges=64,constructor=constructors[0],firrtl_bytes=(receipt.parent/'FireSim.fir').stat().st_size,seconds=result['seconds']))
epoch=w/'epochs'/build['frontend_sha256'];epoch.mkdir(parents=True,exist_ok=False);files=[]
paths=[source,w/'TileFragments.before.scala',w/'CheckClonedTrace.scala',w/'check-parameters.py',w/'build-frontend.py',w/'check-v4-elaboration.py',Path(__file__),w/'scalac.json',w/'parameter-verification.json',w/'frontend-build.json',w/'selected-parameters.json']+list((w/'selected-classes').rglob('*.class'))
for p in paths:
 dest=epoch/'files'/p.relative_to(r);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest);assert sha(dest)==sha(p);files.append(dict(original=str(p),snapshot=str(dest),sha256=sha(p)))
(epoch/'manifest.json').write_text(json.dumps(dict(files=files,immutable_frontend=build['frontend'],frontend_sha256=build['frontend_sha256']),indent=2)+'\n')
proof=dict(passed=True,scope='Recursive trace enable/disable configuration fix for clone tiles. Both complete 64-core BOOM targets elaborate with 64 matching 64-bit-wdata TracerV constructors. Complete native compilation and all-platform coverage remain separate.',source_sha256=sha(source),original_source_sha256=sha(w/'TileFragments.before.scala'),frontend_sha256=build['frontend_sha256'],unchanged_frontend_entries=56456,replaced_frontend_classes=6,source_parameter_configurations=5,full_elaborations=rows,source_class_archive=str(epoch/'manifest.json'),source_class_archive_sha256=sha(epoch/'manifest.json'),complete_native_compilation_verified=False,full_matrix_complete=False,limitations=['Parameter string forms normalize JVM identity/Lambda-address suffixes; factory closure semantics are not independently established by that check.','The previous frontend/compiler surveys retain their original failure receipts; these corrected frontend results are a separate epoch.'],evidence_sha256={str(p):sha(p) for p in [w/'scalac.json',w/'parameter-verification.json',w/'frontend-build.json',w/'selected-parameters.json',Path(__file__)]},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'frontend-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Cloned trace frontend verified:',len(rows),'complete targets, 64 trace bridges each; source/class archive',epoch,flush=True)
