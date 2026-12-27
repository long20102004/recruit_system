# PR #52: phiên theo lời mời chia sẻ với nhà tuyển dụng, phiên tự luyện riêng tư; specs/021: import câu hỏi bằng Excel
from lib import *
import subprocess,io,zipfile
def sql(db,q): return subprocess.run(['./dc.sh','exec','-T',db+'-db','mysql','--default-character-set=utf8mb4','-uroot','-phltestroot','-N','-r','hirelens_'+db,'-e',q],capture_output=True,text=True).stdout.strip()
C,Re,A=login('candidate@hirelens.local'),login('recruiter@hirelens.local'),login('admin@hirelens.local')
S='/api/interviews/sessions'; new=lambda b: call('POST',S,C,b)
def finish(se):
    for q in se['questions']: call('POST',f"{S}/{se['id']}/responses",C,{'questionId':q['questionId'],'answerText':'Dùng transaction và index, kiểm tra bằng EXPLAIN.'})
seen=lambda t,i: [call('GET',f'{S}/{i}{x}',t)[0] for x in('','/summary')]
print('-- tự luyện: riêng tư')
job=lambda t: call('POST','/api/jobs',Re,{'title':t,'description':'REST API Spring Boot','city':'Hà Nội','workType':'Hybrid','level':'Junior','status':'PUBLISHED','requiredSkills':['Java'],'preferredSkills':[],'requirements':'Java','defaultInterviewQuestions':3})[1]['id']
J=job('T8 phỏng vấn'); cv=call('GET','/api/cvs',C)[1]['cvId']; AP=call('POST',f'/api/applications/jobs/{J}',C,{'cvDocumentId':cv})[1]['id']; res=lambda: call('GET',f'/api/applications/recruiter/{AP}/interview',Re)[1]
s,p=new({'jobId':J}); ck('tự luyện theo tin, đúng 3 câu',s==200 and len(p['questions'])==3 and not p.get('applicationId'),(s,p)); finish(p); time.sleep(7)
ck('NTD không đọc được phiên tự luyện',seen(Re,p['id'])==[403,403]); ck('phiên tự luyện không thành kết quả của đơn',not (res() or {}).get('sessionId'),res())
ck('chưa được mời thì không tạo được phiên theo lời mời',400<=new({'jobId':J,'applicationId':AP})[0]<500)
print('-- theo lời mời: chia sẻ khi hoàn thành'); call('PATCH',f'/api/applications/recruiter/{AP}/status',Re,{'status':'INTERVIEW'}); time.sleep(4); n=call('GET','/api/notifications',C)[1]['content'][0]; ck('ứng viên nhận lời mời',n['title']=='Lời mời phỏng vấn',n); a=[x for x in items(call('GET','/api/applications/mine?size=100',C)[1]) if x['id']==AP][0]; ck('đơn có cờ được mời',a['interviewInvited'],a)
s,v=new({'jobId':J,'applicationId':AP}); ck('tạo phiên theo lời mời, đúng 3 câu',s==200 and len(v['questions'])==3 and v['applicationId']==AP,(s,v)); ck('đang làm dở thì NTD chưa xem được',seen(Re,v['id'])==[403,403] and not (res() or {}).get('sessionId')); finish(v); time.sleep(8)
d=res(); ck('làm xong: NTD thấy điểm, chủ đề, nhận xét từng câu',d['sessionId']==v['id'] and len(d['questions'])==3 and d['topicScores'],d); ck('NTD đọc được phiên đã hoàn thành',seen(Re,v['id'])==[200,200])
r=items(call('GET','/api/applications/recruiter?resultsOnly=true&size=100',Re)[1]); ck('có trong trang Kết quả phỏng vấn',any(x['id']==AP and x['interviewScore'] is not None for x in r),r); ck('xếp hạng tổng hợp chạy được',call('GET','/api/applications/recruiter?rank=true',Re)[0]==200)
m=[x['name'] for x in call('GET','/api/account/menus',Re)[1] if x.get('path')]; ck('menu NTD: còn Kết quả phỏng vấn, bỏ Tìm CV và Ngân hàng câu hỏi','Kết quả phỏng vấn' in m and 'Tìm & lưu CV' not in m and 'Ngân hàng câu hỏi' not in m,m)
print('-- import Excel'); I='/api/interviews/admin/questions'
s,x=call('GET',I+'/import/template',A,raw=True); ck('tải file mẫu',s==200 and x[:2]==b'PK',s); open('mau.xlsx','wb').write(x)
imp=lambda f,dry=True,ap=False,t=A: call('POST',f'{I}/import?dryRun={str(dry).lower()}&approve={str(ap).lower()}',t,files=[('file','q.xlsx','application/octet-stream',f)])
tot=lambda: call('GET',I+'?size=1',A)[1]['totalElements']
for n,t in (('NTD',Re),('ứng viên',C)): ck(f'{n} không import, không tải mẫu',imp(x,t=t)[0]==403 and call('GET',I+'/import/template',t)[0]==403)
def edit(f,subs):
    zi=zipfile.ZipFile(io.BytesIO(f)); o=io.BytesIO(); zo=zipfile.ZipFile(o,'w',zipfile.ZIP_DEFLATED)
    for i in zi.namelist():
        b=zi.read(i).decode('utf-8') if i.endswith('.xml') else zi.read(i)
        if isinstance(b,str):
            for a,c in subs: b=b.replace(a,c)
            b=b.encode()
        zo.writestr(i,b)
    zo.close(); return o.getvalue()
