from pathlib import Path
import collections, hashlib, json, re, subprocess
base=Path('/scratch/jfx/fsim-circt');work=base/'.local/config-matrix/fcfs-llc'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
previous=work/'current-production-verification.json'
cache={r['receipt']:r for r in json.loads(previous.read_text())['rows']} if previous.exists() else {}
source_rows=json.loads((work/'native-catalogue.json').read_text())
rows=[]
paths=[p for scope in ['relative-rtl-native','fcfs-llc-no-dram'] for p in (base/'.local/config-matrix'/scope/'rows').glob('*/result.json')]
for p in sorted(paths):
 d=json.loads(p.read_text());assert d['status']=='compiled',str(p)
 candidate=p.parent/'candidate'
 for name,h in d['products'].items():assert sha(candidate/name)==h,name
 if str(p) in cache:
  assert cache[str(p)]['receipt_sha256']==sha(p)
  rows.append(cache[str(p)]);continue
 source=json.loads((Path(d['input_dir'])/'FireSim.anno.json').read_text())
 extracted=json.loads((candidate/'post-bridge-extraction-all.json').read_text())
 def constructors(xs):return collections.Counter(json.dumps((a['widgetClass'],a.get('widgetConstructorKey')),sort_keys=True) for a in xs if 'widgetClass' in a)
 assert not (constructors(source)-constructors(extracted)),str(p)
 fased=[a['widgetConstructorKey'] for a in source if a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel']
 if fased:
  assert len(fased)==1
  key=fased[0];e=key['axi4Edge'];a=key['axi4Widths'];effective=min(16,e['maxFlight'])
  sv=(candidate/'FireSim-generated.sv').read_text();hdr=(candidate/'FireSim-generated.const.h').read_text()
  assert 'module GGFASEDFCFSCommandScheduler(' in sv
  assert f'module GGFASEDFCFSController{effective}(' in sv
  llc=d['settings']['memory']=='FCFS16GBQuadRankLLC4MB'
  assert ('module GGFASEDLLCModel(' in sv)==llc
  assert 'module GGFASEDFRFCFSCommandScheduler(' not in sv
  bank=re.search(r'^module GGFASEDFRFCFSMMIO\b.*?^endmodule',sv,re.M|re.S)[0]
  wordcount=66 if llc else 58
  reads=re.findall(r'\bmcr_read_(\d+)_bits\b',bank)
  assert set(map(int,reads))==set(range(wordcount))
  assert 'schedulerWindowSize' not in bank and 'transactionQueueDepth' not in bank
  start=hdr.index('new FASEDMemoryTimingModel(');section=hdr[start:hdr.index('\n#endif',start)]
  pairs=re.findall(r'\{ std::string\("([^"]+)"\), (\d+)U \}',section)
  names=collections.Counter(name for name,offset in pairs)
  assert len(pairs)==(96 if llc else 84),len(pairs)
  selected=source_rows if llc else [r for r in source_rows if not r['name'].startswith('llc_')]
  readbase=int(pairs[0][1]);wanted=[]
  for i,r in enumerate(selected):wanted.append((r['name'],str(readbase+4*i)))
  wanted += [(r['name'],str(readbase+4*i)) for i,r in enumerate(selected) if r['writeable']]
  assert pairs==wanted,(str(p),pairs,wanted)
  origins=json.loads((candidate/'FireSim-generated.memory-origins.json').read_text());binding=origins['binding']
  assert hashlib.sha256((candidate/'FireSim-generated.sv').read_bytes()[:binding['bytes']]).hexdigest()==binding['sha256']
  virtual=e['idReuse']*(1<<a['idBits'])*e['maxReadTransfer']*a['dataBits'];physical=effective*e['maxReadTransfer']*a['dataBits'];translated=virtual>0x20000 and virtual>physical+0x10000
  entries=1<<((e['maxReadTransfer']*(1 if translated else e['idReuse'])-1).bit_length());queues=effective if translated else (1<<a['idBits'])
  assert len(origins['memories'])==1
  m=origins['memories'][0];assert m['source']['depth']==queues*entries and m['source']['width']==a['dataBits']+1
  header_entries=len(pairs)
 else:
  sv=(candidate/'FireSim-generated.sv').read_text();hdr=(candidate/'FireSim-generated.const.h').read_text()
  origins=json.loads((candidate/'FireSim-generated.memory-origins.json').read_text());binding=origins['binding']
  assert hashlib.sha256((candidate/'FireSim-generated.sv').read_bytes()[:binding['bytes']]).hexdigest()==binding['sha256']
  assert not origins['memories'] and '.mem_num_channels = 0,' in hdr and 'new loadmem_t' not in hdr
  assert 'module GGFASEDTokenEngine' not in sv and 'module GGFASEDFRFCFSMMIO' not in sv
  wordcount=header_entries=0
 cmd=['c++','-std=c++20','-fsyntax-only']+['-I'+str(base/p) for p in ['sims/firesim/sim/midas/src/main/cc','generators/firechip/bridgestubs/src/main/cc','.conda-env/riscv-tools/include','.conda-env/include']]+['-I'+str(candidate),str(base/'.local/config-matrix/lbp32/header-probe.cc')]
 r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90);assert r.returncode==0,r.stdout
 rows.append({'receipt':str(p),'receipt_sha256':sha(p),'target':d['target'],'platform':d['platform'],'settings':d['settings'],'compiler_sha256':d['compiler_sha256'],'input_bridge_constructors_and_clocks_retained':True,'exact_source_register_address_map':True,'register_words':wordcount,'header_address_entries':header_entries,'native_memory_origin_bound_to_sv':True,'actual_cpp_headers_checked':True,'header_command':cmd})
 print(d['target'],d['platform'],d['settings']['memory'],'verified',flush=True)
(work/'current-production-verification.json').write_text(json.dumps({'verified_rows':len(rows),'selected_run_complete':len(rows)==28,'full_matrix_complete':False,'counts':dict(collections.Counter(r['settings']['memory'] for r in rows)),'rows':rows},indent=2)+'\n')
