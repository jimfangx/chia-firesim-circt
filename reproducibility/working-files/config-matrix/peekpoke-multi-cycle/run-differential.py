from pathlib import Path
import json
import re
import subprocess
import sys

ROOT = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

def generate(case):
    key = json.loads((ROOT / '.local/config-matrix/gpio-peekpoke-frontend' /
                      ('source-reference-' + case) / 'key.json').read_text())
    source = work / ('source-' + case) / 'PeekPokeReference.v'
    header = re.search(r'module PeekPokeReference\((.*?)\n\);', source.read_text(), re.S)[1]
    ports = []
    for line in header.splitlines():
        m = re.match(r'\s*(input|output)\s+(?:\[(\d+):0\]\s+)?(\w+)', line)
        if m:
            ports.append((m[3], m[1], int(m[2]) + 1 if m[2] else 1))
    assert ports and len({p[0] for p in ports}) == len(ports)
    lines = ['module tb;', 'logic clock=0; logic reset=1; always #5 clock=~clock;']
    for name, direction, width in ports:
        if name not in ['clock', 'reset']:
            lines.append(f'logic [{width-1}:0] s_{name};')
    lines.append('PeekPokeReference source_widget(' + ','.join(
        f'.{name}({name if name in ["clock","reset"] else "s_"+name})' for name, _, _ in ports) + ');')
    connections = ['.clock(clock)', '.reset(reset)', '.control_step_valid(s_observe_step_valid)',
                   '.control_step_bits(s_observe_step_bits)', '.control_step_ready(n_step_ready)',
                   '.control_tCycle(n_cycle)', '.control_done(n_done)', '.control_precisePeekable(n_precise)']
    lines += ['wire n_step_ready,n_done,n_precise; wire [63:0] n_cycle;']
    checks = ['if(n_step_ready !== s_observe_done || n_done !== s_observe_done || n_cycle !== s_observe_tCycle || n_precise !== s_observe_precise) $fatal(1,"cycle/status mismatch cycle=%0d native=%0d source=%0d",checks,n_cycle,s_observe_tCycle);']
    drive = []
    for i, field in enumerate(key['pokes']):
        name, width = field['name'], field['fieldWidth']
        lines += [f'wire n_{name}_valid; wire [{width-1}:0] n_{name}_bits;']
        connections += [f'.hPort_{name}_ready(s_hPort_{name}_ready)', f'.hPort_{name}_valid(n_{name}_valid)',
                        f'.hPort_{name}_bits(n_{name}_bits)', f'.control_pokes_{name}_poke(s_observe_poke_{i})',
                        f'.control_pokes_{name}_value(s_hPort_{name}_bits)']
        checks += [f'if(n_{name}_valid !== s_hPort_{name}_valid || n_{name}_bits !== s_hPort_{name}_bits) $fatal(1,"input {name} mismatch");']
        drive += [f's_hPort_{name}_ready = ($urandom % 4 != 0);']
    for field in key['peeks']:
        name, width = field['name'], field['fieldWidth']
        lines += [f'wire n_{name}_ready,n_{name}_fire; wire [{width-1}:0] n_{name}_value;']
        connections += [f'.hPort_{name}_ready(n_{name}_ready)', f'.hPort_{name}_valid(s_hPort_{name}_valid)',
                        f'.hPort_{name}_bits(s_hPort_{name}_bits)', f'.control_peeks_{name}_fire(n_{name}_fire)',
                        f'.control_peeks_{name}_value(n_{name}_value)']
        checks += [f'if(n_{name}_ready !== s_hPort_{name}_ready || n_{name}_fire !== (s_hPort_{name}_ready & s_hPort_{name}_valid) || n_{name}_value !== s_hPort_{name}_bits) $fatal(1,"output {name} mismatch cycle=%0d",checks);']
        drive += [f's_hPort_{name}_valid = ($urandom % 4 != 0);',
                  f's_hPort_{name}_bits = ' + '{' + ','.join('$urandom' for _ in range((width+31)//32)) + '};']
    lines.append('GGPeekPokeCycleEngine native_engine(' + ','.join(connections) + ');')
    lines += ['integer checks=0,precise_samples=0,advances=0,pokes=0; logic [63:0] last_cycle=0;',
              'always @(negedge clock) begin'] + drive + [
              '#1; if(!reset) begin'] + checks + [
              'checks++; precise_samples+=s_observe_precise; advances+=(n_cycle!=last_cycle); last_cycle=n_cycle;',
              'end end']
    lines += ['task automatic write_word(input integer address,input logic [31:0] data);',
              'integer watchdog; logic aw_done,w_done; begin',
              '@(negedge clock); s_ctrl_aw_bits_addr=25\'(address); s_ctrl_aw_valid=1; s_ctrl_w_bits_data=data; s_ctrl_w_valid=1;',
              'watchdog=0;aw_done=0;w_done=0;',
              'while(!aw_done || !w_done) begin',
              '@(posedge clock); if(s_ctrl_aw_ready && s_ctrl_aw_valid) aw_done=1; if(s_ctrl_w_ready && s_ctrl_w_valid) w_done=1;',
              '@(negedge clock); if(aw_done)s_ctrl_aw_valid=0; if(w_done)s_ctrl_w_valid=0;',
              'watchdog++;if(watchdog>2000)$fatal(1,"MMIO write timeout address=%0d",address); end',
              'while(!s_ctrl_b_valid) begin @(negedge clock);watchdog++;if(watchdog>2000)$fatal(1,"B response timeout");end',
              'if(s_ctrl_b_bits_resp!=0)$fatal(1,"bad B response"); @(posedge clock); @(negedge clock); pokes++; end endtask']
    addresses=[];index=5
    for field in key['pokes']:
        for chunk in range((field['fieldWidth']+31)//32):addresses.append(index*4);index+=1
    lines.append('integer addresses ['+str(len(addresses))+'] = \'{'+','.join(map(str,addresses))+'};')
    lines += ['initial begin']
    for name, direction, width in ports:
        if direction=='input' and name not in ['clock','reset']:
            lines.append(f's_{name}=0;')
    lines += ['s_ctrl_aw_bits_size=2;s_ctrl_aw_bits_burst=1;s_ctrl_w_bits_last=1;s_ctrl_w_bits_strb=15;',
              's_ctrl_ar_bits_size=2;s_ctrl_ar_bits_burst=1;s_ctrl_b_ready=1;s_ctrl_r_ready=1;',
              'repeat(5)@(negedge clock); reset=0;']
    for address in addresses:lines.append(f'write_word({address},$urandom);')
    lines += ['write_word(12,32\'hffffffff);repeat(40)@(negedge clock);',
              'reset=1;repeat(4)@(negedge clock);reset=0;']
    lines += ['for(integer transaction=0;transaction<1800;transaction++)begin',
              'if(transaction%7==0 && s_observe_done)write_word(12,$urandom%17);',
              'else write_word(addresses[$urandom%'+str(len(addresses))+'],$urandom);',
              'if(transaction%191==0)begin @(negedge clock);reset=1;repeat(3)@(negedge clock);reset=0;end',
              'repeat($urandom%5)@(negedge clock); end',
              'repeat(300)@(negedge clock);',
              'if(checks<5000 || advances<50 || precise_samples<1 || pokes<1800)$fatal(1,"insufficient source coverage checks=%0d advances=%0d precise=%0d",checks,advances,precise_samples);',
              f'$display("PASS independent source {case} checks=%0d advances=%0d precise=%0d writes=%0d",checks,advances,precise_samples,pokes);',
              '$finish;end initial begin #1000000;$fatal(1,"watchdog");end endmodule']
    tb=work/('diff-'+case+'.sv');tb.write_text('\n'.join(lines)+'\n')
    return tb,source

records=[]
for case in ['gpio','wide-signed','reset-only']:
    tb,source=generate(case)
    binary_dir=work/('diff-'+case+'-obj')
    command=[str(ROOT/'.conda-env/bin/verilator'),'--binary','--timing','--top-module','tb','--Mdir',str(binary_dir),
             '-Wno-fatal','-j','2',str(source),str(work/('engine-'+case+'.sv')),str(tb)]
    with (work/('diff-'+case+'-build.log')).open('w')as log:result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
    print('Independent source RTL build',case,result.returncode,flush=True)
    if result.returncode:
        print((work/('diff-'+case+'-build.log')).read_text()[-4000:]);raise SystemExit(result.returncode)
    binary=binary_dir/'Vtb';sha=matrix.digest(binary)
    with (work/('diff-'+case+'-run.log')).open('w')as log:result=subprocess.run([str(binary)],stdout=log,stderr=subprocess.STDOUT)
    output=(work/('diff-'+case+'-run.log')).read_text();print(output,flush=True)
    assert result.returncode==0 and matrix.digest(binary)==sha
    records.append({'case':case,'build_command':command,'binary_sha256':sha,'output':output,
                    'source_rtl_sha256':matrix.digest(source),'native_rtl_sha256':matrix.digest(work/('engine-'+case+'.sv')),
                    'testbench_sha256':matrix.digest(tb)})
    matrix.write_json(work/'differential.json',{'passed':True,'cases':records,'completed_cases':len(records)})
