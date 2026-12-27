from lib import *
import datetime,subprocess,threading,re
st=json.load(open('state.json')); C,Re,A=login('candidate@hirelens.local'),login('recruiter@hirelens.local'),login('admin@hirelens.local'); U=login(st['em'],'Matkhau@456')
def sql(db,q): return subprocess.run(['./dc.sh','exec','-T',db+'-db','mysql','--default-character-set=utf8mb4','-uroot','-phltestroot','-N','-r','hirelens_'+db,'-e',q],capture_output=True,text=True).stdout
pdf=open('cv.pdf','rb').read(); J,K,AP,cid=st['J'],st['K'],st['AP'],st['cid']
print('--- nộp đơn: điều kiện')
s,o=call('POST','/api/jobs',Re,{'title':'Tin qua han','status':'PUBLISHED','city':'Hà Nội','requiredSkills':['Java'],'preferredSkills':[],'description':'x'}); sql('recruitment',f"update jobs set deadline=now()-interval 1 minute where id={o['id']}"); s,d=call('POST',f"/api/applications/jobs/{o['id']}",C,{'cvDocumentId':cid}); ck('tin quá hạn không nộp được',s==400 or s==409,(s,d))
s,d=call('POST',f'/api/applications/jobs/{K}',U,{}); ck('chưa có CV không nộp được',400<=s<500,(s,d)); print('     ',d)
s,d=call('POST',f'/api/admin/jobs/{K}/lock',A,{'reason':'FRAUD','note':'x'}); ck('admin khoá tin',s==200,(s,d))
s,_=call('GET',f'/api/jobs/{K}'); ck('tin bị khoá ẩn với khách',s in(403,404),s)
s,d=call('POST',f'/api/applications/jobs/{K}',C,{'cvDocumentId':cid}); ck('tin bị khoá không nộp được',400<=s<500,(s,d))
s,d=call('POST',f'/api/admin/jobs/{K}/unlock',A); ck('mở khoá tin',s==200,(s,d))
out=[]; th=[threading.Thread(target=lambda:out.append(call('POST',f'/api/applications/jobs/{K}',C,{'cvDocumentId':cid})[0])) for _ in range(6)]; [t.start() for t in th]; [t.join() for t in th]; ck('bấm nộp 6 lần cùng lúc -> 1 đơn',sorted(out)==[200]+[409]*5,out)
ap2=[x for x in items(call('GET','/api/applications/mine',C)[1]) if x['jobId']==K][0]['id']
s,d=call('POST',f'/api/applications/{ap2}/withdraw',C); ck('rút đơn',s==200,(s,d)); s,d=call('POST',f'/api/applications/jobs/{K}',C,{'cvDocumentId':cid}); print('      nộp lại sau khi rút:',s,str(d)[:120])
s,d=call('DELETE',f'/api/cvs/documents/{cid}',C); print('      xoá CV đang dùng nộp đơn:',s,str(d)[:140]); s2,d2=call('GET',f'/api/applications/{AP}/cv-file',Re); ck('NTD vẫn mở được CV đã nộp',s2==200,(s2,d2))
print('--- lưu tin, theo dõi')
for m,p in (('POST',f'/api/saved-jobs/{J}'),('PUT',f'/api/jobs/saved/{J}'),('GET','/api/saved-jobs'),('DELETE',f'/api/saved-jobs/{J}'),('POST','/api/companies/1/follow'),('DELETE','/api/companies/1/follow'),('POST','/api/notifications/read-all')):
    s,d=call(m,p,C); ck(f'{m} {p}',s in(200,201,204),(s,d))
