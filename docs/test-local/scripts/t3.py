from lib import *
import datetime
C,Re,A=login('candidate@hirelens.local'),login('recruiter@hirelens.local'),login('admin@hirelens.local')
cid=json.load(open('state.json'))['cid']
print('--- việc làm')
dl=lambda d:(datetime.datetime.now()+datetime.timedelta(days=d)).strftime('%Y-%m-%dT%H:%M:%S')
base=dict(title='Java Backend Developer (test)',description='Phát triển REST API bằng Spring Boot cho hệ thống thanh toán\nTối ưu truy vấn MySQL',location='Quận 1',city='TP. Hồ Chí Minh',workType='Hybrid',level='Junior',minYears=2,status='PUBLISHED',requiredSkills=['Java','Spring Boot'],preferredSkills=['Docker'],requirements='Tối thiểu 2 năm kinh nghiệm ở vị trí tương đương\nThành thạo Java',responsibilities='Thiết kế API',salaryMin=15000000,salaryMax=25000000,currency='VND',headcount=2,deadline=dl(20),defaultInterviewQuestions=5)
s,j=call('POST','/api/jobs',Re,base); ck('đăng tin',s in(200,201),(s,j)); J=j['id']
s,k=call('POST','/api/jobs',Re,{**base,'title':'Mobile Kotlin Lead (test)','requiredSkills':['Kotlin','Kubernetes'],'preferredSkills':[],'requirements':'Tối thiểu 8 năm kinh nghiệm Android','minYears':8,'description':'Xây dựng ứng dụng Android','responsibilities':'Dẫn dắt nhóm mobile'}); K=k['id']
for n,b in (('tiêu đề trống',{**base,'title':''}),('lương min > max',{**base,'salaryMin':30000000}),('hạn nộp trong quá khứ',{**base,'deadline':dl(-2)}),('số lượng tuyển âm',{**base,'headcount':-3}),('số năm âm',{**base,'minYears':-1})):
    s,d=call('POST','/api/jobs',Re,b); ck(f'{n} bị từ chối',400<=s<500,(s,str(d)[:160]))
s,d=call('POST','/api/jobs',C,base); ck('ứng viên không đăng được tin',s==403,s)
s,d=call('GET',f'/api/jobs/{J}'); ck('khách xem được tin mới',s==200)
s,d=call('GET','/api/jobs?q=Kotlin'); ck('tìm việc theo từ khoá',any(x['id']==K for x in items(d)),[x['title'] for x in items(d)][:5])
print('--- ghép CV (bge-m3 thật)')
for i in range(30):
    s,m=call('POST','/api/matching/mine/refresh',C)
    if s==200 and any(x['jobId']==J for x in items(m)): break
    time.sleep(3)
m=items(m) if s==200 else []; ck('ứng viên xem việc phù hợp',s==200 and m,(s,m)); print('    ',[(x['jobTitle'][:30],x['overallScore'],x['band']) for x in m[:8]])
jj=[x for x in m if x['jobId']==J]; kk=[x for x in m if x['jobId']==K]
ck('có tin Java vừa đăng',jj); 
if jj and kk: ck('tin Java điểm cao hơn tin Kotlin',jj[0]['overallScore']>kk[0]['overallScore'],(jj[0]['overallScore'],kk[0]['overallScore']))
if jj:
    print('    ',{a:jj[0].get(a) for a in ('matchedSkills','missingSkills','partialSkills','skillsScore','semanticScore')}); s,e=call('GET',f"/api/matching/{jj[0]['id']}/explanation",C); ck('giải thích cho ứng viên, ẩn điểm',s==200 and e['score'] is None,(s,e)); print('     ',str(e.get('text'))[:260].replace('\n',' / '))
    s,_=call('GET',f"/api/matching/{jj[0]['id']}/explanation",login(json.load(open('state.json'))['em'],'Matkhau@456')); ck('người khác không xem được giải thích',s in(403,404),s)
print('--- nộp đơn')
s,a=call('POST',f'/api/applications/jobs/{J}',C,{'cvDocumentId':cid,'coverLetter':'Xin chào'}); ck('nộp đơn',s in(200,201),(s,a)); AP=a.get('id')
s,d=call('POST',f'/api/applications/jobs/{J}',C,{'cvDocumentId':cid}); ck('nộp trùng -> 409',s==409,(s,d))
s,d=call('POST',f'/api/applications/jobs/{J}',login(json.load(open('state.json'))['em'],'Matkhau@456'),{'cvDocumentId':cid}); ck('dùng CV người khác bị chặn',400<=s<500,(s,d))
s,d=call('GET','/api/applications/recruiter',Re); ck('nhà tuyển dụng thấy đơn',any(x['id']==AP for x in items(d)),str(d)[:200])
for p in (f'/api/applications/recruiter/{AP}',f'/api/applications/recruiter/{AP}/matching',f'/api/applications/recruiter/{AP}/review',f'/api/applications/{AP}/cv-file',f'/api/applications/{AP}/history'):
    s,d=call('GET',p,Re); ck('NTD GET '+p.split(str(AP))[-1],s==200,(s,d)) ; 
