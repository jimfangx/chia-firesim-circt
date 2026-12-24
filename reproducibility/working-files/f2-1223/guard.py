from common import *
import boto3
from botocore.config import Config
farms=read(D/'farms.json')
tags={t:farms[t]['tag'] for t in targets}
assert len(set(tags.values()))==len(targets)
for t,tag in tags.items():
    assert re.fullmatch('chia-f2-'+re.escape(t)+'-[a-f0-9]{12}',tag)
ec2=boto3.client('ec2',region_name='us-west-2',config=Config(connect_timeout=6,read_timeout=15,retries={'max_attempts':3}))
def live(selected):
    allowed={tags[t] for t in selected}
    if not allowed:return {}
    found={}
    for page in ec2.get_paginator('describe_instances').paginate(Filters=[
        dict(Name='tag:fsimcluster',Values=sorted(allowed)),
        dict(Name='instance-type',Values=['f2.6xlarge']),
        dict(Name='instance-state-name',Values=['pending','running','stopping','stopped','shutting-down'])]):
        for reservation in page['Reservations']:
            for h in reservation['Instances']:
                tag=next(v['Value'] for v in h['Tags'] if v['Key']=='fsimcluster')
                if tag not in allowed or h['InstanceType']!='f2.6xlarge':raise RuntimeError('unrelated host')
                if h['State']['Name']!='terminated':
                    found[h['InstanceId']]=dict(tag=tag,state=h['State']['Name'])
    return found
def terminate(selected,why):
    # Always refresh tags before cleanup. A tag is unique to a single run.
    hosts=live(selected)
    ids=[i for i,x in hosts.items() if x['state']!='shutting-down']
    if ids:
        print(now(),'terminating',ids,why,flush=True)
        ec2.terminate_instances(InstanceIds=ids)
    return hosts
def alive(lease):
    if lease.get('release') or time.time()>=lease['expires']:return False
    try:
        stat=Path('/proc',str(lease['pid']),'stat').read_text().split()
        return stat[2]!='Z' and stat[21]==lease['start']
    except FileNotFoundError:return False
def watch():
    guard=lock('watch')
    idle=0
    previous=None
    while True:
        try:
            leases={t:read(D/t/'lease.json') for t in targets if (D/t/'lease.json').is_file()}
            expired=[t for t,l in leases.items() if not alive(l)]
            if expired:terminate(expired,'released, expired, or worker gone')
            # Reap only our exact tags. Never touch other FireSim farms.
            hosts=live(targets) if leases or previous is None or idle else {}
            state_info=dict(time=now(),epoch=time.time(),pid=os.getpid(),hosts=hosts,
                            active=[t for t in leases if t not in expired],released=expired)
            write(D/'guard-status.json',state_info)
            if previous!=(hosts,expired):print(now(),hosts,expired,flush=True)
            previous=(hosts,expired)
            if (D/'queue-finished.json').exists() and not hosts and not state_info['active']:
                idle+=1
                if idle>=31:
                    write(D/'cleanup-verified.json',state_info)
                    print(now(),'EC2 confirmed empty for ten minutes',flush=True)
                    return
            else:idle=0
        except Exception:
            traceback.print_exc()
            idle=0
        time.sleep(20)
if __name__=='__main__':watch()
