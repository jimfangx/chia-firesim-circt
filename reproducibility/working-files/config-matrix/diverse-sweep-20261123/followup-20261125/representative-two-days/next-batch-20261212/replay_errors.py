"""Replay the failed recipes with a new compiler, separate from the original run."""
import concurrent.futures, fcntl, json, os, shutil, sys, threading, time
from pathlib import Path
import run_batch as rb
from generate import ROOT, OUT

summary, rows, _ = rb.preflight()
failed = [event['index'] for event in rb.lines(OUT/'run/ledger.jsonl')
          if event['event']=='terminal' and event['status']=='failed']
assert len(failed) == len(set(failed)) == 115
source = ROOT/'.local/goldengate-circt-tests/goldengate-circt'
digest = rb.matrix.digest(source)
run = OUT/'replay'/digest
run.mkdir(parents=True,exist_ok=True)
lock = (run/'lock').open('a')
fcntl.flock(lock, fcntl.LOCK_EX)
binary = run/'goldengate-circt'
if not binary.exists(): shutil.copy2(source,binary)
assert rb.matrix.digest(binary) == digest
env = os.environ.copy()
env['RISCV'] = str(ROOT/'.conda-env/riscv-tools')
env['PATH'] = f"{ROOT/'.conda-env/bin'}:{env['RISCV']}/bin:" + env.get('PATH','')
journal = run/'ledger.jsonl'
done = {e['index'] for e in rb.lines(journal) if e['event']=='terminal'} if journal.exists() else set()
mutex=threading.Lock()
def record(event, i, **fields):
    with mutex, journal.open('a') as f:
        json.dump(dict(event=event,time=time.time(),index=i,case=rows[i]['case'],compiler_sha256=digest,
                       manifest_sha256=summary['manifest_sha256'],**fields), f)
        print(file=f)
        print(time.strftime('%T'),i,event,fields.get('status',''),fields.get('diagnostic',''),flush=True)

def replay(i):
    row = rows[i]
    work=run/f'case-{i:05d}'
    candidate=work/'candidate'
    if candidate.exists(): shutil.rmtree(candidate)
    command=row['argv'].copy()
    command[0]=str(binary)
    command[command.index('--output-dir')+1]=str(candidate)
    record('started',i)
    receipt=rb.matrix.execute(command,work,max(1800,4*row['estimate_seconds']),env)
    error=None
    audit=None
    if receipt['returncode']:
        error='timeout' if receipt['timeout'] else 'compiler exit '+str(receipt['returncode'])
    else:
        try: audit=rb.audit_case(row,candidate)
        except Exception as exc: error=repr(exc)
    record('terminal', i, status='failed' if error else 'audited',diagnostic=error,
           compiler=receipt,audit=audit)
    if not error and i not in (48,105,114,663): shutil.rmtree(candidate)
    return not error

print(run,flush=True)
indices=list(map(int,sys.argv[2:])) or failed
indices.sort(key=lambda i: 'SmallNVDLA' not in rows[i]['case']['target'])
assert set(indices)<=set(failed) and len(indices)==len(set(indices))
with concurrent.futures.ThreadPoolExecutor(max_workers=int(sys.argv[1])) as pool:
    success=list(pool.map(replay,[i for i in indices if i not in done]))
from collections import Counter
terminals = {e['index']:e for e in rb.lines(journal) if e['event']=='terminal'}
stats = dict(compiler_sha256=digest,manifest_sha256=summary['manifest_sha256'],
    totals=dict(Counter(e['status'] for e in terminals.values())),
    missing=sorted(set(failed)-terminals.keys()),
    failures=sorted(i for i,e in terminals.items() if e['status']=='failed'),
    by_target={t:dict(Counter(e['status'] for e in terminals.values() if e['case']['target']==t))
               for t in sorted({e['case']['target'] for e in terminals.values()})})
(run/'summary.json').write_text(json.dumps(stats,indent=2)+'\n')
print(stats)
sys.exit(0 if all(success) and not stats['failures'] else 1)
