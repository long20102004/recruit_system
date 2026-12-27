from lib import *
import os,subprocess,datetime
def sql(q): return subprocess.run(['./dc.sh','exec','-T','recruitment-db','mysql','--default-character-set=utf8mb4','-uroot','-phltestroot','-N','-r','hirelens_recruitment','-e',q],capture_output=True,text=True).stdout.strip()
C,Re,A=login('candidate@hirelens.local'),login('recruiter@hirelens.local'),login('admin@hirelens.local')
now=datetime.datetime.now(); dl=lambda d:(now+datetime.timedelta(days=d)).strftime('%Y-%m-%dT23:59:59')
base=dict(title='Java Backend Developer (test)',description='Phát triển REST API bằng Spring Boot',location='Số 5 Lê Lợi',city='Đà Nẵng',workType='Hybrid',level='Junior',minYears=2,status='PUBLISHED',requiredSkills=['Java'],preferredSkills=[],requirements='Java',responsibilities='API',salaryMin=15000000,salaryMax=25000000,currency='VND',headcount=2,deadline=dl(20),defaultInterviewQuestions=5)
s,j=call('POST','/api/jobs',Re,base); ck('đăng tin',s==200,(s,j)); J=j['id']
print('-- 3 lộ tin'); s,d=call('POST','/api/jobs',Re,{**base,'status':'DRAFT','title':'NHAP'}); D=d['id']
for who,t in(('khách',None),('ứng viên',C)): ck(f'{who} không xem được tin nháp',call('GET',f'/api/jobs/{D}',t)[0]==404)
s,x=call('GET','/api/jobs?status=DRAFT'); ck('danh sách công khai từ chối status=DRAFT',s==400,(s,x)); ck('chủ tin vẫn mở được nháp',call('GET',f'/api/jobs/mine/{D}',Re)[0]==200)
call('POST',f'/api/admin/jobs/{J}/lock',A,{'reason':'x','note':'ghi chú nội bộ'}); ck('tin bị khoá ẩn với khách',call('GET',f'/api/jobs/{J}')[0]==404); ck('chủ tin vẫn xem được tin bị khoá',call('GET',f'/api/jobs/mine/{J}',Re)[0]==200); call('POST',f'/api/admin/jobs/{J}/unlock',A); ck('mở khoá thì hiện lại',call('GET',f'/api/jobs/{J}')[0]==200)
print('-- 4 múi giờ'); p=datetime.datetime.fromisoformat(call('GET',f'/api/jobs/{J}')[1]['postedAt']); ck('ngày đăng đúng giờ VN',abs((datetime.datetime.now()-p).total_seconds())<300,p); r=sql(f'select posted_at,deadline,now() from jobs where id={J}'); print('   DB:',r); ck('DB lưu hạn nộp 23:59:59','23:59:59' in r,r); ck('giờ DB = giờ VN',abs((datetime.datetime.now()-datetime.datetime.fromisoformat(r.split('\t')[2])).total_seconds())<60)
ck('API trả đúng hạn nộp đã nhập',call('GET',f'/api/jobs/{J}')[1]['deadline']==dl(20))
sql(f"update jobs set deadline='2027-01-06 06:59:59' where id={D}"); subprocess.run(['./dc.sh','exec','-T','recruitment-db','mysql','-uroot','-phltestroot','hirelens_recruitment','-e',open(os.environ['REPO']+'/backend/recruitment-service/src/main/resources/db/migration/V27__job_city.sql').read().split('-- Container')[1].split('\n',2)[2]],check=True); ck('migration sửa hạn nộp cũ bị lệch',sql(f'select deadline from jobs where id={D}')=='2027-01-05 23:59:59',sql(f'select deadline from jobs where id={D}'))
print('-- 5 thành phố'); ck('trả đúng thành phố',j['city']=='Đà Nẵng' and j['location']=='Số 5 Lê Lợi',(j['city'],j['location'])); f=lambda c:[x['id'] for x in items(call('GET','/api/jobs?size=50&city='+urllib.request.quote(c))[1])]; ck('lọc Đà Nẵng ra tin',J in f('Đà Nẵng')); ck('lọc Hồ Chí Minh không ra tin này, vẫn ra tin cũ',J not in f('TP. Hồ Chí Minh') and 1 in f('TP. Hồ Chí Minh'),f('TP. Hồ Chí Minh'))
print('-- 6 kiểm tra dữ liệu')
for n,b in (('lương min > max',{'salaryMin':30000000}),('hạn nộp đã qua',{'deadline':dl(-2)}),('số lượng âm',{'headcount':-3}),('số năm âm',{'minYears':-1}),('13 câu phỏng vấn',{'defaultInterviewQuestions':13}),('tiêu đề trống',{'title':''})):
    s,d=call('POST','/api/jobs',Re,{**base,**b}); s2,d2=call('PUT',f'/api/jobs/{J}',Re,{**base,**b}); ck(f'{n}: {d.get("message")}',s==400 and s2==400,(s,d,s2,d2))
print('-- 9 mã lỗi')
for m,p,t,e in (('GET','/api/jobs/abc',None,400),('GET','/api/applications/abc',C,400),('DELETE','/api/auth/login',C,405),('GET','/api/jobs/1/khongco',C,404),('GET','/api/interviews/sessions/abc',C,400)):
    s,d=call(m,p,t); ck(f'{m} {p} -> {e}: {d.get("message") if isinstance(d,dict) else d}',s==e,(s,d))
open('big.pdf','wb').write(b'%PDF-1.4'+b'0'*30_000_000); open('m.pdf','wb').write(b'%PDF-1.4'+b'0'*12_000_000)
for fn in('m.pdf','big.pdf'):
    o=subprocess.run(['curl','-s','-w',' %{http_code}','-H','Authorization: Bearer '+C,'-F',f'file=@{fn};type=application/pdf',B+'/api/cvs/documents'],capture_output=True,text=True).stdout; ck(f'file {fn} -> 413',o.endswith('413'),o)
json.dump({'J':J,'D':D},open('v.json','w')); print(sum(o for _,o in R),'/',len(R),[n for n,o in R if not o])
