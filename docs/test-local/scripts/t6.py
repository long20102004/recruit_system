from lib import *
import subprocess,datetime,threading
st=json.load(open('state.json')); C,Re,A=login('candidate@hirelens.local'),login('recruiter@hirelens.local'),login('admin@hirelens.local'); cid=st['cid']
dc=lambda *a: subprocess.run(['./dc.sh',*a],capture_output=True,text=True)
def sql(db,q): return dc('exec','-T',db+'-db','mysql','--default-character-set=utf8mb4','-uroot','-phltestroot','-N','-r','hirelens_'+db,'-e',q).stdout.strip()
def par(fs): 
    out=[None]*len(fs); th=[threading.Thread(target=lambda i=i,f=f: out.__setitem__(i,f())) for i,f in enumerate(fs)]; [t.start() for t in th]; [t.join() for t in th]; return out
today=datetime.date.today(); base=dict(title='Edge Java',description='x',location='Số 1',city='Hà Nội',workType='Hybrid',level='Junior',minYears=0,status='PUBLISHED',requiredSkills=['Java'],preferredSkills=[],requirements='Java',responsibilities='x',currency='VND',headcount=1,defaultInterviewQuestions=12)
job=lambda **k: call('POST','/api/jobs',Re,{**base,**k})
print('-- giá trị biên của tin')
ck('lương min = max nhận',job(salaryMin=10,salaryMax=10)[0]==200); ck('chỉ có lương max nhận',job(salaryMax=10)[0]==200); ck('lương âm bị chặn',job(salaryMin=-1)[0]==400)
ck('hạn nộp hôm nay 23:59:59 nhận',job(deadline=f'{today}T23:59:59')[0]==200); ck('hạn nộp hôm qua 23:59:59 bị chặn',job(deadline=f'{today-datetime.timedelta(days=1)}T23:59:59')[0]==400)
ck('1 và 12 câu nhận, 0 bị chặn',job(defaultInterviewQuestions=1)[0]==200 and job()[0]==200 and job(defaultInterviewQuestions=0)[0]==400)
ck('số tuyển 0 bị chặn',job(headcount=0)[0]==400)
s,d=job(salaryMin=10**15); ck('lương cực lớn: báo rõ',s==400 and 'quá lớn' in d['message'],(s,d)); s,d=job(title='A'*300); ck('tiêu đề 300 ký tự: báo rõ',s==400 and '255' in d['message'],(s,d)); ck('tiêu đề 255 ký tự nhận',job(title='B'*255)[0]==200); s,d=job(city='X'*200); ck('thành phố 200 ký tự: báo rõ',s==400 and '120' in d['message'],(s,d)); s,d=job(minYears=1000); ck('1000 năm kinh nghiệm: báo rõ',s==400 and '50' in d['message'],(s,d)); s,d=job(requiredSkills=['K'*300]); ck('tên kỹ năng 300 ký tự: báo rõ',s==400 and '120' in d['message'],(s,d)); s,d=job(description='😀'*20000); ck('mô tả 20000 emoji vượt cột TEXT -> 400',s==400,(s,str(d)[:120])); ck('mô tả 20000 chữ tiếng Việt nhận',job(description='ế'*20000)[0]==200); s,d=job(deadline='sai-ngay'); ck('ngày sai định dạng -> 400',s==400,(s,d))
s,j=job(title='<script>alert(1)</script> 🚀 Đặng',requiredSkills=['C++','C#']); ck('tiêu đề có HTML, emoji, kỹ năng C++',s==200 and '🚀' in j['title'] and set(j['requiredSkills'])=={'C++','C#'},(s,j)); X=j['id']
for q in ("%","_","' OR 1=1 --","\\","🚀","a"*500): s,d=call('GET','/api/jobs?keyword='+urllib.request.quote(q)); ck(f'tìm việc với {q[:12]!r} không lỗi',s==200,(s,d))
print('-- vòng đời tin'); s,e=job(title='Edge het han'); E=e['id']; sql('recruitment',f"update jobs set deadline=now()-interval 1 minute where id={E}")
ck('không mở lại tin quá hạn',call('PATCH',f'/api/jobs/{E}/status',Re,{'status':'PUBLISHED'})[0]==400); ck('gia hạn thì mở lại',call('POST',f'/api/jobs/{E}/renew',Re,{})[1].get('status')=='PUBLISHED'); ck('gia hạn về quá khứ bị chặn',call('POST',f'/api/jobs/{E}/renew',Re,{'deadline':'2020-01-01T00:00:00'})[0]==400)
ck('NTD không tự khoá tin',call('PATCH',f'/api/jobs/{E}/status',Re,{'status':'LOCKED'})[0]==403); ck('không xoá tin đang đăng',call('DELETE',f'/api/jobs/{E}',Re)[0]==400)
call('POST',f'/api/admin/jobs/{E}/lock',A,{'reason':'x'}); ck('tin khoá: NTD không sửa / mở lại / gia hạn',[call('PUT',f'/api/jobs/{E}',Re,base)[0],call('PATCH',f'/api/jobs/{E}/status',Re,{'status':'PUBLISHED'})[0],call('POST',f'/api/jobs/{E}/renew',Re,{})[0]]==[400]*3); call('POST',f'/api/admin/jobs/{E}/unlock',A)
ck('khoá tin không có lý do bị chặn',call('POST',f'/api/admin/jobs/{E}/lock',A,{'reason':''})[0]==400)
print('-- phỏng vấn'); call('POST',f'/api/applications/jobs/{E}',C,{'cvDocumentId':cid}); s,se=call('POST','/api/interviews/sessions',C,{'jobId':E}); ck('12 câu theo cài đặt tin',s==200 and len(se['questions'])==12,(s,len(se.get('questions',[])))); q=se['questions'][0]['questionId']
r=par([lambda: call('POST',f"/api/interviews/sessions/{se['id']}/responses",C,{'questionId':q,'answerText':'Trả lời cùng lúc'})[0]]*4); n=sql('interview',f"select count(*) from interview_responses r join interview_session_questions q on q.id=r.session_question_id where q.session_id={se['id']} and q.question_id={q}"); ck('gửi 1 câu 4 lần cùng lúc: không 500, chỉ lưu 1 câu trả lời',n=='1' and all(x in(200,409) for x in r),(r,n))
for n,a in (('emoji','😀'*50),('1 ký tự','a'),('đúng 4000 ký tự','Java '*800),('HTML','<b onclick=x>Java</b>')): qi=se['questions'][1+['emoji','1 ký tự','đúng 4000 ký tự','HTML'].index(n)]['questionId']; s,d=call('POST',f"/api/interviews/sessions/{se['id']}/responses",C,{'questionId':qi,'answerText':a}); ck(f'trả lời {n}',s==200 and 0<=d['predictedScore']<=10 and abs(sum(c['points'] for c in d['criterionResults'])-d['predictedScore'])<.011,(s,str(d)[:200]))
ck('câu không thuộc phiên -> 4xx',400<=call('POST',f"/api/interviews/sessions/{se['id']}/responses",C,{'questionId':99999,'answerText':'x'})[0]<500); ck('0 và 13 câu bị chặn',[call('POST','/api/interviews/sessions',C,{'jobId':E,'questionCount':n})[0] for n in(0,13)]==[400,400])
print('-- CV'); html='<html><body></body></html>'; blank=call('POST','/forms/chromium/convert/html',None,files=[('files','index.html','text/html',html.encode())],raw=True,base='http://localhost:3100')[1]; s,d=call('POST','/api/cvs/documents',C,files=[('file','trong.pdf','application/pdf',blank)]); ck('PDF không có chữ -> báo lỗi rõ',400<=s<500,(s,d)); print('    ',s,d.get('message') if isinstance(d,dict) else d)
s,d=call('POST','/api/cvs/documents',C,files=[('file','hong.docx','application/vnd.openxmlformats-officedocument.wordprocessingml.document',b'PK\x03\x04hong')]); ck('DOCX hỏng -> 4xx',400<=s<500,(s,d))
ck('sửa CV với dữ liệu rỗng không 500',call('PUT',f'/api/cvs?cvId={cid}',C,{})[0]<500)
print('-- phiên đăng nhập'); ck('token rác -> 401',call('GET','/api/auth/me','abc.def.ghi')[0]==401); 
em=f'f{uuid.uuid4().hex[:8]}@x.test'; ck('mật khẩu yếu bị chặn',call('POST','/api/auth/register',None,{'email':em,'password':'123'})[0]==400); ck('email sai bị chặn',call('POST','/api/auth/register',None,{'email':'abc','password':'Matkhau@123'})[0]==400)
r=par([lambda: call('POST','/api/auth/register',None,{'email':em,'password':'Matkhau@123'})[0]]*5); ck('đăng ký trùng 5 lần cùng lúc: 1 tài khoản, không 500',sorted(r)==[200,409,409,409,409],r)
r=[call('POST','/api/auth/login',None,{'email':em,'password':'sai'})[0] for _ in range(12)]; ck('nhập sai nhiều lần bị chặn tạm',r[-1] in(423,429,403),r)
print('-- hạ tầng tắt'); dc('stop','-t','3','rabbitmq'); s,d=call('POST',f'/api/applications/jobs/{X}',C,{'cvDocumentId':cid}); ck('RabbitMQ tắt vẫn nộp đơn được',s==200,(s,d)); AP=d.get('id'); n0=len(items(call('GET','/api/notifications?size=100',Re)[1])); dc('start','rabbitmq')
for _ in range(40):
    n1=len(items(call('GET','/api/notifications?size=100',Re)[1]))
    if n1>n0: break
    time.sleep(3)
