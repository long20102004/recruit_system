from lib import *
import subprocess,datetime
C,Re,A=login('candidate@hirelens.local'),login('recruiter@hirelens.local'),login('admin@hirelens.local')
print('--- dữ liệu vào sai')
for n,m,p,t,b,exp in [('API tìm CV đã bỏ với nhà tuyển dụng','GET','/api/cvs/search?q=Java',Re,None,404),('API câu hỏi đã bỏ với nhà tuyển dụng','GET','/api/interviews/questions',Re,None,403),('id không phải số','GET','/api/jobs/abc',None,None,400),('thân thiếu','POST','/api/auth/login',None,None,400),('sai phương thức','DELETE','/api/auth/login',None,None,405),('đường dẫn không có','GET','/api/jobs/1/khongco',C,None,404),('việc không tồn tại','GET','/api/jobs/999999',None,None,404),('size âm','GET','/api/jobs?page=-1&size=-5',None,None,(200,400)),('size rất lớn','GET','/api/jobs?size=1000000',None,None,(200,400)),('status sai','GET','/api/admin/jobs?status=XXX',A,None,400),('sai mật khẩu','POST','/api/auth/login',None,{'email':'candidate@hirelens.local','password':'x'},401)]:
    s,d=call(m,p,t,b); ck(f'{n} -> {exp}',s in (exp if isinstance(exp,tuple) else (exp,)),(s,d))
print('--- tài khoản')
em=f'u{uuid.uuid4().hex[:8]}@x.test'; s,d=call('POST','/api/auth/register',None,{'email':em,'password':'Matkhau@123'}); ck('đăng ký',s in(200,201),(s,d))
s,d=call('POST','/api/auth/register',None,{'email':em,'password':'Matkhau@123'}); ck('đăng ký trùng email bị từ chối hoặc gửi lại mail',s<500,(s,d)); print('   ',s,str(d)[:140])
s,d=call('POST','/api/auth/login',None,{'email':em,'password':'Matkhau@123'}); ck('chưa xác thực email thì chưa đăng nhập được',s in(401,403),(s,d))
import re
def mail(to,n=20):
    for _ in range(n):
        s,d=call('GET','/api/v1/search?query='+urllib.request.quote('to:'+to),base='http://localhost:8025')
        if d['messages']: return call('GET','/api/v1/message/'+d['messages'][0]['ID'],base='http://localhost:8025')[1]['Text']
        time.sleep(1)
