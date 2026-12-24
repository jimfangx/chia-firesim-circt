from pathlib import Path
import re,json,hashlib
w=Path('.local/config-matrix/fpga-managed-driver');current=w/'main-vitis-aes/FireSim-generated.sv';source=Path('.local/config-matrix/vitis-shim/memory1-stream1/VitisShim.v')
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
clean=lambda p:re.sub(r'//[^\n]*','',p.read_text())
def header(s):
 m=re.search(r'\bmodule VitisShim\s*\((.*?)\);',s,re.S);assert m
 ports={};direction=None;width=None
 for part in m[1].split(','):
  part=part.strip();a=re.match(r'(input|output|inout)\s+',part)
  if a:direction=a[1];width=1;part=part[a.end():].strip()
  a=re.match(r'\[(\d+):(\d+)\]\s*',part)
  if a:width=abs(int(a[1])-int(a[2]))+1;part=part[a.end():].strip()
  assert re.fullmatch(r'\w+',part),(part,direction,width)
  assert direction and width and part not in ports;ports[part]=(direction,width)
 return ports
a=clean(current);z=clean(source);ports=header(a);assert ports==header(z)
ips={}
for name in ['firesim_clocking','xpm_cdc_sync_rst','ctrl_cdc','host_mem_cdc']:
 def pins(s):
  matches=re.findall(r'\b'+name+r'\b\s*(?:#\s*\(.*?\)\s*)?\w+\s*\((.*?)\);',s,re.S);assert len(matches)==1,(name,len(matches))
  names=re.findall(r'\.(\w+)\s*\(',matches[0]);assert len(names)==len(set(names));return sorted(names)
 assert pins(a)==pins(z),name
 ips[name]=pins(a)
proof={'passed':True,'source_rtl_sha256':sha(source),'native_rtl_sha256':sha(current),'native_bytes':current.stat().st_size,'top_ports':ports,'vendor_pin_names':ips,'scope':'Exact scalar top ABI and vendor pin names in actual compiler-emitted production Verilog vs original Scala-emitted shim RTL. Functional wiring is separately tested on independent boundary inputs.'}
(w/'main-rtl-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Actual production RTL:',len(ports),'top pins;',sum(map(len,ips.values())),'vendor pins match source; bytes',current.stat().st_size)
