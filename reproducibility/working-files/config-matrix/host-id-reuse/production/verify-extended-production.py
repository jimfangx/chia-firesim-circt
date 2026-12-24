from pathlib import Path
import collections,hashlib,json,re,subprocess,shlex,sys
r=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent;sys.path.insert(0,str(r/'automation/config_matrix'));import matrix
h=matrix.digest;compiler=json.loads((w/'compiler.json').read_text());assert h(compiler['path'])==compiler['sha256'];cached_path=w/'extended-production-verification.json';cached=json.loads(cached_path.read_text())if cached_path.exists()else {};cache={d['case']:d for d in cached.get('cases',[])};rows=[]
for name in ['vcu118-replays', 'other-replays', 'instrumented-replays']:
 receipt=w/(name+'.json');data=json.loads(receipt.read_text());assert data['compiler']==compiler and data['all_invocations_finished']
 for index,row in enumerate(data['cases']):
  assert row['returncode']==0 and not row['error'];rows.append((str(receipt)+'#'+str(index),row,h(receipt)))
nomem_receipt=w/'nomem-unused-setting.json';nomem=json.loads(nomem_receipt.read_text());assert nomem['passed'] and nomem['compiler']==compiler
baseline=json.loads(Path(nomem['source_receipt']).read_text());assert baseline['status']=='compiled' and h(nomem['source_receipt'])==nomem['source_receipt_sha256']
rows.append((nomem['source_receipt'],baseline,h(nomem['source_receipt'])))
nomem['input_sha256']={str(Path(baseline['input_dir'])/name):value for name,value in baseline['inputs'].items()};rows.append((str(nomem_receipt),nomem,h(nomem_receipt)))
sys.path.insert(0,str(r/'sims/firesim/sim/goldengate-circt/test/Transforms'));import HostMemoryCrossbarRTLTest as rtl
for scope in ['host-id-reuse-runner-check-20261120', 'host-id-reuse-platforms-20261120']:
 for receipt in sorted((r/'.local/config-matrix'/scope).glob('rows/*/result.json')):
  row=json.loads(receipt.read_text())
  if row['status']=='compiled':
   assert row['compiler_sha256']==compiler['sha256'];rows.append((str(receipt),row,h(receipt)))