ck('RabbitMQ bật lại, thông báo được gửi bù',n1>n0,(n0,n1))
dc('stop','-t','3','redis'); s,_=call('GET','/api/jobs/mine',Re); s2,d2=call('POST','/api/auth/login',None,{'email':'candidate@hirelens.local','password':'demo1234'}); ck('Redis tắt: đang đăng nhập vẫn dùng được',s==200,s); print('     đăng nhập mới khi Redis tắt:',s2,str(d2)[:80] if s2!=200 else ''); dc('start','redis'); time.sleep(4); ck('Redis bật lại bình thường',call('POST','/api/auth/login',None,{'email':'candidate@hirelens.local','password':'demo1234'})[0]==200)
print('-- nâng cấp database cũ lên V27'); n=sql('recruitment','select count(*) from jobs'); sql('recruitment',f"alter table jobs drop column city; alter table candidate_profiles drop column preferred_work_locations; delete from flyway_schema_history where version in ('27','28','29'); update jobs set deadline='2027-01-06 06:59:59' where id={X}; update jobs set deadline='2027-01-06 21:30:00' where id={E}"); dc('restart','recruitment-service')
for _ in range(60):
    if call('GET','/api/jobs')[0]==200: break
    time.sleep(2)
ck('dữ liệu còn đủ, hạn lệch được sửa, hạn khác giữ nguyên',sql('recruitment','select count(*) from jobs')==n and sql('recruitment',f'select deadline from jobs where id in({X},{E}) order by id={X} desc')=='2027-01-05 23:59:59\n2027-01-06 21:30:00',sql('recruitment',f'select id,deadline from jobs where id in({X},{E})')); ck('tin cũ không có cột city vẫn hiện',call('GET',f'/api/jobs/{E}')[0]==200)
print(sum(o for _,o in R),'/',len(R),[n for n,o in R if not o])