print('--- tìm CV (ứng viên bật công khai)')
s,d=call('PUT','/api/cvs/visibility',C,{'open':True}); print('      bật:',s,str(d)[:100]); s,d=call('GET','/api/cvs/search?q=Spring',Re); ck('NTD không còn tìm được CV',s==404,(s,d))
print('--- đăng ký nhà tuyển dụng, duyệt công ty')
re_em=f'r{uuid.uuid4().hex[:8]}@x.test'; s,d=call('POST','/api/auth/register-recruiter',None,{'fullName':'Người Tuyển','email':re_em,'password':'Matkhau@123','company':{'companyName':'Công ty Thử '+re_em[:5],'phone':'0900000001','businessModel':'IN_HOUSE','termsAccepted':True}}); ck('đăng ký NTD',s in(200,201),(s,d))
time.sleep(2); ms=call('GET','/api/v1/search?query='+urllib.request.quote('to:'+re_em),base='http://localhost:8025')[1]['messages']; tx=call('GET','/api/v1/message/'+ms[0]['ID'],base='http://localhost:8025')[1]['Text']; call('POST','/api/auth/verify-email',None,{'token':re.search(r'token=([\w.\-]+)',tx)[1]})
N=login(re_em,'Matkhau@123'); s,co=call('GET','/api/recruiter/company',N); ck('NTD mới xem hồ sơ công ty',s==200,(s,co)); print('     ',str(co)[:200])
body=dict(title='Tin thử',description='x',location='Hà Nội',status='PUBLISHED',requiredSkills=['Java'],preferredSkills=[],requirements='Java',responsibilities='x')
s,d=call('POST','/api/jobs',N,body); ck('công ty chưa duyệt không đăng được tin',400<=s<500,(s,d)); print('     ',str(d)[:140])
s,d=call('GET','/api/admin/companies?status=PENDING',A); P=[x for x in items(d) if 'Thử' in x['name']]; print('      chờ duyệt:',s,[(x['id'],x['name'],x.get('status')) for x in P])
s,d=call('POST','/api/recruiter/company/files?kind=license',N,files=[('file','gpkd.pdf','application/pdf',pdf)]); print('      tải GPKD',s,str(d)[:100])
s,d=call('POST','/api/recruiter/company/submit',N,{'name':'Công ty Thử '+re_em[:5],'taxCode':'0101234567','industry':'CNTT','size':'1-10','companyType':'TNHH','website':'https://x.example','foundedYear':'2020','headquarters':'Hà Nội','contactEmail':re_em,'contactPhone':'0900000001','shortBio':'x','confirmed':True}); print('      nộp hồ sơ',s,str(d)[:200])
P=[x for x in items(call('GET','/api/admin/companies?size=100',A)[1]) if re_em[:5] in x['name']]; ID=P[0]['id']; s,d=call('POST',f'/api/admin/companies/{ID}/approve',A); ck('admin duyệt công ty',s==200,(s,d)); time.sleep(2)
N=login(re_em,'Matkhau@123'); s,nj=call('POST','/api/jobs',N,body); ck('sau khi duyệt đăng được tin',s in(200,201),(s,nj))
for m,p,b in (('GET',f'/api/applications/recruiter/{AP}',None),('GET',f'/api/applications/{AP}/cv-file',None),('PUT',f'/api/jobs/{J}',body),('DELETE',f'/api/jobs/{J}',None),('GET',f'/api/matching/jobs/{J}',None),('POST',f'/api/matching/jobs/{J}/refresh',{}),('GET',f"/api/interviews/sessions/{st['SE']}",None),('PATCH',f'/api/applications/recruiter/{AP}/status',{'status':'HIRED'})):
    s,d=call(m,p,N,b); ck(f'công ty khác không được {m} {p}',s in(403,404),(s,str(d)[:150]))
print('--- mời thành viên')
s,rl=call('GET','/api/company/roles',Re); rid=items(rl)[0]['id']; inv=f'i{uuid.uuid4().hex[:8]}@x.test'; s,d=call('POST','/api/company/invitations',Re,{'email':inv,'roleIds':[rid]}); ck('mời thành viên',s in(200,201),(s,d))
time.sleep(2); ms=call('GET','/api/v1/search?query='+urllib.request.quote('to:'+inv),base='http://localhost:8025')[1]['messages']; ck('mail mời',ms); tx=call('GET','/api/v1/message/'+ms[0]['ID'],base='http://localhost:8025')[1]['Text']; tk=re.search(r'(?:token=|invitations?/)([\w.\-]{20,})',tx); ck('link mời',tk,tx[:300])
if tk: s,d=call('POST','/api/auth/register',None,{'email':inv,'password':'Matkhau@123','invitationToken':tk[1]}); ck('đăng ký từ thư mời',s in(200,201),(s,d)); M=login(inv,'Matkhau@123'); s,d=call('GET','/api/company/members',Re); print('      thành viên',[(x.get('email')) for x in items(d)]); print('      lời mời của tôi',str(call('GET','/api/invitations/mine',M)[1])[:200])
print('--- nhập CV hàng loạt')
s,b=call('POST','/api/cv-imports',Re,{'name':'Lô 1','consent':True}); ck('tạo lô',s==201,(s,b)); b=b['id']
s,i=call('POST',f'/api/cv-imports/{b}/files',Re,files=[('file','a.pdf','application/pdf',pdf)]); ck('tải file vào lô',s in(200,201),(s,i)); s,i2=call('POST',f'/api/cv-imports/{b}/files',Re,files=[('file','b.pdf','application/pdf',pdf)]); print('      file trùng:',s,str(i2)[:120])
for _ in range(60):
    s,d=call('GET',f'/api/cv-imports/{b}',Re)
    if d['processingCount']==0 and d['readyCount']+d['failedCount']>0: break
    time.sleep(4)
ck('lô trích xuất xong',d['readyCount']>=1 and d['failedCount']==0,str(d)[:300])
s,r=call('POST',f'/api/cv-imports/{b}/match',Re); ck('ghép cả lô',s in(200,201,202),(s,r))
for _ in range(40):
    s,d=call('GET',f'/api/cv-imports/{b}',Re)
    if d['latestRun'] and d['latestRun']['status'] not in('RUNNING','PENDING','QUEUED'): break
    time.sleep(3)
print('      run',d['latestRun']); s,d=call('GET',f'/api/cv-imports/{b}/matches',Re); ck('kết quả ghép lô',s==200 and items(d),(s,d)); print('     ',[(x['jobTitle'][:25],x['score'],x['band']) for x in items(d)][:6])
s,d=call('GET',f'/api/cv-imports/{b}',N); ck('công ty khác không xem được lô',s in(403,404),s)
print(sum(o for _,o in R),'/',len(R),[n for n,o in R if not o])