tx=mail(em) or ''; m=re.search(r'token=([\w.\-]+)',tx); ck('nhận mail xác thực',m,tx[:200])
s,d=call('POST','/api/auth/verify-email',None,{'token':m[1]}); ck('xác thực email',s==200,(s,d))
U=login(em,'Matkhau@123'); ck('đăng nhập sau xác thực',U)
s,d=call('GET','/api/auth/me',U); print('    role mới:',d.get('role'))
s,d=call('POST','/api/auth/verify-email',None,{'token':m[1]}); ck('token xác thực dùng lại bị từ chối',400<=s<500,(s,d))
s,d=call('POST','/api/auth/forgot-password',None,{'email':em}); time.sleep(2); tx=mail(em); m=re.search(r'token=([\w.\-]+)',tx); s,d=call('POST','/api/auth/reset-password',None,{'token':m[1],'newPassword':'Matkhau@456','password':'Matkhau@456'}); ck('đặt lại mật khẩu qua mail',s==200,(s,d))
s,_=call('GET','/api/auth/me',U); ck('đặt lại mật khẩu thì phiên cũ bị chặn',s==401,s)
U=login(em,'Matkhau@456'); s,d=call('POST','/api/auth/logout',U); s2,_=call('GET','/api/auth/me',U); ck('đăng xuất thu hồi token',s==200 and s2==401,(s,s2))
U=login(em,'Matkhau@456'); uid=call('GET','/api/auth/me',U)[1]['id']
s,d=call('PATCH',f'/api/admin/users/{uid}/lock',A,{'reason':'test'}); s2,_=call('GET','/api/auth/me',U); s3,d3=call('POST','/api/auth/login',None,{'email':em,'password':'Matkhau@456'}); ck('khoá tài khoản: token và đăng nhập bị chặn',s==200 and s2==401 and s3 in(401,403),(s,d,s2,s3))
s,_=call('PATCH',f'/api/admin/users/{uid}/unlock',A); s3,_=call('POST','/api/auth/login',None,{'email':em,'password':'Matkhau@456'}); ck('mở khoá đăng nhập lại được',s3==200,(s,s3))
print('--- CV (model v9 thật)')
html='''<html><meta charset=utf-8><body style="font-family:sans-serif"><h1>NGUYỄN MINH AN</h1><h3>Backend Developer</h3><p>Email: an.demo@example.com | Điện thoại: 0900000000 | TP. Hồ Chí Minh</p>
<h2>MỤC TIÊU</h2><p>Trở thành kỹ sư backend Java.</p><h2>HỌC VẤN</h2><p>Học viện Công nghệ Bưu chính Viễn thông - Công nghệ thông tin (2018 - 2022), GPA 3.4/4</p>
<h2>KINH NGHIỆM</h2><p><b>Công ty ABC - Java Backend Developer</b> (07/2022 - nay)</p><ul><li>Thiết kế REST API bằng Spring Boot cho hệ thống thanh toán</li><li>Tối ưu truy vấn MySQL, dùng Redis làm cache</li><li>Đóng gói dịch vụ bằng Docker</li></ul>
<h2>KỸ NĂNG</h2><p>Java, Spring Boot, MySQL, Redis, Docker, Git</p><h2>CHỨNG CHỈ</h2><p>TOEIC 750 (2022)</p></body></html>'''
s,pdf=call('POST','/forms/chromium/convert/html',None,files=[('files','index.html','text/html',html.encode())],raw=True,base='http://localhost:3100'); open('cv.pdf','wb').write(pdf); ck('tạo PDF mẫu',pdf[:4]==b'%PDF')
for n,fn,ct,c in (('file .txt','a.txt','text/plain',b'hello'),('file giả PDF','a.pdf','application/pdf',b'khong phai pdf'),('file rỗng','a.pdf','application/pdf',b''),('file 30MB','a.pdf','application/pdf',b'%PDF-1.4'+b'0'*30_000_000)):
    try: s,d=call('POST','/api/cvs',C,files=[('file',fn,ct,c)])
    except Exception as e: s,d='ngắt kết nối',repr(e)
    ck(f'{n} bị từ chối rõ ràng',isinstance(s,int) and 400<=s<500,(s,d)); print('     ',s,str(d)[:120])
t=time.time(); s,d=call('POST','/api/cvs/documents',C,files=[('file','cv an.pdf','application/pdf',pdf)]); ck('tải CV và trích xuất',s==200,(s,d)); print('    mất',round(time.time()-t),'s')
s,docs=call('GET','/api/cvs/documents',C); print('    docs',str(docs)[:400]); s,f=call('GET','/api/cvs',C); print('    status',f['parsingStatus'],f['analyzed'],[ (x['field'],x['values'][:3]) for x in f['fields'] if x.get('values')][:9])
cid=f['cvId']; s,d=call('PUT',f'/api/cvs?cvId={cid}',C,{'fields':f['fields']}); ck('xác nhận CV',s==200,(s,d))
for p in (f'/api/cvs/documents/{cid}/file?inline=true',f'/api/cvs/documents/{cid}/preview'):
    s,d=call('GET',p,C); ck('GET '+p.split('/')[-1],s==200,(s,d))
s,d=call('POST','/api/cvs/documents/blank',C,{'title':'CV tự nhập'}); ck('tạo CV trống',s==200,(s,d)); bid=d.get('id') if isinstance(d,dict) else None
s,d=call('POST',f'/api/cvs/documents/{cid}/pdf',C); ck('xuất PDF theo mẫu',s==200,(s,d))
s,d=call('POST',f'/api/cvs/documents/{bid}/main',C); ck('đặt CV trống làm CV chính',s<500,(s,d)); call('POST',f'/api/cvs/documents/{cid}/main',C)
s,d=call('DELETE',f'/api/cvs/documents/{bid}',C); ck('xoá CV trống',s in(200,204),(s,d))
json.dump({'cid':cid,'bid':bid,'em':em},open('state.json','w')); print(sum(o for _,o in R),'/',len(R))