u=uuid.uuid4().hex[:6]; mine=edit(x,[('Dependency Injection là gì?',f'DI là gì {u}?')]); t0=tot()
s,d=imp(mine); ck('kiểm tra file hợp lệ, chưa lưu',s==200 and d=={'total':1,'imported':0,'errors':[]} and tot()==t0,(s,d))
s,d=imp(mine,False); ck('nhập: 1 câu, chờ duyệt',d.get('imported')==1 and tot()==t0+1,(s,d)); q=call('GET',I+'?q='+urllib.request.quote(u),A)[1]['content'][0]; ck('câu nhập đúng nội dung, đủ 2 tiêu chí, chưa bật',not q['approved'] and not q['enabled'] and [c['weight'] for c in q['rubric']]==[50,50] and q['level']=='Junior',q)
s,d=imp(mine,False); ck('nhập lại báo trùng đúng dòng, không lưu',d['imported']==0 and d['errors'][0]['row']==2 and 'ngân hàng' in d['errors'][0]['message'] and tot()==t0+1,(s,d))
s,d=imp(edit(x,[('Dependency Injection là gì?',f'DI duyệt {u}?')]),False,True); ck('duyệt luôn',call('GET',I+'?q='+urllib.request.quote(f'DI duyệt {u}'),A)[1]['content'][0]['enabled'],d)
s,d=imp(edit(x,[('Dependency Injection là gì?',f'DI sai {u}?'),('<t>Junior</t>','<t>Thần đồng</t>'),('<t>Lợi ích</t>','<t></t>')]),False); ck('gom nhiều lỗi, không lưu',d['imported']==0 and {(e['sheet'],e['row']) for e in d['errors']}>={('CauHoi',2),('TieuChi',3)} and tot()==t0+2,(s,d)); print('    ',d['errors'])
s,d=imp(b'khong phai excel'); ck('file không phải Excel -> 400',s==400,(s,d)); s,d=imp(b'PK'+b'0'*3_000_000); ck('file quá 2 MB -> 400',s==400 and '2 MB' in d['message'],(s,d)); s,d=call('POST',I+'/import',A); ck('không gửi file -> 4xx',400<=s<500,(s,d))
print(sum(o for _,o in R),'/',len(R),[n for n,o in R if not o])
