# Nơi muốn làm việc (PR #59), tính gợi ý trùng lúc, rút đơn của người khác
from lib import *
import threading,sys
st=json.load(open('state.json')); C,Re=login('candidate@hirelens.local'),login('recruiter@hirelens.local'); U=login(st['em'],'Matkhau@456')
P='/api/cvs/work-locations'; put=lambda b,t=C: call('PUT',P,t,b)
print('--- dữ liệu vào'); keep=call('GET',P,C)[1]['locations']
for n,b,exp in (('mã lạ',{'locations':['XYZ']},400),('số 0',{'locations':[0]},400),('null trong danh sách',{'locations':[None]},400),('thiếu locations',{},400),('chữ thay vì danh sách',{'locations':'HN'},400)):
    s,d=put(b); ck(f'{n} -> {exp}',s==exp,(s,d))
s,d=put({'locations':['DN','HN','HN']}); ck('trùng thì gộp',s==200 and sorted(d['locations'])==['DN','HN'],(s,d))
opts=call('GET','/api/jobs/filters')[1]['locations']; s,d=put({'locations':[o['code'] for o in opts]}); ck(f'chọn hết {len(opts)} nơi vẫn lưu được',s==200 and len(d['locations'])==len(opts),(s,str(d)[:150]))
ck('khách bị chặn',call('GET',P)[0]==401); ck('nhà tuyển dụng bị chặn',put({'locations':['HN']},Re)[0]==403)
print('--- gợi ý theo nơi'); jobs={j['id']:j for j in items(call('GET','/api/jobs?size=100')[1])}
put({'locations':[]}); s,a=call('POST','/api/matching/mine/refresh',C,{}); a=items(a); ck('toàn quốc có gợi ý',s==200 and len(a)>0,(s,str(a)[:200]))
for code,label in (('DN','Đà Nẵng'),('HCM','TP. Hồ Chí Minh'),('REMOTE','Remote'),('CB','Cao Bằng')):
    put({'locations':[code]}); s,m=call('POST','/api/matching/mine/refresh',C,{}); m=items(m); bad=[(x['jobId'],(jobs.get(x['jobId']) or {}).get('city')) for x in m if (jobs.get(x['jobId']) or {}).get('city')!=label and (jobs.get(x['jobId']) or {}).get('workType')!='Remote']
    ck(f'{label}: {len(m)} việc, đúng nơi',s==200 and not bad,(s,bad))
put({'locations':['CB']}); L=items(call('GET','/api/matching/mine?size=100',C)[1]); ck('nơi không có tin thì danh sách rỗng, không lỗi',L==[],len(L))
put({'locations':[]})
print('--- tính trùng lúc')
def par(fs):
    out=[None]*len(fs)
    def r(i): out[i]=fs[i]()
    T=[threading.Thread(target=r,args=(i,)) for i in range(len(fs))]; [t.start() for t in T]; [t.join() for t in T]; return out
bad=[]
for k in range(4):
    put({'locations':['DN'] if k%2 else []}); r=par([lambda: call('POST','/api/matching/mine/refresh',C,{})]*3); bad+=[(x[0],str(x[1])[:90]) for x in r if x[0]!=200]
ck('12 lượt tính gợi ý chồng nhau không lỗi',not bad,bad)
put({'locations':[]}); call('POST','/api/matching/mine/refresh',C,{}); L=items(call('GET','/api/matching/mine?size=100',C)[1]); ck('không trùng tin trong gợi ý',len(L)==len({x['jobId'] for x in L}),len(L))
J=[j['id'] for j in items(call('GET','/api/jobs/mine?size=50',Re)[1]) if j['status']=='PUBLISHED'][:1]
if J:
    r=par([lambda: call('POST',f'/api/matching/jobs/{J[0]}/refresh',Re,{})]*3); ck('nhà tuyển dụng xếp hạng 3 lượt chồng nhau',all(x[0]==200 for x in r),[(x[0],str(x[1])[:120]) for x in r if x[0]!=200])
    s,m=call('GET',f'/api/matching/jobs/{J[0]}?size=100',Re); m=items(m); ids=[x.get('candidateId') for x in m]; ck('không trùng ứng viên trong xếp hạng',len(ids)==len(set(ids)),ids)
print('--- rút đơn của người khác'); ap=items(call('GET','/api/applications/mine?size=50',C)[1])
if ap:
    for m,p in (('PATCH','/withdraw'),('POST','/withdraw')):
        a=call(m,f"/api/applications/{ap[0]['id']}{p}",U); b=call(m,f'/api/applications/99999999{p}',U)
        if a[0]!=405: ck('đơn người khác giống đơn không tồn tại',a==b and a[0]==404,(a,b))
put({'locations':keep}); print(sum(x[1] for x in R),'/',len(R),[x[0] for x in R if not x[1]])
