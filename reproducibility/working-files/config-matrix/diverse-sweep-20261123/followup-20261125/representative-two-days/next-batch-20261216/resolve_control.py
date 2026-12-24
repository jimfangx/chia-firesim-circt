"""Publish explicit CtrlNastiKey variants without changing the original run."""
import copy
import re
from generate import *
import run_batch as rb

summary = read(OUT/'summary.json')
assert matrix.digest(OUT/'cases.jsonl') == summary['manifest_sha256']
assert matrix.digest(OUT/'goldengate-circt') == summary['compiler_sha256']
rows = list(lines(OUT/'cases.jsonl'))
terminals = {e['index']:e for e in lines(OUT/'run/ledger.jsonl') if e['event']=='terminal'}
resolved = []
for i in (196,903):
    row = rows[i]
    c = copy.deepcopy(row['case'])
    assert terminals[i]['status']=='failed' and terminals[i]['case']==c
    assert 'control widgets collectively exceed' in (OUT/f'run/case-{i:05d}/stderr.log').read_text()
    assert c['platform']=='vitis' and row['audit']['fased_models']==9
    assert c['settings']['memory'].startswith('FRFCFS') and c['settings']['memory'].endswith('LLC4MB')
    # A 68-word bank uses a 512-byte region. Nine plus the other bridges
    # exceed the default 4 KiB. Select the explicit 8 KiB matrix variant.
    c['settings']['control_address_bits']='ctrlbits=13'
    w = OUT/f'probe-{i}-13'
    candidate = w/'candidate'
    argv = row['argv'].copy()
    argv[argv.index('--output-dir')+1]=str(candidate)
    argv.append('--control-address-bits=13')
    receipt = read(w/'result.json')
    assert receipt['command']==argv and receipt['returncode']==0 and not receipt['timeout']
    meta = row['prerequisite_evidence']
    for name, sha in meta['input_sha256'].items():
        assert matrix.digest(Path(meta['cache_directory'])/name)==sha
    audit = rb.audit_case(row,candidate)
    assert audit['vitis_shim'] and audit['fased']['driver_constructors']==9
    assert audit['fased']['LLC_banks']==(2 if i==196 else 1)
    sv = (candidate/'FireSim-generated.sv').read_text()
    shim = re.search(r'^module VitisShim\(.*?^endmodule\b',sv,re.M|re.S)[0]
    for port in ('awaddr','araddr'):
        assert re.search(r'\[12:0\]\s+s_axi_lite_'+port+r'\b',shim),port
    tcl = next(candidate.glob('*.ctrl_cdc.ipgen.tcl')).read_text()
    assert 'CONFIG.ADDR_WIDTH {13}' in tcl
    header = (candidate/'FireSim-generated.const.h').read_text()
    models = header.split('new FASEDMemoryTimingModel(')[1:]
    assert len(models)==9
    offsets=[]
    for n,body in enumerate(models):
        words = sorted(set(map(int,re.findall(r'std::string\("[^"]+"\), (\d+)U',body.split('#endif')[0]))))
        assert words==list(range(n*512,n*512+68*4,4)),(n,words)
        offsets.append([words[0],words[-1]])
    audit['fased_register_ranges']=offsets
    audit['control_address_bits']=13
    write(w/'audit.json',audit)
    resolved.append(dict(index=i,case=c,original_status=terminals[i]['status'],status='audited',
        compiler=receipt,compiler_sha256=summary['compiler_sha256'],manifest_sha256=summary['manifest_sha256'],
        prerequisite_evidence=meta,audit=audit))
    print(i, c['settings']['memory'], offsets, flush=True)
assert rows[903]['compare_to']==196
with (OUT/'control-replays.jsonl').open('w') as f:
    for row in resolved: print(json.dumps(row,sort_keys=True),file=f)
