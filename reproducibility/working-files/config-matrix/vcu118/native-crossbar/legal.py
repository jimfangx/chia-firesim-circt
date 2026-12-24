from pathlib import Path
import sys,re,json,subprocess,os,hashlib
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/'.local/config-matrix/v80'));from verify import module,ports
w=ROOT/'.local/config-matrix/vcu118/native-crossbar';env=dict(os.environ);env['PATH']=str(ROOT/'.conda-env/bin')+':'+env['PATH'];results=[]
for channels in [1,2]:
 for flight in [1,2]:
  stem=w/f'native-{channels}ch-flight{flight}';native=stem.with_suffix('.sv');ref=stem.with_suffix('.ref.sv');fields=ports(module(native.read_text(),'GGHostMemoryCrossbar'))
  lines=['module tb;','logic clock=0,reset=1;'];nb=[];rb=[];checks=[]
  for n,(direction,width) in fields.items():
   wt=f'[{width-1}:0] ' if width>1 else ''
   if n in ['clock','reset']:nb.append(f'.{n}({n})');rb.append(f'.{n}({n})');continue
   if direction=='input':lines.append('logic '+wt+n+'=0;');nb.append(f'.{n}({n})');rb.append(f'.{n}({n})')
   else:lines.append('logic '+wt+'n_'+n+',r_'+n+';');nb.append(f'.{n}(n_{n})');rb.append(f'.{n}(r_{n})');checks.append(f'if(n_{n}!==r_{n})$fatal(1,"cycle=%0d {n}: native=%h ref=%h",cycle,n_{n},r_{n});')
  lines+=['GGHostMemoryCrossbar dut('+','.join(nb)+');','Ref_HostMemoryXbarReference refDUT('+','.join(rb)+');',f'localparam CH={channels},FLIGHT={flight};',r'''
longint unsigned seed=64'h7681734021bba398;
function automatic longint unsigned rnd();seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;return seed;endfunction
bit ap[2],rp[2];int aid[2],rid[2],alen[2],rlen[2];logic[31:0] aa[2],ra[2];
int reads[2][16],writes[2][16];
int widq[2][64],wlenq[2][64],wh[2],wt[2],wc[2],wb[2];
int marid[CH][64],marlen[CH][64],mrh[CH],mrt[CH],mrc[CH],mrb[CH];
int mawid[CH][64],mwh[CH],mwt[CH],mwc[CH],wdone[CH];
int arsent[2],awsent[2],rdone[2],bdone[2],outar[CH],outaw[CH];
int stalls=0,full_read_stalls=0,full_write_stalls=0,candidate,limit,destination;
initial begin
  #1;clock=1;#1;clock=0;#1;
  for(int cycle=0;cycle<8000;cycle++)begin
    reset=0;
    for(int i=0;i<2;i++)begin
      limit=i==0?10:FLIGHT;
      if(!ap[i] && cycle<6000 && (cycle<96 || (rnd()&1)))begin
        candidate=(i==0 || cycle<96)?0:(rnd()&15);
        if(writes[i][candidate]<limit && wc[i]<48)begin
          ap[i]=1;aid[i]=candidate;alen[i]=rnd()%4;
          destination=cycle<96?i%CH:rnd()%CH;aa[i]=(rnd()&32'h7fffff00)|(destination<<31);
        end
      end
      if(!rp[i] && cycle<6000 && (cycle<96 || (rnd()&1)))begin
        candidate=(i==0 || cycle<96)?0:(rnd()&15);
        if(reads[i][candidate]<limit)begin
          rp[i]=1;rid[i]=candidate;rlen[i]=rnd()%4;
          destination=cycle<96?i%CH:rnd()%CH;ra[i]=(rnd()&32'h7fffff00)|(destination<<31);
        end
      end
    end
''']
  for i,name in enumerate(['loadmem','target']):
   for kind,pending,ident,addr,length in [('aw','ap','aid','aa','alen'),('ar','rp','rid','ra','rlen')]:
    lines +=[f'{name}_{kind}_valid={pending}[{i}];',f'{name}_{kind}_bits_id={ident}[{i}];',f'{name}_{kind}_bits_addr={addr}[{i}];',f'{name}_{kind}_bits_len={length}[{i}];',f'{name}_{kind}_bits_size=3;{name}_{kind}_bits_burst=1;']
   lines +=[f'{name}_w_valid=wc[{i}]>0;',f'{name}_w_bits_data=(64\'({i})<<56)|(64\'(widq[{i}][wh[{i}]])<<32)|64\'(wb[{i}]);',f'{name}_w_bits_strb=255;{name}_w_bits_last=wb[{i}]==wlenq[{i}][wh[{i}]];',f'{name}_r_ready=(cycle>=96 || {i}!=0) && (rnd()%4!=0);{name}_b_ready=(cycle>=96 || {i}!=0) && (rnd()%4!=0);']
  for ch in range(channels):
   lines +=[f'mem_{ch}_ar_ready=rnd()%4!=0;mem_{ch}_aw_ready=rnd()%4!=0;mem_{ch}_w_ready=rnd()%4!=0;',f'mem_{ch}_r_valid=mrc[{ch}]>0;mem_{ch}_r_bits_id=marid[{ch}][mrh[{ch}]];',f'mem_{ch}_r_bits_data=(64\'({ch})<<56)|(64\'(marid[{ch}][mrh[{ch}]])<<32)|64\'(mrb[{ch}]);',f'mem_{ch}_r_bits_last=mrb[{ch}]==marlen[{ch}][mrh[{ch}]];',f'mem_{ch}_b_valid=(mwc[{ch}]>0)&&(wdone[{ch}]>0);mem_{ch}_b_bits_id=mawid[{ch}][mwh[{ch}]];']
  lines+=['#1;']+checks
  for i,name in enumerate(['loadmem','target']):
   lines +=[f'if({name}_ar_valid && !r_{name}_ar_ready)stalls++;',f'if({i}==0 && {name}_ar_valid && !r_{name}_ar_ready && reads[0][0]>=7)full_read_stalls++;',f'if({i}==0 && {name}_aw_valid && !r_{name}_aw_ready && writes[0][0]>=7)full_write_stalls++;',
    f'if({name}_ar_valid && r_{name}_ar_ready)begin reads[{i}][rid[{i}]]++;arsent[{i}]++;rp[{i}]=0;end',
    f'if({name}_aw_valid && r_{name}_aw_ready)begin writes[{i}][aid[{i}]]++;awsent[{i}]++;widq[{i}][wt[{i}]]=aid[{i}];wlenq[{i}][wt[{i}]]=alen[{i}];wt[{i}]=(wt[{i}]+1)%64;wc[{i}]++;ap[{i}]=0;end',
    f'if({name}_w_valid && r_{name}_w_ready)begin if({name}_w_bits_last)begin wh[{i}]=(wh[{i}]+1)%64;wc[{i}]--;wb[{i}]=0;end else wb[{i}]++;end',
    f'if(r_{name}_r_valid && {name}_r_ready && r_{name}_r_bits_last)begin if(reads[{i}][r_{name}_r_bits_id]<=0)$fatal(1,"read without request");reads[{i}][r_{name}_r_bits_id]--;rdone[{i}]++;end',
    f'if(r_{name}_b_valid && {name}_b_ready)begin if(writes[{i}][r_{name}_b_bits_id]<=0)$fatal(1,"write response without request");writes[{i}][r_{name}_b_bits_id]--;bdone[{i}]++;end']
  for ch in range(channels):
   lines +=[f'if(r_mem_{ch}_ar_valid && mem_{ch}_ar_ready)begin marid[{ch}][mrt[{ch}]]=r_mem_{ch}_ar_bits_id;marlen[{ch}][mrt[{ch}]]=r_mem_{ch}_ar_bits_len;mrt[{ch}]=(mrt[{ch}]+1)%64;mrc[{ch}]++;outar[{ch}]++;end',
    f'if(mem_{ch}_r_valid && r_mem_{ch}_r_ready)begin if(mem_{ch}_r_bits_last)begin mrh[{ch}]=(mrh[{ch}]+1)%64;mrc[{ch}]--;mrb[{ch}]=0;end else mrb[{ch}]++;end',
    f'if(r_mem_{ch}_aw_valid && mem_{ch}_aw_ready)begin mawid[{ch}][mwt[{ch}]]=r_mem_{ch}_aw_bits_id;mwt[{ch}]=(mwt[{ch}]+1)%64;mwc[{ch}]++;outaw[{ch}]++;end',
    f'if(r_mem_{ch}_w_valid && mem_{ch}_w_ready && r_mem_{ch}_w_bits_last)wdone[{ch}]++;',
    f'if(mem_{ch}_b_valid && r_mem_{ch}_b_ready)begin mwh[{ch}]=(mwh[{ch}]+1)%64;mwc[{ch}]--;wdone[{ch}]--;end']
  lines +=['#1;clock=1;#1;clock=0;#1;', 'end',r'''
  for(int i=0;i<2;i++)begin
    if(arsent[i]!=rdone[i] || awsent[i]!=bdone[i] || ap[i] || rp[i] || wc[i])$fatal(1,"undrained source %0d read=%0d/%0d write=%0d/%0d",i,rdone[i],arsent[i],bdone[i],awsent[i]);
    for(int j=0;j<16;j++)if(reads[i][j] || writes[i][j])$fatal(1,"outstanding ID");
    if(arsent[i]<200 || awsent[i]<200)$fatal(1,"insufficient source traffic");
    $display("source=%0d reads=%0d writes=%0d",i,arsent[i],awsent[i]);
  end
  for(int ch=0;ch<CH;ch++)begin
    if(mrc[ch] || mwc[ch] || wdone[ch])$fatal(1,"undrained memory");
    if(outar[ch]<200 || outaw[ch]<200)$fatal(1,"insufficient channel traffic");
    $display("channel=%0d reads=%0d writes=%0d",ch,outar[ch],outaw[ch]);
  end
  if(CH>1 && (full_read_stalls<10 || full_write_stalls<10))$fatal(1,"loadmem cap7 not exercised %0d %0d",full_read_stalls,full_write_stalls);
  $display("PASS legal channels=%0d flight=%0d cycles=8000 stalls=%0d cap7_read_stalls=%0d cap7_write_stalls=%0d",CH,FLIGHT,stalls,full_read_stalls,full_write_stalls);
  $finish;
end
endmodule
''']
  tb=stem.with_suffix('.legal.tb.sv');tb.write_text('\n'.join(lines));obj=w/f'legal-obj-{channels}ch-flight{flight}'
  cmd=[str(ROOT/'.conda-env/bin/verilator'),'--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',str(obj),str(native),str(ref),str(tb)]
  p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env=env,timeout=180);stem.with_suffix('.legal.verilator.log').write_text(p.stdout)
  if p.returncode:print(p.stdout[-3000:]);raise SystemExit(p.returncode)
  p=subprocess.run([str(obj/'Vtb')],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90);stem.with_suffix('.legal.replay.log').write_text(p.stdout);print(p.stdout[-2000:],flush=True)
  if p.returncode:raise SystemExit(p.returncode)
  results.append({'channels':channels,'flight':flight,'cycles':8000,'stdout':p.stdout,'assertions_enabled':True,'sources':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [native,ref,tb]}})
(w/'legal-verification.json').write_text(json.dumps({'passed':True,'cycles':32000,'rows':results},indent=2)+'\n')
