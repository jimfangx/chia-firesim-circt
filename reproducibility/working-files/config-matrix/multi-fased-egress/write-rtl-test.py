from pathlib import Path
p=Path('sims/firesim/sim/goldengate-circt/test/Transforms/MultiFASEDEgressRTLTest.py')
old=Path('sims/firesim/sim/goldengate-circt/test/Transforms/MultiFASEDIngressRTLTest.py').read_text();main=old[old.index('def main():'):].replace('MultiFASEDIngressReference','MultiFASEDEgressReference').replace('complete original Scala IngressModule','complete original Scala egress modules').replace('Complete original IngressModule (including assertions); explicit cuts at the target token, host memory status and request ports. Not complete FASED.','Complete original ReadEgress, WriteEgress and AXI4Releaser, including assertions; explicit host, timing and token cuts. Not complete FASED.')
main=main.replace("['stalls','independent','wide_ids','reset_busy','strict_aw','relaxed_aw']", "['read_waits','write_waits','independent','wide_ids','host_stalled','blocked_reset','read_retired','write_retired']")
prefix='''#!/usr/bin/env python3
# See LICENSE for license details.
"""Compare original Scala read/write egress and model-clocked response release."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
from HostMemoryCrossbarRTLTest import module, ports

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
'''
bench=r"""
def bench(source,native,count,base):
    src=ports(module(re.sub(r'//[^\n]*','',source),'Ref_MultiFASEDEgressReference'))
    dst=ports(module(re.sub(r'//[^\n]*','',native),'MultiFASEDEgressNative'))
    assert src==dst,(set(src.items())-set(dst.items()),set(dst.items())-set(src.items()))
    lines=['module tb;','logic clock=0,reset=1;']
    for n,(d,w) in src.items():
        if n in ['clock','reset']:continue
        lines.append(('logic ' if d=='input' else 'wire ')+(f'[{w-1}:0] ' if w>1 else '')+'s_'+n+('=0;' if d=='input' else ';'))
        if d=='output':lines.append('wire '+(f'[{w-1}:0] ' if w>1 else '')+'n_'+n+';')
    signal=lambda n:n if n in ['clock','reset'] else 's_'+n
    lines += ['Ref_MultiFASEDEgressReference sourceDUT('+','.join(f'.{n}({signal(n)})' for n in src)+');',
              'MultiFASEDEgressNative nativeDUT('+','.join(f'.{n}({signal(n) if d=="input" else "n_"+n})' for n,(d,_) in dst.items())+');',
              r'''longint unsigned seed=64'h71f2b36ce0d498a5;
function automatic longint unsigned rnd();seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;return seed;endfunction
int comparison_cycles=0,read_waits=0,write_waits=0,independent=0,wide_ids=0,host_stalled=0,blocked_reset=0,read_retired=0,write_retired=0;
''']
    for i in range(count):
        ids=1<<(4 if i%2==0 else 7)
        lines += [f'int createdR_{i}=0,reqR_{i}=0,hostR_{i}=0,retiredR_{i}=0,beat_{i}=0;',
                  f'int createdW_{i}=0,reqW_{i}=0,hostW_{i}=0,retiredW_{i}=0;',
                  f'int rid_{i}[256],rlen_{i}[256],wid_{i}[256],rPending_{i}[{ids}],wPending_{i}[{ids}];',
                  f'int localPhase_{i};bit flush_{i},pausedReset_{i},allow_{i};']
    lines+=['initial begin','#1;clock=1;#1;clock=0;#1;', 'for(int cycle=0;cycle<24000;cycle++)begin','reset=cycle<4||(cycle>=16000&&cycle<16004);']
    for i in range(count):
        ids=1<<(4 if i%2==0 else 7);cap=min(base,[1,1,10,17,33,2,8,16][i%8]);beats=[1,8,3,16,8,1,4,2][i%8];reuse=[1,2,8,1,8,256,2,4][i%8]
        lines += [f'localPhase_{i}=cycle-(8000+{i}*17);',f'pausedReset_{i}=localPhase_{i}>=0&&localPhase_{i}<2;',f'flush_{i}=reset||(localPhase_{i}>=2&&localPhase_{i}<5);',f's_modelReset_{i}=pausedReset_{i}||flush_{i};',f's_egressReset_{i}=flush_{i};',f'if(flush_{i})begin createdR_{i}=0;reqR_{i}=0;hostR_{i}=0;retiredR_{i}=0;beat_{i}=0;createdW_{i}=0;reqW_{i}=0;hostW_{i}=0;retiredW_{i}=0;for(int id=0;id<{ids};id++)begin rPending_{i}[id]=0;wPending_{i}[id]=0;end end',
                  f'if(!flush_{i}&&!pausedReset_{i}&&createdR_{i}-retiredR_{i}<{cap}&&rnd()%3!=0)begin int id;id=rnd()%{ids};if(rPending_{i}[id]<{reuse})begin rid_{i}[createdR_{i}%256]=id;rlen_{i}[createdR_{i}%256]=1+rnd()%{beats};createdR_{i}++;rPending_{i}[id]++;end end',
                  f'if(!flush_{i}&&!pausedReset_{i}&&createdW_{i}-retiredW_{i}<{cap}&&rnd()%3!=0)begin int id;id=rnd()%{ids};if(wPending_{i}[id]<{reuse})begin wid_{i}[createdW_{i}%256]=id;createdW_{i}++;wPending_{i}[id]++;end end']
        for n,(d,w) in src.items():
            if d=='input' and n.startswith((f'hostRead_{i}_bits_',f'hostWrite_{i}_bits_')):
                lines.append(f's_{n}='+('{rnd(),rnd()};' if w>64 else 'rnd();'))
        lines += [f's_hostRead_{i}_valid=0;',f's_hostRead_{i}_bits_id=rid_{i}[hostR_{i}%256];',f's_hostRead_{i}_bits_last=(beat_{i}==rlen_{i}[hostR_{i}%256]-1);',
                  f's_hostWrite_{i}_valid=!flush_{i}&&hostW_{i}<createdW_{i}&&(rnd()%3!=0);',f's_hostWrite_{i}_bits_id=wid_{i}[hostW_{i}%256];',
                  f's_nextRead_{i}_valid=!flush_{i}&&reqR_{i}<createdR_{i};',f's_nextRead_{i}_bits_id=rid_{i}[reqR_{i}%256];',f's_nextRead_{i}_bits_len=rlen_{i}[reqR_{i}%256]-1;',
                  f's_nextWrite_{i}_valid=!flush_{i}&&reqW_{i}<createdW_{i};',f's_nextWrite_{i}_bits_id=wid_{i}[reqW_{i}%256];',
                  f's_targetRead_{i}_ready=(rnd()%4!=0);',f's_targetWrite_{i}_ready=(rnd()%4!=0);',
                  f'allow_{i}=!pausedReset_{i}&&cycle>={2000 if i==0 else 1000 if i==1 else 0}&&(rnd()%4!=0)&&((cycle+{i}*3)%97>=5);',f's_fire_{i}=0;']
    lines+=['#1;']
    for i in range(count):
        lines += [f's_hostRead_{i}_valid=!flush_{i}&&hostR_{i}<createdR_{i}&&(rnd()%4!=0)&&s_hostRead_{i}_ready;']
    lines+=['#1;']
    for i in range(count):lines += [f's_fire_{i}=flush_{i}||(allow_{i}&&s_readReady_{i}&&s_writeReady_{i});']
    lines+=['#1;']
    for n,(d,w) in dst.items():
        if d!='output':continue
        m=re.fullmatch(r'target(Read|Write)_(\d+)_bits_.*',n)
        guard=f'!flush_{m[2]}&&s_target{m[1]}_{m[2]}_valid&&s_{m[1].lower()}Ready_{m[2]}&&' if m else ''
        lines.append(f'if({guard}n_{n}!==s_{n})$fatal(1,"cycle=%0d {n} native=%h source=%h",cycle,n_{n},s_{n});')
    for i in range(count):
        lines += [f'if(!flush_{i})begin',f'if(!s_readReady_{i})read_waits++;if(!s_writeReady_{i})write_waits++;',f'if(hostR_{i}<createdR_{i}&&!s_hostRead_{i}_ready)host_stalled++;',f'if(pausedReset_{i}&&!s_fire_{i})blocked_reset++;',
                  f'if(s_hostRead_{i}_valid&&s_hostRead_{i}_ready)begin if(s_hostRead_{i}_bits_last)begin hostR_{i}++;beat_{i}=0;end else beat_{i}++;end',f'if(s_hostWrite_{i}_valid&&s_hostWrite_{i}_ready)hostW_{i}++;',
                  f'if(s_fire_{i})begin',f'if(s_nextRead_{i}_valid&&s_nextRead_{i}_ready)reqR_{i}++;',f'if(s_nextWrite_{i}_valid&&s_nextWrite_{i}_ready)reqW_{i}++;',
                  f'if(s_targetRead_{i}_valid&&s_targetRead_{i}_ready&&s_targetRead_{i}_bits_last)begin retiredR_{i}++;read_retired++;rPending_{i}[s_targetRead_{i}_bits_id]--;if(s_targetRead_{i}_bits_id>=16)wide_ids++;end',
                  f'if(s_targetWrite_{i}_valid&&s_targetWrite_{i}_ready)begin retiredW_{i}++;write_retired++;wPending_{i}[s_targetWrite_{i}_bits_id]--;if(s_targetWrite_{i}_bits_id>=16)wide_ids++;end','end','end']
        if i:lines.append(f'if(!reset&&s_fire_0!=s_fire_{i})independent++;')
    lines += ['comparison_cycles++;#1;clock=1;#1;clock=0;#1;end', 'if(read_waits==0||write_waits==0||independent==0||wide_ids==0||host_stalled==0||blocked_reset==0||read_retired==0||write_retired==0)$fatal(1,"missing egress coverage");',
              '$display("PASS comparison_cycles=%0d read_waits=%0d write_waits=%0d independent=%0d wide_ids=%0d host_stalled=%0d blocked_reset=%0d read_retired=%0d write_retired=%0d",comparison_cycles,read_waits,write_waits,independent,wide_ids,host_stalled,blocked_reset,read_retired,write_retired);$finish;end','endmodule']
    return '\n'.join(lines)
"""
p.write_text(prefix+bench+'\n\n'+main)
