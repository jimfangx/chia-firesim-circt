from pathlib import Path
import hashlib,itertools,json
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;matrix_out=root/'.local/config-matrix/gcd-hls-busy-recovery-20261122'
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
launch=load(matrix_out/'launch.json');first=load(matrix_out/'verification-first6.json');assert first['status']=='passed' and first['verified_cells']==6
phase=next(p for p in launch['phases'] if p['name']=='first6');assert phase['fully_verified'] and phase['native_returncode']==phase['sdk_returncode']==0
assert first['activation']=={'nonempty_assertion_cells':6,'nonempty_csv_cells':2,'nonempty_counter_printf_cells':2}
compiler=load(out/'compiler.json');assert D(compiler['path'])==compiler['sha256']==launch['compiler']['sha256']
expected=set(itertools.product(['f2','vitis'],['','WithAutoCounter','WithAutoCounterPrintf']));seen=set();rows=[]
pins={str(p):D(p) for p in [Path(__file__),matrix_out/'verification-first6.json',matrix_out/'summary-first6.json',matrix_out/'sdk-first6.json',out/'compiler.json']}
for p in matrix_out.glob('rows/*/result.json'):
 r=load(p);s=r['settings']
 if s['memory']!='FRFCFS16GBQuadRank' or s['asserts']!='WithSynthAsserts':continue
 key=(r['platform'],s['counter']);assert key in expected and key not in seen;seen.add(key)
 assert r['status']=='compiled' and r['returncode']==0 and r['compiler_sha256']==compiler['sha256']
 candidate=p.parent/'candidate';assert all(D(candidate/n)==h for n,h in r['products'].items());src=Path(r['input_dir']);assert all(D(src/n)==h for n,h in r['inputs'].items())
 final=candidate/('post-fame-vitis-platform-all.json' if r['platform']=='vitis' else 'post-fame-control-master-all.json')
 bridges=[a for a in load(final) if 'widgetClass' in a];fased=[a for a in bridges if a['widgetClass']=='midas.models.FASEDMemoryTimingModel'];assert len(fased)==1
 original_clock={'divisor':2,'multiplier':1,'name':'uart_clock,clock_500.0MHz'};assert fased[0]['clockInfo']==original_clock
 selected=[a for a in bridges if a['widgetClass'] in ['midas.widgets.AutoCounterBridgeModule','midas.widgets.PrintBridgeModule']]
 if s['counter']:
  assert len(selected)==1 and selected[0]['clockInfo']==original_clock
  assert selected[0]['widgetClass']==('midas.widgets.AutoCounterBridgeModule' if s['counter']=='WithAutoCounter' else 'midas.widgets.PrintBridgeModule')
 else:assert not selected
 runtime=matrix_out/'sdk'/r['row_id']/'result.json';sdk=load(runtime);assert sdk['returncode']==0 and sdk['compiler_receipt_sha256']==D(p) and all(D(f)==h for f,h in sdk['input_sha256'].items())
 rows.append({'platform':r['platform'],'counter':s['counter'],'row_id':r['row_id'],'actual_observer_clock':original_clock if selected else None,'receipt_sha256':D(p),'sdk_receipt_sha256':D(runtime),'final_clock_metadata_sha256':D(final)})
 for f in [p,runtime,final]:pins[str(f)]=D(f)
 if key==('f2','WithAutoCounter'):
  previous=root/'.local/config-matrix/hls-external-dependencies-20261122';old=load(previous/'whole-counter-result.json');assert old['status']=='compiled' and set(old['products'])==set(r['products'])
  same=[]
  for n,h in r['products'].items():
   if n=='firrtl_black_box_resource_files.f':
    before=(previous/'whole-counter'/n).read_text();prefix=str(previous/'whole-counter')+'/';lines=before.splitlines(keepends=True);assert lines and all(l.startswith(prefix) for l in lines);assert (candidate/n).read_text()==''.join(str(candidate)+'/'+l[len(prefix):] for l in lines)
   else:assert old['products'][n]==D(previous/'whole-counter'/n)==h,n;same.append(n)
  prototype_identity={'before_compiler':old['compiler']['sha256'],'after_compiler':compiler['sha256'],'same_native_products':same,'only_resource_manifest_change':'Exact output directory prefix'};pins[str(previous/'whole-counter-result.json')]=D(previous/'whole-counter-result.json')
assert seen==expected and len(rows)==6 and all(D(f)==h for f,h in pins.items())
record={'status':'passed','compiler':compiler,'verified_recovered_cells':6,'actual_csv_cells':2,'actual_printf_cells':2,'actual_assertion_cells':6,'correct_original_half_rate_observer_clock_cells':4,'baseline_prototype_product_identity':prototype_identity,'rows':rows,'input_sha256':pins,'scope':'All six original source-preserving HLS modes across F2/Vitis recovered with actual SDK/resources and genuine nonempty busy event. Counter clocks independently checked against original peripheral/FASED half-rate clock domain in final simulator metadata. New model-boundary catalogue integration preserves complete whole-target F2 CSV+assert native products against first source-set implementation, apart from resource-list directory relocation. Full168memory-mode sweep remains live and other target/options/platforms remain incomplete.','full_matrix_complete':False}
(out/'recovery-six-verification.json').write_text(json.dumps(record,indent=2)+'\n');print('Recovered HLS6 + actual CSV/printf/asserts + SDK + original half-rate clock + whole-product identity verified',flush=True)