proof=[]
for key,row,receipt_hash in rows:
 command=row['command'];assert h(command[0])==compiler['sha256'];directory=Path(command[command.index('--output-dir')+1]);products,error=matrix.complete_files(directory,row['platform']);assert not error and products==row['products']
 expected_inputs=row.get('input_sha256')or{str(Path(row['input_dir'])/name):v for name,v in row['inputs'].items()};assert all(h(p)==v for p,v in expected_inputs.items())
 prior=cache.get(key)
 if prior and prior['products']==products and all(h(p)==v for p,v in prior['sdk_input_sha256'].items()):
  prior['receipt_sha256']=receipt_hash;proof.append(prior);continue
 annotation=Path(command[command.index('--annotation-file')+1]);source=json.loads(annotation.read_text());extracted=json.loads((directory/'post-bridge-extraction-all.json').read_text())
 def constructors(items):return collections.Counter(json.dumps((d['widgetClass'],d.get('widgetConstructorKey')),sort_keys=True)for d in items if 'widgetClass'in d)
 assert not(constructors(source)-constructors(extracted)),key
 keys=[d['widgetConstructorKey']for d in source if d.get('widgetClass')=='midas.models.FASEDMemoryTimingModel'];n=len(keys)
 bits=36 if '64GB'in row.get('settings',{}).get('memory','')else 34;reference=w.parent.parent/f'banked-llc/programming-reference/{bits}/catalogue.json';schema=json.loads(reference.read_text()) if n else []
 header=(directory/'FireSim-generated.const.h').read_text();settings=row.get('settings',{});instrumentation={}
 if settings.get('counter')=='WithAutoCounter':
  assert 'new autocounter_t('in header and 'feature_domain0_cycles'in header;instrumentation['nonempty_csv_counter_driver']=True
 if settings.get('counter')=='WithAutoCounterPrintf':
  assert '[AutoCounter]'in header and 'feature_domain0_cycles'in header;instrumentation['nonempty_printf_counter_driver']=True
 if settings.get('asserts')=='WithSynthAsserts':
  assert 'new synthesized_assertions_t('in header;instrumentation['synthesized_assertion_driver']=True
 if settings.get('prints')=='WithPrintfSynthesis':
  assert 'std::make_unique<synthesized_prints_t>'in header and 'registry.add_widget(goldengate_print::make_print_bridge_'in header and '[CIRCT_FEATURE]'in header;instrumentation['nonempty_synthesized_print_driver']=True
 sections=re.findall(r'new FASEDMemoryTimingModel\((.*?)\n#endif',header,re.S);assert len(sections)==n,(key,len(sections),n)
 for section in sections:
  pairs=re.findall(r'\{ std::string\("([^"]+)"\), (\d+)U \}',section);base=int(pairs[0][1]);wanted=[(d['name'],str(base+d['offset']))for d in schema];wanted +=[(d['name'],str(base+d['offset']))for d in schema if d['properties']['writeable']];assert pairs==wanted,(key,pairs,wanted)
 sv=(directory/'FireSim-generated.sv').read_text();clean=re.sub(r'//[^\n]*','',sv);reuse={}
 if n:
  source_width=(sum(1<<k['axi4Widths']['idBits'] for k in keys)).bit_length()
  flag=next(arg.split('=',1)[1] for arg in command if arg.startswith('--host-memory-id-reuse='));indexed,cap=map(int,flag.split(','))
  helpers=re.findall(r'^module (GGHostXbarIDReuse(?:_\d+)?)\(',sv,re.M);assert helpers
  for helper in helpers:
   ports=rtl.ports(rtl.module(clean,helper))
   for channel in ['aw','ar','b','r']:
    assert ports[f'source_{channel}_bits_id'][1]==source_width,(key,helper,source_width)
    assert ports[f'sink_{channel}_bits_id'][1]==max(1,indexed),(key,helper,indexed)
  top=re.findall(r'^module (\w+)',sv,re.M)[-1];physical={k:v[1] for k,v in rtl.ports(rtl.module(clean,top)).items() if re.fullmatch(r'(?:(?:io_slave_\d+|m_axi_gmem\d*)_(?:aw|ar|b|r)(?:_bits)?_id|host_mem_\d+_(?:aw|ar|b|r)id)',k)}
  assert physical and set(physical.values())=={6 if row['platform']=='vcu118' else 16},(key,top,physical)
  reuse=dict(source_id_bits=source_width,indexed_id_bits=indexed,max_flight=cap,helpers=helpers,physical_id_widths=physical)
 else:assert 'module GGHostXbarIDReuse('not in sv
 metadata=re.findall(r'^module (GGFASEDLLCMetadata_Bank[01](?:_\d+)?)\(',sv,re.M);assert len(metadata)==n*2,(key,metadata,n)
 mmio=re.findall(r'^module GGFASEDFRFCFSMMIO(?:_\d+)?\(.*?^endmodule',sv,re.S|re.M);assert len(mmio)==n and all(re.search(r"llc_setBits <= 32'hB;",m)for m in mmio)
 origins=json.loads((directory/'FireSim-generated.memory-origins.json').read_text());binding=origins['binding'];assert hashlib.sha256((directory/'FireSim-generated.sv').read_bytes()[:binding['bytes']]).hexdigest()==binding['sha256']
 sdk=w/('sdk-'+hashlib.sha256(key.encode()).hexdigest()[:16]+'.cpp');sdk.write_text((r/'.local/config-matrix/lbp32/header-probe.cc').read_text());dep=sdk.with_suffix('.d');cmd=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check','-I'+str(directory),'-I'+str(r/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(r/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(r/'.conda-env/include'),str(sdk)]
 result=subprocess.run(cmd,capture_output=True,text=True);sdk.with_suffix('.log').write_text(result.stdout+result.stderr);assert result.returncode==0,result.stderr[-3000:]
 deps=shlex.split(dep.read_text().replace('\\\n',' ').split(':',1)[1]);inputs={str(Path(p).resolve()):h(p)for p in deps}
 record={'case':key,'receipt_sha256':receipt_hash,'target':row['target'],'platform':row['platform'],'size_bits':bits,'products':products,'source_constructor_count':n,'instrumentation':instrumentation,'source_constructors_retained':True,'source_register_catalogue_sha256':h(reference) if n else None,'registers_per_model':68 if n else 0,'host_id_reuse':reuse,'metadata_banks':metadata,'actual_set_bits_default':11 if n else None,'memory_origin_bound_to_sv':True,'sdk_command':cmd,'sdk_input_sha256':inputs};proof.append(record);print('Host ID reuse production and actual SDK verified',row['target'],row['platform'],bits,flush=True)
 matrix.write_json(cached_path,{'passed':True,'compiler_sha256':compiler['sha256'],'scope':'Host ID reuse production compiles, preserved constructors and physical ABI, banked programming schema and actual SDK headers. Entire matrix remains incomplete.','cases':proof})
matrix.write_json(cached_path,{'passed':True,'compiler_sha256':compiler['sha256'],'scope':'Host ID reuse production compiles, preserved constructors and physical ABI, banked programming schema and actual SDK headers. Entire matrix remains incomplete.','cases':proof})
print('Completed production/SDK cases',len(proof),flush=True)
