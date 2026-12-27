from lib import *
import subprocess
C,Re=login('candidate@hirelens.local'),login('recruiter@hirelens.local'); dc=lambda *a: subprocess.run(['./dc.sh',*a],capture_output=True,text=True)
ap=[x for x in items(call('GET','/api/applications/mine?size=50',C)[1]) if x['status']=='SUBMITTED'][0]['id']
N=lambda: call('GET','/api/notifications?size=100',C)[1]['totalElements']; n0=N()
dc('stop','-t','3','rabbitmq'); s,d=call('PATCH',f'/api/applications/recruiter/{ap}/status',Re,{'status':'REVIEWING'}); ck('RabbitMQ tắt vẫn đổi được trạng thái đơn',s==200,(s,d)); time.sleep(8); n1=N(); dc('start','rabbitmq'); t=time.time()
while time.time()-t<150 and N()==n0: time.sleep(3)
n2=N(); ck(f'bật lại sau {round(time.time()-t)}s: ứng viên nhận đúng 1 thông báo bù',n1==n0 and n2==n0+1,(n0,n1,n2)); time.sleep(10); ck('không gửi trùng',N()==n0+1,N())
