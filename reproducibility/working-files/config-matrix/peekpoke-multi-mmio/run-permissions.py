from pathlib import Path
import json,re,subprocess,sys
ROOT=Path('/scratch/jfx/fsim-circt');work=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
records=[]
for case in ['gpio','wide-signed','reset-only']:
 key=json.loads((ROOT/'.local/config-matrix/gpio-peekpoke-frontend'/('source-reference-'+case)/'key.json').read_text())
 original=ROOT/'.local/config-matrix/peekpoke-multi-cycle'/('source-'+case)/'PeekPokeReference.v'
 native=work/('widget-'+case+'.sv');positive=(work/('full-diff-'+case+'.sv')).read_text()
 pre=positive[:positive.index('integer checks=')]
 init=positive.split("seed=$urandom(seed);\n",1)[1].split('repeat(5)@(negedge clock);reset=0;',1)[0]
 output_word=5+sum((f['fieldWidth']+31)//32 for f in key['pokes'])
 cases=[(0,'read only'),(1,'write only'),(2,'write only'),(4,'MCRFile')]
 if key['peeks']:cases.append((3,'read only'))
 for kind in ['source','native']:
  lines=[line for line in pre.splitlines() if not line.startswith(('GGPeekPokeReference native_widget('if kind=='source'else'PeekPokeBridgeModule source_widget('))]
  lines+=['integer mode;initial begin',init,'if(!$value$plusargs("mode=%d",mode))$fatal(1,"missing mode");',
          'repeat(5)@(negedge clock);reset=0;@(negedge clock);s_ctrl_r_ready=1;s_ctrl_b_ready=1;',
          'if(mode==1 || mode==2 || mode==4)begin s_ctrl_ar_valid=1;s_ctrl_ar_bits_addr=(mode==1?8:mode==2?12:20);if(mode==4)s_ctrl_ar_bits_len=1;end',
          f'else begin s_ctrl_aw_valid=1;s_ctrl_w_valid=1;s_ctrl_w_bits_data=32\'h12345678;s_ctrl_w_bits_strb=15;s_ctrl_aw_bits_addr=(mode==3?{output_word*4}:mode==4?20:0);if(mode==4)s_ctrl_aw_bits_len=1;end',
          'repeat(40)@(negedge clock);$fatal(1,"MISSING permission rejection");end endmodule']
  tb=work/('permissions-'+case+'-'+kind+'.sv');tb.write_text('\n'.join(lines)+'\n')
  obj=work/('permissions-'+case+'-'+kind+'-obj');rtl=original if kind=='source'else native
  cmd=[str(ROOT/'.conda-env/bin/verilator'),'--binary','--assert','--timing','--top-module','tb','--Mdir',str(obj),'-Wno-fatal','-j','2',str(rtl),str(tb)]
  logpath=work/('permissions-'+case+'-'+kind+'-build.log')
  with(logpath).open('w')as log:result=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
  print('MMIO permission build',case,kind,result.returncode,flush=True)
  if result.returncode:print(logpath.read_text()[-3000:]);sys.exit(result.returncode)
  binary=obj/'Vtb';sha=matrix.digest(binary)
  for mode,reason in cases:
   if mode==2 and kind=='source':reason='Can only write to this decoupled sink'
   result=subprocess.run([str(binary),'+mode='+str(mode)],capture_output=True,text=True);output=result.stdout+result.stderr
   (work/('permissions-'+case+'-'+kind+'-'+str(mode)+'.log')).write_text(output)
   assert result.returncode!=0 and 'MISSING'not in output and reason in output,(case,kind,mode,output)
   assert matrix.digest(binary)==sha
   records.append({'case':case,'kind':kind,'mode':mode,'expected':reason,'returncode':result.returncode,'output':output,
     'command':cmd,'binary_sha256':sha,'source_sha256':matrix.digest(rtl),'testbench_sha256':matrix.digest(tb)})
  matrix.write_json(work/'permissions.json',{'passed':True,'cases':records,'rejections':len(records)})
print('Original/native permission rejection cases',len(records),flush=True)
