from lib import *
import subprocess,threading
st=json.load(open('state.json')); C,Re,A=login('candidate@hirelens.local'),login('recruiter@hirelens.local'),login('admin@hirelens.local'); U=login(st['em'],'Matkhau@456'); K=st['K']; pdf=open('cv.pdf','rb').read()
dc=lambda *a: subprocess.run(['./dc.sh',*a],capture_output=True,text=True)
print('--- tin khoá / nháp với khách')
call('POST',f'/api/admin/jobs/{K}/lock',A,{'reason':'FRAUD','note':'ghi chú nội bộ của admin'}); s,d=call('GET',f'/api/jobs/{K}'); print('khoá, khách xem:',s,{k:d.get(k) for k in('status','lockReason','lockNote','title')} if s==200 else d); s,l=call('GET','/api/jobs?size=50'); print('   có trong danh sách công khai:',any(x['id']==K for x in items(l))); call('POST',f'/api/admin/jobs/{K}/unlock',A)
s,dr=call('POST','/api/jobs',Re,{'title':'TIN NHÁP BÍ MẬT','status':'DRAFT','location':'Số 5 Lê Lợi','city':'Đà Nẵng','requiredSkills':['Java'],'preferredSkills':[]}); s,d=call('GET',f"/api/jobs/{dr['id']}"); print('nháp, khách xem:',s,str(d)[:120])
print('thành phố gửi Đà Nẵng, địa chỉ "Số 5 Lê Lợi" -> trả về city =',dr['city'],'| hot =',dr['hot'])
call('PUT',f"/api/jobs/{dr['id']}",Re,{'title':'TIN NHÁP BÍ MẬT','status':'PUBLISHED','location':'Số 5 Lê Lợi','city':'Đà Nẵng','requiredSkills':['Java'],'preferredSkills':[]}); s,l=call('GET','/api/jobs?size=50&city='+urllib.request.quote('Đà Nẵng')); print('lọc theo Đà Nẵng có tin này:',any(x['id']==dr['id'] for x in items(l)))
s,d=call('GET','/api/jobs?size=1000000'); print('size tối đa trả về:',d.get('pageSize'))
print('--- ứng viên mới'); s,d=call('POST','/api/auth/role',U,{'role':'CANDIDATE','accountType':'CANDIDATE'}); print('chọn vai trò',s,str(d)[:100]); U=login(st['em'],'Matkhau@456'); s,d=call('POST',f"/api/applications/jobs/{st['J']}",U,{}); ck('chưa có CV không nộp được',s==400,(s,d)); s,d=call('POST','/api/matching/mine/refresh',U); print('refresh khi chưa có CV',s,d)
s,d=call('POST',f"/api/applications/jobs/{st['J']}",U,{'cvDocumentId':st['cid']}); ck('CV người khác -> bị chặn',s in(400,403,404),(s,d))
s,d=call('GET',f"/api/cvs/documents/{st['cid']}/file",U); ck('không tải được CV người khác',s in(403,404),s)
print('--- 2 tài khoản tải CV cùng lúc (model chạy 1 luồng)'); out={}
def up(n,t): a=time.time(); r=call('POST','/api/cvs/documents',t,files=[('file',n+'.pdf','application/pdf',pdf)]); out[n]=(r[0],round(time.time()-a),str(r[1])[:130] if r[0]!=200 else '')
th=[threading.Thread(target=up,args=a) for a in (('A',C),('B',U))]; [t.start() for t in th]; [t.join() for t in th]; print(out); ck('hai CV cùng lúc đều xong hoặc báo lỗi rõ',all(v[0] in(200,429,503) for v in out.values()),out)
print('--- tắt AI'); dc('stop','-t','3','cv-extraction-ai','interview-ai','cvmatch-ai')
s,d=call('POST','/api/cvs/documents',U,files=[('file','z.pdf','application/pdf',pdf)]); ck('AI trích xuất tắt -> 503, không 500',s in(502,503),(s,d)); print('    ',s,d); print('     CV sau lỗi:',[(x['title'],x['parsingStatus']) for x in call('GET','/api/cvs/documents',U)[1]])
s,d=call('POST','/api/matching/mine/refresh',C); ck('AI ghép CV tắt -> 503',s==503,(s,d)); print('    ',s,d); s,d=call('GET','/api/matching/mine',C); ck('kết quả cũ vẫn xem được',s==200 and items(d),s)
s,se=call('POST','/api/interviews/sessions',C,{'jobId':st['J'],'questionCount':2}); q=se['questions']; s,d=call('POST',f"/api/interviews/sessions/{se['id']}/responses",C,{'questionId':q[0]['questionId'],'answerText':'Câu trả lời thử khi AI tắt'}); ck('AI phỏng vấn tắt -> 503',s in(502,503),(s,d)); print('    ',s,d)
s,d=call('POST',f"/api/interviews/sessions/{se['id']}/responses/queued",C,{'questionId':q[1]['questionId'],'answerText':'Câu trả lời xếp hàng khi AI tắt'}); print('     xếp hàng:',s,d); time.sleep(6); print('     trạng thái:',call('GET',f"/api/interviews/sessions/{se['id']}/responses/{q[1]['questionId']}/status",C))
s,d=call('POST',f"/api/applications/jobs/{dr['id']}",C,{'cvDocumentId':st['cid']}); ck('AI tắt vẫn nộp đơn được',s==200,(s,d))
dc('start','cv-extraction-ai','interview-ai','cvmatch-ai')
for _ in range(60):
    if all('healthy' in dc('ps',x,'--format','{{.Status}}').stdout and 'starting' not in dc('ps',x,'--format','{{.Status}}').stdout for x in('interview-ai','cvmatch-ai')): break
    time.sleep(3)
s,d=call('POST',f"/api/interviews/sessions/{se['id']}/responses",C,{'questionId':q[0]['questionId'],'answerText':'Câu trả lời thử khi AI bật lại'}); ck('AI bật lại, trả lời tiếp được',s==200,(s,d))
for _ in range(20):
    x=call('GET',f"/api/interviews/sessions/{se['id']}/responses/{q[1]['questionId']}/status",C)[1]
    if x['status'] not in('PENDING','QUEUED','PROCESSING','RUNNING'): break
    time.sleep(3)
print('     câu xếp hàng cuối cùng:',str(x)[:160])
print(sum(o for _,o in R),'/',len(R),[n for n,o in R if not o])
