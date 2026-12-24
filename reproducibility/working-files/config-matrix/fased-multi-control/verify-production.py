from pathlib import Path
import hashlib,json,re,sys,subprocess
root=Path.cwd();work=root/'.local/config-matrix/fased-multi-control'
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for data in iter(lambda:f.read(1048576),b''):h.update(data)
 return h.hexdigest()
def balanced(s,start):
 stack=[];quoted=False;escape=False;opening={'{':'}','[':']','(':')'}
 for i in range(start,len(s)):
  c=s[i]
  if quoted:
   if escape:escape=False
   elif c=='\\':escape=True
   elif c=='"':quoted=False
   continue
  if c=='"':quoted=True
  elif c in opening:stack.append(opening[c])
  elif c in '}])':
   assert stack and stack.pop()==c
   if not stack:return s[start:i+1],i+1
 raise AssertionError('unbalanced IR')
def module(s,name):
 match=re.search(r'(?m)^\s*firrtl.module @'+re.escape(name)+r'\(',s);assert match,name
 _,end=balanced(s,s.index('(',match.start()));attrs=''
 pos=end
 while s[pos].isspace():pos+=1
 if s.startswith('attributes',pos):
  attrs,end=balanced(s,s.index('{',pos));pos=end
 body,end=balanced(s,s.index('{',pos));return attrs,body

def complete_module(s,name):
 match=re.search(r'(?m)^\s*firrtl.module @'+re.escape(name)+r'\(',s);assert match,name
 start=s.index('firrtl.module',match.start());_,end=balanced(s,s.index('(',start))
 if s[end:].lstrip().startswith('attributes'):_,end=balanced(s,s.index('{',end))
 _,end=balanced(s,s.index('{',end))
 return '\n'.join(line.strip() for line in s[start:end].splitlines())

def registers(attrs):
 found=re.search(r'goldengate.mmioRegisters\s*=\s*\[',attrs);assert found
 array,_=balanced(attrs,attrs.index('[',found.start()));rows=[]
 for row in re.findall(r'\{([^{}]+)\}',array):
  name=json.loads(re.search(r'name = ("(?:[^"\\]|\\.)*")',row)[1]);offset=int(re.search(r'offset = (\d+)',row)[1]);read='readable = true' in row;write='writeable = true' in row
  rows.append({'name':name,'offset':offset,'readable':read,'writeable':write})
 return rows
