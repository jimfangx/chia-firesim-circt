from pathlib import Path
import hashlib, json, re
root=Path.cwd();work=root/'.local/config-matrix/multi-tsi'
def load(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def calls(body,kind):
    return [{n:v.strip() for n,v in re.findall(r'\.(\w+)\s*\(\s*([^()]*)\s*\)',m[1])}
            for m in re.finditer(r'\b'+re.escape(kind)+r'\s+\w+\s*\((.*?)\);',body,re.S)]
rows=[];proof=load(work/'production-verification.json')
assert proof['passed']
for row in proof['rows']:
    receipt=Path(row['receipt']);sv=receipt.parent/'candidate/FireSim-generated.sv'
    modules=dict(re.findall(r'^module (\w+)\b(.*?)^endmodule',re.sub(r'//[^\n]*','',sv.read_text()),re.M|re.S))
    if not row['tsi_count']:
        assert not any(n.startswith('GGTSI') for n in modules);continue
    owners=[b for b in modules.values() if calls(b,'GGTSIMCRFile')];assert len(owners)==1;owner=owners[0]
    writes=calls(owner,'GGControlWriteArbiter');reads=calls(owner,'GGControlReadArbiter')
    assert len(writes)==len(reads)==1;writes=writes[0];reads=reads[0]
    for region in row['tsi_regions']:
        i=region['index'];slave=region['slave'];name='GGTSIMCRFile'+('_'+str(i) if i else '')
        adapters=calls(owner,name);assert len(adapters)==1;adapter=adapters[0]
        for channel,mapping,members in [('b',writes,['valid','ready','bits_id','bits_resp','bits_user']),
                                        ('r',reads,['valid','ready','bits_id','bits_data','bits_resp','bits_user','bits_last'])]:
            for member in members:
                port='nasti_'+channel+'_'+member;expected=mapping[f'in_{slave}_{member}']
                if adapter[port]==expected:continue
                literal=re.search(r'\bassign\s+'+port+r'\s*=\s*([^;]+);',modules[name])
                assert literal and literal[1].strip()==expected,(row['platform'],i,port,adapter[port],expected)
        engine=calls(owner,'GGTSITokenEngine'+('_'+str(i) if i else ''));bank=calls(owner,'GGTSIMMIOBank'+('_'+str(i) if i else ''))
        queues=calls(owner,'GGTSIWordQueue16'+('_'+str(i) if i else ''))
        assert len(engine)==len(bank)==1 and len(queues)==2
        engine=engine[0];bank=bank[0]
        for member in ['step_size','start','done']:assert engine['control_'+member]==bank['control_'+member]
        inbound=[q for q in queues if q['deq_ready']==engine['inBuf_io_deq_ready']]
        outbound=[q for q in queues if q['enq_valid']==engine['outBuf_io_enq_valid']]
        assert len(inbound)==len(outbound)==1 and inbound!=outbound
        inbound=inbound[0];outbound=outbound[0]
        for member in ['ready','valid','bits']:
            assert inbound['deq_'+member]==engine['inBuf_io_deq_'+member]
            assert inbound['enq_'+member]==bank['inBuf_'+member]
            assert outbound['enq_'+member]==engine['outBuf_io_enq_'+member]
            assert outbound['deq_'+member]==bank['outBuf_'+member]
        for queue in queues:assert queue['clock']==engine['clock'] and queue['reset']==engine['queueReset']
        rows.append({'receipt':str(receipt),'receipt_sha256':sha(receipt),'tsi':i,'slave':slave,
                     'independent_production_engine_queue_bank_connections_verified':True,'write_response_id_ready_and_status_verified':True,'read_response_data_id_ready_and_status_verified':True})
assert len(rows)==sum(r['tsi_count'] for r in proof['rows'])
record={'passed':True,'actual_tsi_response_paths':len(rows),'rows':rows,
        'production_verification_sha256':sha(work/'production-verification.json')}
(work/'response-wiring-verification.json').write_text(json.dumps(record,indent=2)+'\n');print('verified TSI response paths',len(rows))
