from pathlib import Path
import json,subprocess,sys,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));from verify_blackboxes import audit
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
checker=root/'.local/config-matrix/debug-rob-frontend-v2-20261122/check-core-fidelity.py';originals={load(p)['target']:p.parent/'FireSim.fir' for p in (root/'.local/config-matrix/current-frontend-debugrob-eligibility-20261120/inputs').glob('*/result.json')}
sdk=load(out/'sdk/verification.json');assert sdk['status']=='passed' and sdk['verified_rows']==4 and not sdk['selection_complete']
rows=[];pins={str(p):D(p) for p in [Path(__file__),checker,out/'sdk/verification.json',out/'launch.json']}
for f in sorted(out.glob('rows/*/result.json')):
 row=load(f)
 if row['status']!='compiled':continue
 name=row['target'].rsplit('.',1)[-1];dest=out/'source-fidelity'/name;dest.mkdir(parents=True,exist_ok=False);source=Path(row['input_dir']);old=originals[row['target']];new=source/'FireSim.fir'
 text=checker.read_text();start=text.index("old=root/");end=text.index('def bodies',start);text=text[:start]+'old=Path('+repr(str(old))+')\nnew=Path('+repr(str(new))+')\n'+text[end:]
 (dest/'check.py').write_text(text)
 with (dest/'check.log').open('w') as log:r=subprocess.run(['python3',str(dest/'check.py')],cwd=root,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0,(name,(dest/'check.log').read_text());core=load(dest/'core-fidelity.json')
 closure=audit(source/'FireSim.fir',source/'FireSim.anno.json',f.parent/'candidate');assert closure['status']=='passed',closure['errors']
 anno=load(source/'FireSim.anno.json');key=next(a['widgetConstructorKey'] for a in anno if a.get('widgetClass')=='midas.widgets.PeekPokeBridgeModule');fields={a['name']:a['fieldWidth'] for a in key['peeks']+key['pokes']}
 meta_files=list(source.glob('*.debugrob.json'));assert len(meta_files)==1;meta=load(meta_files[0]);assert meta['trace_width']==774 and meta['step_clock']=='fastest_reference'
 for endpoint in meta['endpoints']:
  assert fields[endpoint['request']]==endpoint['request_width']
  if endpoint['response']:assert fields[endpoint['response']]==endpoint['response_width']==774
 assert all(not n.startswith('DebugROB') for n in closure['active_source_external_modules'])
 rt=out/'sdk'/row['row_id']/'result.json';sr=load(rt);assert sr['returncode']==0 and sr['compiler_receipt_sha256']==D(f)
 rows.append({'target':row['target'],'row_id':row['row_id'],'native_receipt_sha256':D(f),'sdk_receipt_sha256':D(rt),'source_fidelity_receipt':str(dest/'core-fidelity.json'),'source_fidelity_sha256':D(dest/'core-fidelity.json'),'unchanged_nonadapter_definitions':core['identical_nonadapter_definitions'],'source_fidelity_normalizations':['exact adapter instance and module renaming','BlackBox io flattening','pop helper wire renaming','nine-field expansion of equivalent aggregate pop-result connect'],'endpoints':meta['endpoints'],'resource_audit':closure,'metadata_sha256':D(meta_files[0])})
 assert all(D(p)==h for p,h in pins.items())
 record={'status':'passed_selected_four_native_sdk_resources_nonadapter_fidelity','compiler_sha256':row['compiler_sha256'],'input_sha256':pins,'rows':rows,'verified_cells':len(rows),'scope':'Four successful original Shuttle DebugROB F2 cells on immutable first wiring compiler f2a99. Whole DigitalTop nonadapter definitions retained under explicit adapter-reference/bulk-connect normalization. Metadata and resource/SDK checks passed. Original MINV Rocket remains failed at conditional FPU export. Source-shim/native transport/full runtime equivalence and actual driver integration remain pending. This is not five-target or complete FireSim support.','full_matrix_complete':False}
 (out/'four-compiled-verification.json').write_text(json.dumps(record,indent=2)+'\n')
 print('Original source-backed DebugROB native+SDK+resources+nonadapter fidelity',name,flush=True)
assert len(rows)==4