s,r=call('POST',f'/api/matching/jobs/{J}/refresh',Re,{}); r=items(r) if s==200 else r; ck('NTD xếp hạng ứng viên',s==200 and r,(s,r))
if s==200 and r:
    ck('điểm hai chiều bằng nhau',abs(r[0]['overallScore']-jj[0]['overallScore'])<1e-6,(r[0]['overallScore'],jj[0]['overallScore'])); s,e=call('GET',f"/api/matching/{r[0]['id']}/explanation",Re); ck('giải thích HR có điểm',s==200 and isinstance(e['score'],int),(s,e)); print('     ',str(e.get('text'))[:300].replace('\n',' / '))
s,d=call('PATCH',f'/api/applications/recruiter/{AP}/status',Re,{'status':'REVIEWING'}); ck('chuyển đang xem xét',s==200,(s,d))
s,d=call('PATCH',f'/api/applications/recruiter/{AP}/status',Re,{'status':'INTERVIEW'}); ck('mời phỏng vấn',s==200,(s,d))
s,d=call('PATCH',f'/api/applications/recruiter/{AP}/status',Re,{'status':'SUBMITTED'}); ck('không lùi trạng thái',400<=s<500,(s,d))
s,d=call('PATCH',f'/api/applications/recruiter/{AP}/status',C,{'status':'HIRED'}); ck('ứng viên không tự đổi trạng thái',s==403,s)
time.sleep(3); s,d=call('GET','/api/notifications',C); ck('ứng viên nhận thông báo',len(items(d))>=2,str(d)[:200]); print('     ',[(x.get('type'),x.get('title')) for x in items(d)][:5])
print('--- phỏng vấn (BERTScore thật)')
s,se=call('POST','/api/interviews/sessions',C,{'applicationId':AP,'jobId':J}); ck('tạo buổi phỏng vấn theo đơn',s in(200,201),(s,se)); ck('số câu theo cài đặt tin = 5',len(se['questions'])==5,len(se['questions'])); 
Q=se['questions']; print('      số câu',len(Q))
import subprocess
def sql(db,q): return subprocess.run(['./dc.sh','exec','-T',db+'-db','mysql','--default-character-set=utf8mb4','-uroot','-phltestroot','-N','-r','hirelens_'+db,'-e',q],capture_output=True,text=True).stdout
for i,q in enumerate(Q):
    ref=sql('interview',f"select replace(reference_answer,'\\n',' ') from interview_questions where id={q['questionId']}").strip()
    ans=ref if i%3==0 else 'Em không biết câu này ạ.' if i%3==1 else ' '.join(ref.split()[:max(8,len(ref.split())//2)])
    kind=['đáp án mẫu','không biết','nửa đáp án'][i%3]
    s,e=call('POST',f"/api/interviews/sessions/{se['id']}/responses",C,{'questionId':q['questionId'],'answerText':ans})
    if s!=200: ck(f'chấm câu {i+1}',False,(s,e)); continue
    tot=round(sum(c['points'] for c in e['criterionResults']),2); ok=abs(tot-e['predictedScore'])<.011 and (e['predictedScore']>=7 if i%3==0 else e['predictedScore']<=1 if i%3==1 else True)
    ck(f"câu {i+1} ({kind}): điểm {e['predictedScore']} = tổng tiêu chí {tot}",ok,'' if ok else str(e)[:300])
s,d=call('POST',f"/api/interviews/sessions/{se['id']}/responses",C,{'questionId':Q[0]['questionId'],'answerText':'   '}); ck('câu trả lời trống bị từ chối',400<=s<500,(s,d))
s,d=call('POST',f"/api/interviews/sessions/{se['id']}/responses",C,{'questionId':Q[0]['questionId'],'answerText':'a'*4001}); ck('trả lời quá 4000 ký tự bị từ chối',400<=s<500,(s,d))
s,d=call('GET',f"/api/interviews/sessions/{se['id']}/summary",C); ck('tổng kết phỏng vấn',s==200 and d['answeredQuestions']==len(Q),(s,str(d)[:200])); print('      TB',d.get('averageScore'),d.get('status'))
s,_=call('GET',f"/api/interviews/sessions/{se['id']}",login(json.load(open('state.json'))['em'],'Matkhau@456')); ck('người khác không xem được buổi phỏng vấn',s in(403,404),s)
s,d=call('GET',f'/api/applications/recruiter/{AP}/interview',Re); ck('NTD xem kết quả phiên theo lời mời, có nhận xét từng câu',s==200 and len(d['questions'])==len(Q),(s,d))
json.dump({**json.load(open('state.json')),'J':J,'K':K,'AP':AP,'SE':se['id']},open('state.json','w'))
print(sum(o for _,o in R),'/',len(R),[n for n,o in R if not o])