results=[];compiler=json.loads((work/'compiler.json').read_text());assert sha(compiler['path'])==compiler['sha256']
for receipt in sorted((work/'progress').glob('*/result.json')):
 d=json.loads(receipt.read_text());assert d['compiler_sha256']==compiler['sha256'] and d['returncode']!=0 and not d['timeout']
 assert 'multiple FASED constructors are unsupported' in d['stderr_tail'] or 'multiple TSI constructors are unsupported' in d['stderr_tail'],d['stderr_tail']
 source=Path(d['source_receipt']);assert sha(source)==d['source_receipt_sha256']
 for n,h in d['inputs'].items():assert sha(source.parent/n)==h
 annos=json.loads((source.parent/'FireSim.anno.json').read_text());keys=[r['widgetConstructorKey'] for r in annos if r.get('widgetClass')=='midas.models.FASEDMemoryTimingModel'];count=len(keys);assert count in (2,4)
 candidate=receipt.parent/'candidate';banks=candidate/'post-fame-fased-control-banks.mlir';decode=candidate/'post-fame-control-address-decode.mlir'
 text=banks.read_text();decoded=decode.read_text();memory=d['settings']['memory'];dram=memory.startswith(('FCFS','FRFCFS'))
 expected_words=68 if 'FRFCFS' in memory and 'LLC' in memory else 58 if memory.startswith('FCFS') else 21
 base_capacity=32 if memory=='LBP32R32W' or memory.startswith('FRFCFS') else 16
 model_rows=[]
 current_builder=root/'.local/goldengate-circt-tests/goldengate-fased-control-banks-test'
 current_dir=work/'current-banks';current_dir.mkdir(exist_ok=True);current_ir=current_dir/(receipt.parent.name+'.mlir')
 selected_profile='frfcfs-llc' if memory.startswith('FRFCFS') else 'fcfs' if memory.startswith('FCFS') else 'lbp32' if memory=='LBP32R32W' else 'default'
 organization=36 if '64GB' in memory else 34
 subprocess.run([str(current_builder),'--emit-banks',str(source.parent/'FireSim.anno.json'),str(current_ir),selected_profile,str(organization)],check=True)
 current_text=current_ir.read_text();current_module_count=0
 for i,key in enumerate(keys):
  suffix='_'+str(i) if i else '';names=['GGFASEDFRFCFSMMIO'] if dram else ['GGFASEDLatencyRegisters','GGFASEDRequestLimits','GGFASEDFunctionalModelRegister','GGFASEDResponseErrors','GGFASEDStatistics','GGFASEDHistograms'];schema=[]
  for name in names:
   assert complete_module(text,name+suffix)==complete_module(current_text,name+suffix),(receipt.parent.name,name+suffix,'latest bank IR differs')
   current_module_count+=1
   attrs,body=module(text,name+suffix);assert re.search(r'goldengate.fasedModelIndex = '+str(i)+r'\s*:',attrs)
   found=re.search(r'goldengate.bridgeConstructor\s*=\s*\{',attrs);assert found;constructor,_=balanced(attrs,attrs.index('{',found.start()))
   assert re.search(r'memoryRegionName = '+re.escape(json.dumps(key['memoryRegionName'])),constructor)
   for field,value in {**key['axi4Widths'],'maxFlight':key['axi4Edge']['maxFlight']}.items():assert re.search(r'\b'+field+r' = '+str(value)+r'\s*:',constructor),(field,value)
   schema+=registers(attrs)
   if name=='GGFASEDRequestLimits':
    constants={n:int(v) for n,v in re.findall(r'(%[\w]+) = firrtl.constant (\d+) : !firrtl.uint<32>',body)}
    regs=re.findall(r'%(writeMaxReqs|readMaxReqs) = firrtl.regreset[^\n]*?,\s*(%[\w]+)\s*:',body)
    assert len(regs)==2 and all(constants[v]==min(base_capacity,key['axi4Edge']['maxFlight']) for _,v in regs),regs
  schema.sort(key=lambda r:r['offset']);assert len(schema)==expected_words and [r['offset'] for r in schema]==list(range(0,4*expected_words,4))
  if dram:
   org=36 if '64GB' in memory else 34;profile='frfcfs-llc' if 'FRFCFS' in memory else 'fcfs'
   oracle=root/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/DRAMOrganization'/f'programming-{org}-{profile}.json';reference=json.loads(oracle.read_text())
   assert [(r['name'],r['offset'],r['writeable']) for r in schema]==[(r['name'],r['offset'],r['properties']['writeable']) for r in reference]
  model_rows.append({'index':i,'region':key['memoryRegionName'],'data_bits':key['axi4Widths']['dataBits'],'id_bits':key['axi4Widths']['idBits'],'max_flight':key['axi4Edge']['maxFlight'],'registers':len(schema),'module_count':len(names)})
 attrs,body=module(decoded,'GGControlAddressDecode');found=re.search(r'goldengate.controlRegions\s*=\s*\[',attrs);assert found;array,_=balanced(attrs,attrs.index('[',found.start()))
 regions=[]
 for row in re.findall(r'\{([^{}]+)\}',array):
  m=re.search(r'name = "FASEDMemoryTimingModel_(\d+)"',row)
  if m:regions.append({'index':int(m[1]),'size':int(re.search(r'size = (\d+)',row)[1]),'start':int(re.search(r'start = (\d+)',row)[1])})
 assert [r['index'] for r in regions]==list(range(count))
 size=1<<(4*expected_words-1).bit_length();assert all(r['size']==size for r in regions)
 assert all(regions[i]['start']==regions[i-1]['start']+size for i in range(1,count))
 results.append({'target':d['target'],'platform':d['platform'],'memory':memory,'models':model_rows,'allocated_regions':regions,'remaining_boundary':d['stderr_tail'],'receipt_sha256':sha(receipt),'current_builder_sha256':sha(current_builder),'current_bank_ir':str(current_ir),'current_bank_ir_sha256':sha(current_ir),'current_bank_module_exact_matches':current_module_count,'bank_snapshot':str(banks),'bank_snapshot_sha256':sha(banks),'decoder_snapshot':str(decode),'decoder_snapshot_sha256':sha(decode)})
assert len(results)==7,len(results)
record={'passed':True,'compiler_sha256':compiler['sha256'],'current_builder_binary_sha256':sha(root/'.local/goldengate-circt-tests/goldengate-fased-control-banks-test'),'current_bank_module_exact_matches':sum(r['current_bank_module_exact_matches'] for r in results),'original_target_profile_platform_probes':len(results),'independent_model_banks':sum(len(r['models']) for r in results),'actual_materialized_register_rows':sum(m['registers'] for r in results for m in r['models']),'rows':results,'full_multiple_fased_supported':False,'full_matrix_complete':False}
(work/'production-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='rows'},indent=2))
