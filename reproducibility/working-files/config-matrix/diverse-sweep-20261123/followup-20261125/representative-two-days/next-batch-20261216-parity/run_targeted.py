"""Run the selected indices in the parent manifest's append-only ledger."""
from generate import *
import run_batch as rb
import csv, shutil, time
from audit_history import key

dest=OUT/'targeted'
run=OUT/'run'
record=rb.runner.record
def main():
    summary,rows,_=rb.preflight()
    selection=read(dest/'selection.json')
    assert selection['parent_sha256']==summary['manifest_sha256']
    assert selection['csv_sha256']==matrix.digest(dest/'matrix.csv')
    assert selection['scan_sha256']==matrix.digest(dest/'history.jsonl')
    ids=selection['indices']
    assert len(ids)==len(set(ids))==selection['count']
    hist={(t,b,tuple(r),n) for (t,b,r,n),ex,pl in lines(dest/'history.jsonl')}
    with open(dest/'matrix.csv') as stream:
        records=list(csv.DictReader(stream))
    assert [int(x['index']) for x in records]==ids
    for i,item in zip(ids,records):
        r=rows[i]
        c=r['case']
        assert (item['target'],item['platform'],item['profile'])==(c['target'],c['platform'],r['effective_profile'])
        assert key(c['target'],c['platform'],c['settings'],set(),True) not in hist
    print('Verified',len(ids),'targeted cases',flush=True)
    if sys.argv[1:]==['--check']:return
    assert not sys.argv[1:]
    env=os.environ.copy()
    env['RISCV']=str(ROOT/'.conda-env/riscv-tools')
    env['PATH']=f"{ROOT/'.conda-env/bin'}:{env['RISCV']}/bin:"+env.get('PATH','')
    with (run/'runner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        journal=run/'ledger.jsonl'
        events=list(lines(journal)) if journal.exists() else []
        done={e['index']:e for e in events if e['event']=='terminal'}
        assert all(e['manifest_sha256']==summary['manifest_sha256'] for e in events if e['event']=='batch_started')
        with journal.open('a') as stream:
            if not events:record(stream,'batch_started',manifest_sha256=summary['manifest_sha256'],case_count=len(rows))
            record(stream,'targeted_started',selection_sha256=matrix.digest(dest/'selection.json'),indices=ids)
            for i in ids:
                if i in done:continue
                row=rows[i]
                work=run/f'case-{i:05d}'
                work.mkdir(exist_ok=True)
                candidate=work/'candidate'
                if candidate.exists():candidate.rename(work/f'interrupted-{time.time_ns()}')
                timeout=max(900,4*row['estimate_seconds'])
                data=dict(index=i,case=row['case'],stage=row['batch_stage'])
                record(stream,'started',**data,timeout_seconds=timeout)
                receipt=matrix.execute(row['argv'],work,timeout,env)
                audit=None
                error=None
                if receipt['returncode']:
                    error='Compiler timed out' if receipt['timeout'] else 'Compiler returned an error'
                else:
                    try:audit=rb.audit_case(row,candidate)
                    except Exception as exc:error=repr(exc)
                terminal=dict(**data,status='failed' if error else 'audited',diagnostic=error,elapsed_seconds=receipt['seconds'],
                              compiler=receipt,audit=audit,failure_workspace=str(candidate) if error else None)
                record(stream,'terminal',**terminal)
                done[i]=terminal
                print(i,terminal['status'],error or '',flush=True)
                if not error and candidate.is_dir():shutil.rmtree(candidate)
            record(stream,'targeted_progress',completed=len(ids),total=len(ids),counts=Counter(done[i]['status'] for i in ids))
if __name__=='__main__':main()
