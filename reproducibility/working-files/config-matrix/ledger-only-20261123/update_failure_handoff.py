#!/usr/bin/env python3
"""Continuously reconcile diverse-sweep failures into the handoff ledger."""
import datetime, hashlib, json, os, pathlib, time
Q=pathlib.Path(__file__).resolve().parents[1]/'diverse-sweep-20261123/queue'
H=Q/'failure-handoff.json'
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def reconcile():
 rows=[json.loads(s) for s in (Q/'results.jsonl').read_text().splitlines() if s.strip()]
 starts={x['case_id']:x for x in rows if x.get('event')=='started'}
 h=json.loads(H.read_text()); known={x['case_id'] for x in h.get('failures',[])}
 for t in (x for x in rows if x.get('event')=='terminal' and x.get('status')=='failed' and x['case_id'] not in known):
  s=starts[t['case_id']];case=t['case'];summary=t.get('summary') or {};counts=summary.get('counts',{});lp=pathlib.Path(t['log']);kind='runner_integrity_failed' if not counts else ('compile_failed' if counts.get('compile_failed') else 'elaboration_failed')
  candidates=[]
  for rp in Q.glob('inventory-*/rows/*/result.json'):
   try:r=json.loads(rp.read_text())
   except Exception:continue
   if r.get('target')==case['target'] and r.get('platform')==case['platform'] and r.get('settings')==case['settings'] and r.get('compiler_sha256')==summary.get('compiler_sha256') and r.get('status') in ('compile_failed','elaboration_failed'):candidates.append((rp,r))
  receipt={'status':kind,'native_receipt_available':len(candidates)==1,'summary':summary,'runner_log':str(lp)}
  if len(candidates)==1:
   rp,r=candidates[0];receipt={'status':r['status'],'native_receipt':str(rp),'native_receipt_sha256':sha(rp),'native_result':r,'summary':summary,'runner_log':str(lp)}
  record={'index':t.get('index'),'case_id':t['case_id'],'case':case,'compiler_sha256':summary.get('compiler_sha256'),'runner_command':s.get('command',[]),'runner_log':str(lp),'runner_log_sha256':sha(lp) if lp.exists() else None,'summary_counts':counts,'failure_receipt':receipt}
  h['failures'].append(record);known.add(t['case_id'])
 # Merge any activation failures already audited.
 activation={x['case_id']:x for x in h.get('activation_failures',[])}
 ap=Q/'activation-audit.jsonl'
 if ap.exists():
  for a in (json.loads(s) for s in ap.read_text().splitlines() if s.strip()):
   ar=a.get('result') or {}; counter=(ar.get('semantic') or {}).get('counter') or {}
   if (ar.get('status') in ('activation_missing','audit_error') or counter.get('status')=='activation_missing') and a['case_id'] not in activation:
    term=next((x for x in rows if x.get('event')=='terminal' and x['case_id']==a['case_id']),{})
    activation[a['case_id']]={'index':term.get('index'),'case_id':a['case_id'],'case':term.get('case'),'compiler_sha256':(term.get('summary') or {}).get('compiler_sha256'),'activation_result':ar}
 h['activation_failures']=sorted(activation.values(),key=lambda x:x.get('index',-1));h['activation_failure_count']=len(activation)
 cats={}
 for r in h['failures']:
  counts=r.get('summary_counts') or {};st=r.get('failure_receipt',{}).get('status')
  if st not in ('compile_failed','elaboration_failed','runner_integrity_failed'):
   st='compile_failed' if counts.get('compile_failed') else ('elaboration_failed' if counts.get('elaboration_failed') else 'runner_integrity_failed')
  key=json.dumps({st:1},sort_keys=True);cats[key]=cats.get(key,0)+1
 h['failure_categories']=cats;h['failure_count']=len(h['failures']);h['compile_failure_count']=sum(v for k,v in cats.items() if any(x in k for x in ('compile_failed','elaboration_failed')));h['runner_integrity_failure_count']=cats.get('{"runner_integrity_failed": 1}',0)
 h['terminal_case_count']=sum(x.get('event')=='terminal' for x in rows)
 if h['failures']:
  latest=max(h['failures'],key=lambda x:x.get('index',-1) if x.get('index') is not None else -1);h['latest_failure_index']=latest.get('index');h['latest_failure_case_id']=latest['case_id']
 h['generated_at_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();tmp=H.with_suffix('.json.tmp');tmp.write_text(json.dumps(h,indent=2,sort_keys=True)+'\n');os.replace(tmp,H)
 return h
while True:
 h=reconcile();print(h['terminal_case_count'],h['failure_count'],h['activation_failure_count'],flush=True);time.sleep(30)
