from common import *
import boto3
sys.path.insert(0,str(deploy))
from awstools.awstools import aws_resource_names
assert not aws_resource_names().get('runfarmprefix') and not os.environ.get('FIRESIM_RUNFARM_PREFIX')
assert boto3.session.Session().region_name=='us-west-2'
ec2=boto3.client('ec2')
assert not (D/'farms.json').exists()
farms={}
for t in targets:
    d=D/t
    spec=design(t)
    d2=D/'workloads'/t
    d2.mkdir(parents=True,exist_ok=False)
    tag,path=fs.runtime(repo,t,d2,spec,read(source/'prepared'/t/'frozen-inputs.json'))
    data=yaml.safe_load(path.read_text())
    overrides=data['run_farm']['recipe_arg_overrides']
    assert overrides['run_farm_hosts_to_use']==[{'f2.6xlarge':1}] and overrides['run_farm_tag']==tag
    assert data['workload']['terminate_on_completion'] and not data['metasimulation']['metasimulation_enabled']
    assert data['target_config']['default_hw_config']==spec['recipe_name']
    overrides['launch_instances_timeout_minutes']=12
    path.write_text(yaml.safe_dump(data,sort_keys=False))
    wp=d2/'runtime-inputs.json'
    inp=read(wp)
    inp['runtime']=fs.record(path)
    write(wp,inp)
    farms[t]=dict(tag=tag,inputs=fs.record(wp))
    print(t,tag,flush=True)
assert len(set(r['tag'] for r in farms.values()))==4
assert not ec2.describe_instances(Filters=[dict(Name='tag:fsimcluster',Values=[r['tag'] for r in farms.values()])])['Reservations']
write(D/'farms.json',farms)
