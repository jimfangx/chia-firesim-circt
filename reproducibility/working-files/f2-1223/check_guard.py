from unittest.mock import MagicMock,patch
import guard
from guard import D,live,terminate,os,time,alive,tags,read
from execute import check_uart,guard_current
guard_current()
lease={'start':guard.Path('/proc/self/stat').read_text().split()[21], 'pid':os.getpid(), 'expires':time.time()+500}
assert alive(lease) and not alive(dict(lease,release=True)) and not alive(dict(lease,expires=time.time()-10))
assert not alive(dict(lease,pid=99999999)) and not alive(dict(lease,start='mismatch'))
mock=MagicMock()
hosts=[dict(InstanceId='mock'+str(i),InstanceType='f2.6xlarge',Tags=[dict(Key='fsimcluster',Value=t)],State=dict(Name=s)) for i,(t,s) in enumerate([
 (tags['rocket'],'running'),(tags['shuttle'],'pending'),(tags['megaboomv3'],'stopped'),(tags['saturn_shuttle'],'shutting-down'),('mainrunfarm','running'),('megaboomv3-spec06-runfarm','running')])]
def pages(Filters):
    filters={x['Name']:x['Values'] for x in Filters}
    assert filters['instance-type']==['f2.6xlarge']
    assert set(filters['tag:fsimcluster'])<=set(tags.values())
    return [{'Reservations':[{'Instances':[h for h in hosts if h['Tags'][0]['Value'] in filters['tag:fsimcluster'] and h['State']['Name'] in filters['instance-state-name']]}]}]
mock.get_paginator.return_value.paginate.side_effect=pages
with patch.object(guard,'ec2',mock):
    terminate(['rocket'],'mock test')
    mock.terminate_instances.assert_called_once_with(InstanceIds=['mock0'])
    terminate(list(tags),'mock test')
    mock.terminate_instances.assert_called_with(InstanceIds=['mock0','mock1','mock2'])
    mock.reset_mock()
    terminate(['saturn_shuttle'],'mock test')
    mock.terminate_instances.assert_not_called()
    mock.get_paginator.return_value.paginate.side_effect=None
    mock.get_paginator.return_value.paginate.return_value=[{'Reservations':[{'Instances':[hosts[-1]]}]}]
    try:terminate(['rocket'],'mock wrong tag')
    except RuntimeError:pass
    else:raise AssertionError('accepted unrelated tag')
    mock.terminate_instances.assert_not_called()
print('Worker death, expiry, release, tag isolation and cleanup tests passed. No EC2 mutation.')
