from pathlib import Path
import json,re,subprocess,sys
ROOT=Path('/scratch/jfx/fsim-circt');work=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
compiler=json.loads((work/'compiler.json').read_text());fixtures=work/'rtl-fixtures';records=[]
def ports(path):
 text=re.search(r'module ConstTop\((.*?)\n\);',path.read_text(),re.S)[1]
 text=re.sub(r'//[^\n]*','',text);result=[];direction=None;width=None
 for part in text.split(','):
  match=re.fullmatch(r'\s*(?:(input|output)\s+(?:\[(\d+):0\]\s*)?)?(\w+)\s*',part);assert match,part
  if match[1]:direction=match[1];width=int(match[2])+1 if match[2]else 1
  result.append((match[3],direction,width))
 return result
for family in range(3):
 source=fixtures/f'family-{family}.fir';out=fixtures/f'native-{family}';cmd=[compiler['path'],str(source),'--annotation-file',str(fixtures/'marker.json'),'--output-dir',str(out),'--lower-types'];assert matrix.digest(cmd[0])==compiler['sha256']
 result=subprocess.run(cmd,capture_output=True,text=True);(fixtures/f'normalize-{family}.log').write_text(result.stdout+result.stderr);assert result.returncode==0,result.stderr
 ir=out/'post-lower-types.mlir';native=fixtures/f'native-{family}.sv';cmd=[str(ROOT/'.conda-env/riscv-tools/bin/firtool'),'--format=mlir','--disable-annotation-unknown',str(ir),'-o',str(native)];result=subprocess.run(cmd,capture_output=True,text=True);assert result.returncode==0,result.stderr
 original=fixtures/f'original-{family}.sv';pp=ports(original);assert pp==ports(native),(pp,ports(native));assert [p for p in pp if p[1]=='input']==[('select','input',1)]
 lines=['#include "VCase.h"','#include "verilated.h"','#include <cstdio>','#include <cstdint>',
        'int main(int argc,char**argv){Verilated::commandArgs(argc,argv);VCase d;for(unsigned choice=0;choice<2;++choice){d.select=choice;d.eval();std::printf("%u",choice);']
 for name,direction,width in pp:
  if direction!='output':continue
  if width<=64:lines.append(f'std::printf(" {name}=%016llx",(unsigned long long)d.{name});')
  else:
   lines.append(f'std::printf(" {name}=");')
   for i in reversed(range((width+31)//32)):lines.append(f'std::printf("%08x",unsigned(d.{name}[{i}]));')
 lines += ['std::puts("");}d.final();return 0;}'];driver=fixtures/f'driver-{family}.cpp';driver.write_text('\n'.join(lines)+'\n');traces=[];builds=[]
 for kind,rtl in [('original',original),('native',native)]:
  obj=fixtures/f'{kind}-{family}-obj';cmd=[str(ROOT/'.conda-env/bin/verilator'),'--cc','--exe','--build','--assert','--top-module','ConstTop','--prefix','VCase','--Mdir',str(obj),'-Wno-fatal','-j','2',str(rtl),str(driver)]
  with(fixtures/f'{kind}-{family}-build.log').open('w')as log:result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
  assert result.returncode==0,(fixtures/f'{kind}-{family}-build.log').read_text()[-3000:]
  binary=obj/'VCase';sha=matrix.digest(binary);result=subprocess.run([str(binary)],capture_output=True,text=True);assert result.returncode==0 and matrix.digest(binary)==sha
  (fixtures/f'{kind}-{family}.trace').write_text(result.stdout);traces.append(result.stdout);builds.append({'kind':kind,'command':cmd,'binary_sha256':sha,'rtl_sha256':matrix.digest(rtl)})
 assert traces[0]==traces[1],(family,traces)
 records.append({'family':family,'input_valuations':2,'output_ports':len([p for p in pp if p[1]=='output']),'output_bits':sum(p[2]for p in pp if p[1]=='output'),'source_fir_sha256':matrix.digest(source),'native_mlir_sha256':matrix.digest(ir),'driver_sha256':matrix.digest(driver),'builds':builds,'trace':traces[0]})
 matrix.write_json(work/'const-rtl-equivalence.json',{'passed':True,'compiler_sha256':compiler['sha256'],'cases':records,'scope':'Exhaustive select=0/1 comparison for each combinational constant-bundle/vector/hierarchy fixture, independently compiled by standard firtool and native normalization.'});print('Const aggregate source/native RTL family',family,'passed',flush=True)
