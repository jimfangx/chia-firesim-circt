from pathlib import Path
import hashlib, json, re
root=Path.cwd();work=root/'.local/config-matrix/multi-uart'
def load(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def calls(body,kind):
    return [{n:v.strip() for n,v in re.findall(r'\.(\w+)\s*\(\s*([^()]*)\s*\)',m[1])}
            for m in re.finditer(r'\b'+re.escape(kind)+r'\s+\w+\s*\((.*?)\);',body,re.S)]
rows=[];proof=load(work/'production-verification.json')
assert proof['selected_runs_complete']
for row in proof['rows']:
    receipt=Path(row['receipt']);sv=receipt.parent/'candidate/FireSim-generated.sv'
    modules=dict(re.findall(r'^module (\w+)\b(.*?)^endmodule',re.sub(r'//[^\n]*','',sv.read_text()),re.M|re.S))
    if not row['uart_count']:
        assert not any(n.startswith('GGUART') for n in modules);continue
    owners=[b for b in modules.values() if calls(b,'GGUARTMCRFile')];assert len(owners)==1;owner=owners[0]
    writes=calls(owner,'GGControlWriteArbiter');reads=calls(owner,'GGControlReadArbiter')
    assert len(writes)==len(reads)==1;writes=writes[0];reads=reads[0]
    for region in row['uart_regions']:
        i=region['index'];slave=region['slave'];name='GGUARTMCRFile'+('_'+str(i) if i else '')
        adapters=calls(owner,name);assert len(adapters)==1;adapter=adapters[0]
        for channel,mapping,members in [('b',writes,['valid','ready','bits_id','bits_resp','bits_user']),
                                        ('r',reads,['valid','ready','bits_id','bits_data','bits_resp','bits_user','bits_last'])]:
            for member in members:
                port='nasti_'+channel+'_'+member;expected=mapping[f'in_{slave}_{member}']
                if adapter[port]==expected:continue
                literal=re.search(r'\bassign\s+'+port+r'\s*=\s*([^;]+);',modules[name])
                assert literal and literal[1].strip()==expected,(row['platform'],i,port,adapter[port],expected)
        rows.append({'receipt':str(receipt),'receipt_sha256':sha(receipt),'uart':i,'slave':slave,
                     'write_response_id_ready_and_status_verified':True,'read_response_data_id_ready_and_status_verified':True})
assert len(rows)==168
record={'passed':True,'actual_uart_response_paths':len(rows),'rows':rows,
        'production_verification_sha256':sha(work/'production-verification.json')}
(work/'response-wiring-verification.json').write_text(json.dumps(record,indent=2)+'\n');print('verified UART response paths',len(rows))
