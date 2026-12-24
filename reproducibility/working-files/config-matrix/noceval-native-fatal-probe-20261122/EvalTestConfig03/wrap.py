from pathlib import Path
import json,re
out=Path(__file__).resolve().parent;fixture=json.loads((out/'fixture.json').read_text());candidate=Path(fixture['candidate']);text=(candidate/'FireSim-generated.sv').read_text();marks=list(re.finditer(r'^module (\w+)\(',text,re.M));mods={m[1]:text[m.start():text.index('\nendmodule',m.end())] for m in marks}
paths=[]
def visit(name,path):
 if name=='EvalHarness':paths.append(path);return
 body=re.sub(r'//[^\n]*','',mods[name]);
 for m in re.finditer(r'^\s*(\w+)\s+(\w+)\s*\(',body,re.M):
  if m[1] in mods:visit(m[1],path+[m[2]])
visit('FPGATop',[]);assert len(paths)==1,paths;path='native.'+'.'.join(paths[0]);header=re.search(r'module FPGATop\((.*?)\n\);',text,re.S)[1];header=re.sub(r'//[^\n]*','',header);ports=[];direction=None;width=None
for chunk in header.split(','):
 m=re.fullmatch(r'\s*(?:(input|output)\s+(?:\[(\d+):0\]\s*)?)?(\w+)\s*',chunk);assert m,chunk
 if m[1]:direction=m[1];width=int(m[2])+1 if m[2] else 1
 ports.append((m[3],direction,width))
external=[f'{d} [{w-1}:0] {n}' for n,d,w in ports]+['output [63:0] observe_cycle','output observe_clock,observe_reset,observe_success']
body='module NoCEvalNativeTop(\n'+',\n'.join(external)+'\n);\nFPGATop native('+','.join('.'+n+'('+n+')' for n,d,w in ports)+');\n'
body+='assign observe_cycle='+path+'.cycle;\nassign observe_clock='+path+'.clock;\nassign observe_reset='+path+'.reset;\nassign observe_success='+path+'.io_success;\nendmodule\n';(out/'NoCEvalNativeTop.sv').write_text(body);(out/'observer.json').write_text(json.dumps({'scope':'Read-only observers of the actual emitted EvalHarness clock, reset, cycle and success; no functional inputs added.','path':path,'port_count':len(ports)},indent=2)+'\n');print('Actual native NoCEval path observed',path,flush=True)
