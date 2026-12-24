from pathlib import Path
import json,re,hashlib
r=Path.cwd();w=r/'.local/config-matrix/vitis-engine-free';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();cases=[]
for proof in [w/'collateral-verification.json',w/'no-memory-collateral/collateral-verification.json']:
 p=json.loads(proof.read_text());assert p['passed']
 for case in p['cases']:
  receipt=Path(case['receipt']);d=receipt.parent/'candidate';ann=json.loads((d/'post-fame-xdc-all.json').read_text());memory=any(a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel' for a in ann);engine=any(a.get('widgetClass') in ['midas.widgets.PrintBridgeModule','firechip.goldengateimplementations.TracerVBridgeModule'] for a in ann);assert engine==case['stream_engine_present']
  header=d/'FireSim-generated.const.vh';pairs=re.findall(r'^'+re.escape(chr(96))+r'define ([A-Z][A-Z0-9_]*) ([0-9]+)$',header.read_text(),re.M);actual={k:int(v) for k,v in pairs};assert len(actual)==len(pairs)
  expected={'CTRL_ID_BITS':1,'CTRL_ADDR_BITS':12,'CTRL_DATA_BITS':32,'MEM_ID_BITS':16,'MEM_ADDR_BITS':34,'MEM_DATA_BITS':64,'QSFP_DATA_BITS':256}
  if memory:expected['MEM_HAS_CHANNEL0']=1
  if engine:expected.update({'FPGA_MANAGED_AXI4_PRESENT':1,'FPGA_MANAGED_AXI4_ID_BITS':4,'FPGA_MANAGED_AXI4_ADDR_BITS':22,'FPGA_MANAGED_AXI4_DATA_BITS':512})
  assert actual==expected,(case['target'],actual,expected);cases.append({'receipt':str(receipt),'header_sha256':sha(header),'memory_present':memory,'stream_engine_present':engine,'macros':actual})
assert len(cases)==11 and {(c['memory_present'],c['stream_engine_present']) for c in cases}=={(False,False),(False,True),(True,False),(True,True)}
(w/'verilog-macros-verification.json').write_text(json.dumps({'passed':True,'case_count':11,'cases':cases,'all_four_memory_stream_selections':True},indent=2)+'\n');print('All11 actual Verilog macro sets exactly match memory/stream selection and source bus geometry')
