# Mẫu CV do admin quản lý, menu / màn hình phân quyền, lời mời công ty, tắt thông báo, nhập lô (thử lại, 50 file, dọn 90 ngày)
# Chạy: python3 t10.py [mau|quyen|moi|thongbao|nhaplo ...]   (bỏ trống = tất cả)
from lib import *
import subprocess,re,threading,sys,io,zipfile,os
PW='Matkhau@123'; pdf=open('cv.pdf','rb').read(); Z=lambda: uuid.uuid4().hex[:6]
dc=lambda *a: subprocess.run(['./dc.sh',*a],capture_output=True,text=True).stdout.strip()
sql=lambda db,q: dc('exec','-T',db+'-db','mysql','--default-character-set=utf8mb4','-uroot','-phltestroot','-N','-r','hirelens_'+db,'-e',q)
keys=lambda: {l.rsplit(' ',1)[0] for l in dc('exec','-T','minio','python','-c',"import urllib.request as u;print(u.urlopen('http://localhost:9000/_keys').read().decode())").splitlines()}
C,Re,A=login('candidate@hirelens.local'),login('recruiter@hirelens.local'),login('admin@hirelens.local')
me=lambda t: call('GET','/api/auth/me',t)[1]
M='http://localhost:8025'
def mails(to,subj=''): return [m for m in call('GET','/api/v1/search?limit=200&query='+urllib.request.quote('to:'+to),base=M)[1]['messages'] if subj in m['Subject']]
def mail(to,pat,skip=()):
    for _ in range(25):
        for m in mails(to):
            if m['ID'] in skip: continue
            x=re.search(pat,call('GET','/api/v1/message/'+m['ID'],base=M)[1]['Text'])
            if x: return x[1]
        time.sleep(1)
def reg(role=None):
    e=f'z{uuid.uuid4().hex[:8]}@x.test'; call('POST','/api/auth/register',None,{'email':e,'password':PW}); call('POST','/api/auth/verify-email',None,{'token':mail(e,r'token=([\w.\-]+)')})
    if role: call('POST','/api/auth/role',login(e,PW),{'role':role,'accountType':role})
    return e
def par(*fs):
    r=[None]*len(fs)
    def go(i,f): r[i]=f()
    th=[threading.Thread(target=go,args=x) for x in enumerate(fs)]; [x.start() for x in th]; [x.join() for x in th]; return r
c4=lambda s: 400<=s<500

def s_mau():
    T='/api/admin/cv-templates'; L=items(call('GET',T,A)[1]); cfg=[x for x in L if x['type']=='CONFIG'][0]['config']; d0=[x for x in L if x['isDefault']][0]; k0=keys(); n='Mẫu '+Z()
    op=call('GET',T+'/options',A)[1]; acc=[x for x in json.dumps(op).split('"') if x.startswith('#') and x!=cfg['accent']]
    s,m=call('POST',T,A,{'name':n,'config':cfg}); ck('tạo mẫu cấu hình',s==200 and m['hasPreviewPdf'],(s,m)); i=m['id']; ck('có ảnh thu nhỏ và PDF xem trước trong kho',len(keys()-k0)==2,keys()-k0)
    bad=lambda **k: call('POST',T,A,{'name':k.pop('name','Mẫu '+Z()),'config':{**cfg,**k}})[0]
    ck('trùng tên (khác hoa thường) bị chặn',bad(name=n.upper())==409); ck('tên trống, dài 81 ký tự bị chặn',[bad(name='  '),bad(name='a'*81)]==[400,400]); ck('font lạ, mục trùng, mục lạ, không mục nào bị chặn',[bad(font='Comic'),bad(sections=[cfg['sections'][0]]*2),bad(sections=['xyz']),bad(sections=[])]==[400]*4); ck('thiếu cấu hình bị chặn',call('POST',T,A,{'name':'x'+Z()})[0]==400)
    ck('nhà tuyển dụng, ứng viên, khách không tạo được mẫu',[call('POST',T,t,{'name':'x'+Z(),'config':cfg})[0] for t in (Re,C,None)]==[403,403,401])
    s,h=call('POST',T+'/preview',A,cfg,raw=True); ck('xem trước HTML',s==200 and b'<html' in h.lower(),s)
    k1=keys(); s,u=call('PUT',f'{T}/{i}',A,{'name':n+' sửa','config':{**cfg,**({'accent':acc[0]} if acc else {}),'sections':cfg['sections'][::-1]}}); ck('sửa mẫu',s==200 and u['name']==n+' sửa' and u['config']['sections']==cfg['sections'][::-1],(s,u)); k2=keys(); ck('sửa mẫu: file cũ được xoá khỏi kho',len(k2)==len(k1) and k1!=k2,(len(k1),len(k2)))
    # Word
    s,smp=call('GET',T+'/docx-sample',A,raw=True); w=lambda b,fn='a.docx',ct='application/vnd.openxmlformats-officedocument.wordprocessingml.document': [('file',fn,ct,b)]
    dn='Word '+Z(); s,d=call('POST',T+'/docx',A,{'name':dn},files=w(smp)); ck('tải lên mẫu Word',s==200 and d['type']=='DOCX',(s,d)); di=d['id']
    def mod(fn):
        o=io.BytesIO(); z=zipfile.ZipFile(io.BytesIO(smp)); y=zipfile.ZipFile(o,'w',zipfile.ZIP_DEFLATED)
        for e in z.namelist():
            b=z.read(e); y.writestr(e,fn(b) if e=='word/document.xml' else b)
        return o,y
    def add(txt): o,y=mod(lambda b: b.replace(b'<w:body>',b'<w:body><w:p><w:r><w:t>'+txt+b'</w:t></w:r></w:p>',1)); y.close(); return o.getvalue()
    o,y=mod(lambda b:b); y.writestr('word/vbaProject.bin',b'x'); y.close(); mac=o.getvalue(); up=lambda b,fn='a.docx': call('POST',T+'/docx',A,{'name':'W '+Z()},files=w(b,fn))
    s,x=up(add(b'{{khong_co}}')); ck('ký hiệu lạ bị chặn và nói rõ chỗ sai',s==400 and 'khong_co' in str(x),(s,x)); s,x=up(add(b'{{?skills}}')); ck('thẻ mở không đóng bị chặn',s==400,(s,x))
    ck('file có macro, đuôi .docm, file giả, file rỗng bị chặn',[up(mac)[0],up(smp,'a.docm')[0],up(b'khong phai docx')[0],up(b'')[0]]==[400]*4); r=[up(smp+os.urandom(2*1024*1024))[0],up(os.urandom(11*1024*1024))[0]]; ck('file quá 2MB và quá 10MB bị chặn, không 500',all(c4(x) for x in r),r)
    ck('lẫn loại mẫu bị chặn',[call('PUT',f'{T}/{di}',A,{'name':'x'+Z(),'config':cfg})[0],call('PUT',f'{T}/{i}/docx',A,files=w(smp))[0]]==[400,400])
    # ứng viên dùng mẫu Word
    docs='/api/cvs/documents'; mine=call('GET',docs,C)[1]; cv=[x for x in mine if x['main']][0]; old=cv.get('templateId')
    try:
        s,x=call('PUT',f"{docs}/{cv['id']}/template",C,{'templateId':di}); ck('ứng viên chọn mẫu Word mới',s==200,(s,x)); s,f=call('POST',f"{docs}/{cv['id']}/pdf",C); ck('xuất PDF bằng mẫu Word',s==200 and 'url' in f,(s,f)); ck('không xoá được mẫu đang có người dùng',call('DELETE',f'{T}/{di}',A)[0]==409)
        s,x=call('PUT',f'{T}/{di}/docx',A,files=w(add(b'PHIEN BAN HAI'))); ck('thay file Word',s==200,(s,x)); s,f=call('POST',f"{docs}/{cv['id']}/pdf",C); ck('xuất lại PDF sau khi thay file',s==200,(s,f))
        ck('ẩn mẫu đang dùng',call('PATCH',f'{T}/{di}/status',A,{'status':'HIDDEN'})[0]==200); ck('mẫu ẩn: người đang dùng vẫn xuất được',call('POST',f"{docs}/{cv['id']}/pdf",C)[0]==200); e=login(reg('CANDIDATE'),PW); b=call('POST',docs+'/blank',e,{'title':'x'})[1]['id']; ck('mẫu ẩn: người khác không chọn, không xem trước được',c4(call('PUT',f'{docs}/{b}/template',e,{'templateId':di})[0]) and c4(call('POST','/api/cvs/preview',e,{'templateId':di})[0])); ck('mẫu ẩn không hiện cho ứng viên',not any(x['id']==di for x in items(call('GET','/api/cv-templates',e)[1]))); ck('mẫu ẩn không đặt làm mặc định được',call('POST',f'{T}/{di}/default',A)[0]==409)
    finally: call('PUT',f"{docs}/{cv['id']}/template",C,{'templateId':old or d0['id']})
    s,x=call('POST',f'{T}/{i}/default',A); ck('đặt mẫu mặc định',s==200,(s,x)); s,x=call('POST',docs+'/blank',e,{'title':'theo mặc định'}); ck('CV mới dùng mẫu mặc định mới',x.get('templateId')in(i,None),x); print('      CV mới có templateId:',x.get('templateId'),'| mặc định:',i)
    call('DELETE',f"{docs}/{x['id']}",e); r=par(lambda: call('POST',f"{T}/{d0['id']}/default",A)[0],lambda: call('POST',f'{T}/{L[-1]["id"]}/default',A)[0]); nd=[x['id'] for x in items(call('GET',T,A)[1]) if x['isDefault']]; ck('hai admin đặt mặc định cùng lúc: còn đúng 1',len(nd)==1 and all(x<500 for x in r),(nd,r))
    [call('POST',f"{T}/{x}/default",A) for x in (L[-1]['id'],d0['id'])]; nd=[x['id'] for x in items(call('GET',T,A)[1]) if x['isDefault']]; ck('trả lại mẫu mặc định ban đầu',nd==[d0['id']],nd); r=[call('DELETE',f'{T}/{x}',A)[0] for x in (i,di)]; ck('xoá mẫu không còn ai dùng',r==[200,200],r); left=[k for k in keys()-k0 if 'template' in k.lower()]; ck('xoá mẫu thì kho không còn file thừa',not left,left); ck('xoá lần hai -> 404',call('DELETE',f'{T}/{i}',A)[0]==404)

def s_quyen():
    S,N='/api/admin/rbac/screens','/api/admin/rbac/menus'; scr=items(call('GET',S,A)[1]); by={x['code']:x for x in scr}; men=lambda t: call('GET','/api/account/menus',t)[1]; q=lambda x,**k: {**{a:x[a] for a in('code','name','active','sortOrder','actions','routes')},**k}
    code='COM_T'+Z().upper(); b={'code':code,'name':'Màn thử','active':True,'sortOrder':99,'actions':['VIEW','EDIT'],'routes':[{'path':'/recruiter/'+code.lower(),'action':'VIEW'}]}
    s,x=call('POST',S,A,b); ck('tạo màn hình',s==200,(s,x)); sid=x['id']; P=lambda **k: call('POST',S,A,{**b,'code':'COM_T'+Z().upper(),'routes':[],**k})[0]
    ck('trùng mã màn hình -> 409',P(code=code)==409); ck('mã sai tiền tố, thiếu VIEW, hành động lạ -> 400',[P(code='ABC_X'),P(actions=['EDIT']),P(actions=['VIEW','BAY'])]==[400]*3); r=b['routes'][0]; ck('route: trùng, hành động không hỗ trợ, đường dẫn javascript -> 400',[P(routes=[{'path':'/a1','action':'VIEW'}]*2),P(routes=[{'path':'/a2','action':'DELETE'}]),P(routes=[{'path':'javascript:alert(1)','action':'VIEW'}])]==[400]*3); ck('route của màn hình khác -> 409',P(routes=[r])==409); ck('actions null, hành động null không gây 500',[c4(P(actions=None)),c4(P(actions=['VIEW',None]))]==[True]*2,[P(actions=None),P(actions=['VIEW',None])])
    ck('đổi mã -> 400',call('PUT',f'{S}/{sid}',A,{**b,'code':code+'X'})[0]==400); j=by['COM_JOBS']; ck('màn hình có sẵn: không xoá, không đổi hành động',[call('DELETE',f"{S}/{j['id']}",A)[0],call('PUT',f"{S}/{j['id']}",A,q(j,actions=['VIEW']))[0]]==[409,400]); ck('không ẩn được màn hình phân quyền',all(call('PUT',f"{S}/{by[c]['id']}",A,q(by[c],active=False))[0]==400 for c in('SYS_ROLES','SYS_MENUS','SYS_SCREENS')))
    ck('người khác không sửa được',[call('POST',S,t,b)[0] for t in(Re,C,None)]==[403,403,401])
    # menu
    g='G'+Z().upper(); mb={'code':g,'name':'Nhóm thử','portal':'COMPANY','icon':None,'sortOrder':99,'visible':True,'parentId':None,'screenId':None,'linkPath':None}; s,x=call('POST',N,A,mb); ck('tạo nhóm menu',s==200,(s,x)); gid=x['id']; Q=lambda **k: call('POST',N,A,{**mb,'code':'M'+Z().upper(),**k})
    ck('nhóm chưa có mục con không hiện',not any(x['code']==g for x in men(Re))); s,x=Q(parentId=gid,linkPath='/recruiter/jobs',name='Mục con'); ck('tạo mục con',s==200,(s,x)); kid=x['id']; kc=x['code']; v=[x['code'] for x in men(Re)]; ck('nhà tuyển dụng thấy nhóm và mục con',g in v and kc in v,v); ck('ứng viên và admin không thấy menu khu công ty',not any(kc in [x['code'] for x in men(t)] for t in(C,A)))
    s,x=Q(parentId=gid,screenId=sid,name='Theo màn hình'); ck('menu gắn màn hình',s==200,(s,x)); km=x['id']; ck('chưa được cấp quyền thì không thấy menu đó',x['code'] not in [y['code'] for y in men(Re)]); ck('màn hình đang gắn menu không xoá được',call('DELETE',f'{S}/{sid}',A)[0]==409)
    ck('trùng mã -> 409; cả màn hình lẫn đường dẫn, cha là mục con, cha khác khu, con không đích, màn hình khác khu -> 400',[Q(code=g)[0],Q(screenId=sid,linkPath='/x')[0],Q(parentId=kid,linkPath='/x')[0],Q(parentId=gid,portal='SYSTEM',linkPath='/x')[0],Q(parentId=gid)[0],Q(portal='SYSTEM',screenId=sid)[0]]==[409]+[400]*5); ck('cha là chính nó, cha không tồn tại, khu lạ, đường dẫn lạ',[call('PUT',f'{N}/{gid}',A,{**mb,'parentId':gid})[0],Q(parentId=999999,linkPath='/x')[0],Q(portal='ABC')[0],Q(linkPath='https://a.b')[0]]==[400,404,400,400]); ck('nhóm còn con không xoá, không đổi thành liên kết',[call('DELETE',f'{N}/{gid}',A)[0],call('PUT',f'{N}/{gid}',A,{**mb,'linkPath':'/x'})[0]]==[409,409])
    call('PUT',f'{N}/{gid}',A,{**mb,'visible':False}); v=[x['code'] for x in men(Re)]; ck('ẩn nhóm thì mục con cũng ẩn',g not in v and kc not in v,v)
    # ẩn màn hình có sẵn phải chặn cả API
    try:
        ck('trước khi ẩn: nhà tuyển dụng xem được tin',call('GET','/api/jobs/mine',Re)[0]==200); s,x=call('PUT',f"{S}/{j['id']}",A,q(j,active=False)); t0=time.time(); st=0
        J0={'title':'x','description':'x','city':'Hà Nội','status':'DRAFT','requiredSkills':['Java'],'preferredSkills':[],'requirements':'Java'}
        while time.time()-t0<75 and st!=403: st=call('POST','/api/jobs',Re,J0)[0]; time.sleep(1)  # /api/jobs/mine dùng chung cho trang chủ, ghép việc nên vẫn mở là đúng
        ck('ẩn màn hình COM_JOBS thì API cũng bị chặn',s==200 and st==403,(s,st)); print(f'      có hiệu lực sau {time.time()-t0:.0f} giây'); ck('menu của màn hình bị ẩn cũng mất',not any(x.get('screenCode')=='COM_JOBS' for x in men(Re))); ck('khách vẫn xem tin công khai',call('GET','/api/jobs')[0]==200)
    finally: call('PUT',f"{S}/{j['id']}",A,q(j))
    t0=time.time(); st=0
    while time.time()-t0<75 and st!=200: st=call('POST','/api/jobs',Re,J0)[0]; time.sleep(1)
    ck('bật lại thì dùng được',st==200,st); ck('dọn menu và màn hình',[call('DELETE',f'{N}/{x}',A)[0] for x in(kid,km,gid)]+[call('DELETE',f'{S}/{sid}',A)[0]]==[200]*4); ck('danh sách màn hình, menu trở về như cũ',items(call('GET',S,A)[1])==scr)

def s_moi():
    I='/api/company/invitations'; rid=[x['id'] for x in items(call('GET','/api/company/roles',Re)[1]) if x['code']!='COMPANY_ADMIN'][0]; inv=lambda e: call('POST',I,Re,{'email':e,'roleIds':[rid]}); st=lambda i: [x['status'] for x in items(call('GET',I,Re)[1]) if x['id']==i]; V=r'invitation\?token=([\w.\-]+)'; notes=lambda t: [x['title'] for x in items(call('GET','/api/notifications?size=50',t)[1])]
    e=reg(); t=login(e,PW); s,i=inv(e); ck('mời người đã có tài khoản',s==200,(s,i)); i=i['id']; tk=mail(e,V); mine=lambda t: [x['id'] for x in items(call('GET','/api/invitations/mine',t)[1])]; ck('người được mời thấy lời mời',mine(t)==[i],mine(t)); ck('người khác không từ chối / nhận hộ được',[call('POST',f'/api/invitations/{i}/{a}',C)[0] for a in('decline','accept')]==[404,404])
    ck('mời trùng khi đang chờ -> 409',inv(e.upper())[0]==409); s,x=call('POST',f'/api/invitations/{i}/decline',t); ck('từ chối',s in(200,204) and st(i)==['DECLINED'],(s,x,st(i))); ck('từ chối rồi: biến khỏi danh sách, không nhận / từ chối lại được, link trong mail hết dùng',mine(t)==[] and [call('POST',f'/api/invitations/{i}/{a}',t)[0] for a in('accept','decline')]==[409,409] and c4(call('GET',f'/api/invitations/token/{tk}')[0])); ck('không vào công ty',me(t).get('companyId') is None,me(t)); time.sleep(5); ck('người mời nhận thông báo bị từ chối','Lời mời bị từ chối' in notes(Re),notes(Re)[:5]); ck('lời mời đã từ chối không huỷ / gửi lại được',[call('DELETE',f'{I}/{i}',Re)[0],call('POST',f'{I}/{i}/resend',Re)[0]]==[409,409])
    s,i2=inv(e); ck('mời lại người đã từ chối',s==200,(s,i2)); i2=i2['id']; s,x=call('DELETE',f'{I}/{i2}',Re); ck('huỷ lời mời',s in(200,204) and st(i2)==['REVOKED'],(s,st(i2))); ck('đã huỷ: không nhận được nữa',mine(t)==[] and call('POST',f'/api/invitations/{i2}/accept',t)[0]==409); ck('huỷ lần hai -> 409, không tồn tại -> 404',[call('DELETE',f'{I}/{i2}',Re)[0],call('DELETE',f'{I}/999999',Re)[0]]==[409,404])
    # người chưa có tài khoản, lời mời bị huỷ trước khi đăng ký
    n=f'n{uuid.uuid4().hex[:8]}@x.test'; i3=inv(n)[1]['id']; tk=mail(n,V); call('DELETE',f'{I}/{i3}',Re); s,x=call('POST','/api/auth/register',None,{'email':n,'password':PW,'invitationToken':tk}); print('      đăng ký bằng lời mời đã huỷ:',s,str(x)[:120]); ck('đăng ký bằng lời mời đã huỷ: không 500, không vào công ty',s<500)
    s,x=call('POST','/api/auth/login',None,{'email':n,'password':PW}); ck('lời mời đã huỷ không giúp bỏ qua xác thực email',s!=200,(s,str(x)[:120]))
    # gửi lại, hết hạn
    n=reg(); tn=login(n,PW); i4=inv(n)[1]['id']; old=mail(n,V); ids={m['ID'] for m in mails(n)}; ck('gửi lại ngay -> 429',call('POST',f'{I}/{i4}/resend',Re)[0]==429); sql('identity',f"update company_invitations set expires_at=now()-interval 1 day where id={i4}"); ck('hết hạn: hiện EXPIRED, không nhận được, link hết dùng',st(i4)==['EXPIRED'] and mine(tn)==[] and c4(call('POST',f'/api/invitations/{i4}/accept',tn)[0]) and c4(call('GET',f'/api/invitations/token/{old}')[0]),st(i4)); time.sleep(61); s,x=call('POST',f'{I}/{i4}/resend',Re); ck('gửi lại lời mời hết hạn',s==200 and st(i4)==['PENDING'],(s,x)); new=mail(n,V,ids); ck('link mới dùng được, link cũ hết dùng',new and new!=old and call('GET',f'/api/invitations/token/{new}')[0]==200 and c4(call('GET',f'/api/invitations/token/{old}')[0]))
    # huỷ và nhận cùng lúc
    a,b=par(lambda: call('POST',f'/api/invitations/{i4}/accept',tn)[0],lambda: call('DELETE',f'{I}/{i4}',Re)[0]); inn=me(login(n,PW)).get('companyId') is not None; ck('nhận và huỷ cùng lúc: chỉ một bên thắng, dữ liệu khớp',(a==200)!=(b in(200,204)) and inn==(a==200) and st(i4)==['ACCEPTED' if a==200 else 'REVOKED'],(a,b,inn,st(i4))); print('      bên thắng:','nhận' if a==200 else 'huỷ')
    if inn: ck('đã nhận thì không huỷ được; gỡ thành viên để dọn',call('DELETE',f'{I}/{i4}',Re)[0]==409 and call('DELETE',f"/api/company/members/{me(login(n,PW))['id']}",Re)[0] in(200,204))

def s_thongbao():
    P='/api/account/notifications'; cv=call('GET','/api/cvs',C)[1]['cvId']; keep={t:call('GET',P,t)[1]['items'] for t in(C,Re)}; nid=lambda t: {x['id'] for x in items(call('GET','/api/notifications?size=100',t)[1])}; CE='candidate@hirelens.local'; mid=lambda e: {m['ID'] for m in mails(e)}
    def setp(t,ty,a,b): s,x=call('PUT',P,t,{'items':[{'type':ty,'inApp':a,'email':b}]}); assert s==200,(s,x)
    def ap(title): j=call('POST','/api/jobs',Re,{'title':title,'description':'x','city':'Hà Nội','status':'PUBLISHED','requiredSkills':['Java'],'preferredSkills':[],'requirements':'Java'})[1]['id']; s,x=call('POST',f'/api/applications/jobs/{j}',C,{'cvDocumentId':cv}); assert s==200,(s,x); return x['id'],j
    def diff(t,e,act,wait=14): n,m=nid(t),mid(e); act(); time.sleep(wait); return len(nid(t)-n),len(mid(e)-m)
    def mv(i,s='REVIEWING'): r=call('PATCH',f'/api/applications/recruiter/{i}/status',Re,{'status':s}); assert r[0]==200,r
    J=[]
    try:
        for a,b in((True,True),(False,False),(True,False),(False,True)):
            setp(C,'APPLICATION_STATUS',a,b); time.sleep(1); i,j=ap('TB '+Z()); J.append(j); r=diff(C,CE,lambda: mv(i)); ck(f"trạng thái đơn, trên web {'bật' if a else 'tắt'} / email {'bật' if b else 'tắt'}: nhận đúng",r==(int(a),int(b)),r)
        setp(C,'APPLICATION_STATUS',False,False); setp(C,'INTERVIEW_INVITE',True,True); u0=call('GET','/api/notifications/unread-count',C)[1]; r=diff(C,CE,lambda: mv(i,'REJECTED')); ck('tắt loại này không cần tải lại trang, số chưa đọc không tăng',r==(0,0) and call('GET','/api/notifications/unread-count',C)[1]==u0,r); ck('tắt một loại không làm tắt loại khác',[x for x in call('GET',P,C)[1]['items'] if x['type']=='INTERVIEW_INVITE'][0]['inApp'])
        RE='recruiter@hirelens.local'
        for a in(True,False): setp(Re,'APPLICATION_RECEIVED',a,False); r=diff(Re,RE,lambda: J.append(ap('TB '+Z())[1])); ck(f"nhà tuyển dụng, đơn mới {'bật' if a else 'tắt'}: nhận đúng",r==(int(a),0),r)
        e=reg(); t=login(e,PW); n=call('GET',P,t)[1]['items']; call('PUT',P,t,{'items':[{**x,'inApp':False,'email':False} for x in n]}); rid=[x['id'] for x in items(call('GET','/api/company/roles',Re)[1]) if x['code']!='COMPANY_ADMIN'][0]; box={}; r=diff(t,e,lambda: box.update(x=call('POST','/api/company/invitations',Re,{'email':e,'roleIds':[rid]})[1])); ck('tắt hết: vẫn nhận mail mời vào công ty (mail bắt buộc), không có thông báo web',r==(0,1),r); call('DELETE',f"/api/company/invitations/{box['x']['id']}",Re)
        m=mid(e); call('POST','/api/auth/forgot-password',None,{'email':e}); time.sleep(6); ck('tắt hết: vẫn nhận mail quên mật khẩu',len(mid(e)-m)==1,len(mid(e)-m))
    finally:
        for t,x in keep.items(): call('PUT',P,t,{'items':x})
        for j in J: call('PATCH',f'/api/jobs/{j}/status',Re,{'status':'CLOSED'})
    r=[call('PUT',P,C,b)[0] for b in({'items':None},{'items':[None]},{'items':[{'type':'ABC','inApp':True,'email':True}]},{'items':[{'inApp':True}]},{'items':[{'type':'JOB_ALERT','inApp':True,'email':True}]*21})]; ck('dữ liệu cài đặt sai -> 400',r==[400]*5,r); s,x=call('PUT',P,C,{'items':[{'type':'ACCOUNT_LOCKED','inApp':False,'email':False}]}); ck('thông báo khoá tài khoản không hiện trong cài đặt',s<500 and not any(y['type']=='ACCOUNT_LOCKED' for y in call('GET',P,C)[1]['items']),(s,x))

def s_nhaplo():
    I='/api/cv-imports'; new=lambda n: call('POST',I,Re,{'name':n,'consent':True})[1]['id']; up=lambda b,c,fn='a.pdf': call('POST',f'{I}/{b}/files',Re,files=[('file',fn,'application/pdf',c)]); det=lambda b: call('GET',f'{I}/{b}',Re)[1]; it=lambda b,i: [x for x in det(b)['items'] if x['id']==i][0]; uq=lambda: pdf+b'\n%'+uuid.uuid4().hex.encode()
    def up_ok(svc,url,n=240):
        for _ in range(n):
            try:
                if call('GET',url,base='http://localhost')[0]<500: return True
            except Exception: pass
            time.sleep(1)
    # 50 file
    b=new('Đủ 50 '+Z()); r=[up(b,b'hong '+uuid.uuid4().bytes)[0] for _ in range(47)]; ck('47 file đầu vào được',r==[201]*47,set(r)); r=par(*[lambda: up(b,b'hong '+uuid.uuid4().bytes)[0] for _ in range(6)]); n=len(det(b)['items']); ck('gửi đồng thời 6 file vào 3 chỗ còn lại: dừng đúng ở 50',n==50 and sorted(r)==[201]*3+[422]*3,(n,r)); s,x=up(b,uq()); ck('file thứ 51 bị chặn, báo tạo đợt mới',s==422 and 'đợt mới' in str(x),(s,x)); f=det(b)['items'][0]; s,x=call('POST',f"{I}/{b}/items/{f['id']}/retry",Re); ck('file không phải PDF thì không cho thử lại',s==409,(s,x)); ck('xoá 1 file',call('DELETE',f"{I}/{b}/items/{f['id']}",Re)[0] in(200,202,204)); ck('xoá 1 thì thêm được 1',up(b,b'hong '+uuid.uuid4().bytes)[0]==201); ck('xoá cả đợt 50 file',call('DELETE',f'{I}/{b}',Re)[0] in(200,202,204) and call('GET',f'{I}/{b}',Re)[0]==404); ck('không còn dòng nào trong DB',sql('recruitment',f'select count(*) from cv_import_items where batch_id={b}')=='0')
    # AI tắt rồi thử lại
    b=new('Thử lại '+Z()); dc('stop','cv-extraction-ai'); t0=time.time()
    try:
        s,i=up(b,uq()); i=i['id']; ck('AI tắt: vẫn nhận file vào hàng đợi',s==201,s); seen=[]
        while time.time()-t0<200:
            x=it(b,i); k=(x['status'],x['attempts'],x['errorCode'])
            if not seen or seen[-1]!=k: seen.append(k); print(f'      {time.time()-t0:.0f}s',k,flush=True)
            if x['status']=='FAILED': break
            time.sleep(2)
        ck('AI tắt: tự thử 3 lần rồi báo lỗi AI bận',seen[-1]==('FAILED',3,'AI_BUSY'),seen); ck('đợt đếm đúng 1 lỗi',det(b)['failedCount']==1)
    finally: dc('start','cv-extraction-ai')
    N=login('candidate@hirelens.local'); ck('ứng viên không thử lại được',call('POST',f'{I}/{b}/items/{i}/retry',N)[0]==403); time.sleep(45); s,x=call('POST',f'{I}/{b}/items/{i}/retry',Re); ck('thử lại sau khi AI chạy',s==200 and (x['status'],x['attempts'],x['errorCode'])==('QUEUED',0,None),(s,x)); ck('bấm thử lại lần hai -> 409',call('POST',f'{I}/{b}/items/{i}/retry',Re)[0]==409); t0=time.time()
    while time.time()-t0<400 and it(b,i)['status'] not in('READY','FAILED'): time.sleep(3)
    x=it(b,i); ck('trích xuất xong sau khi thử lại',x['status']=='READY' and x['fullName'],x); print(f'      mất {time.time()-t0:.0f} giây')
    # ghép, mở file, giải thích
    s,x=call('GET',f'{I}/items/{i}/file',Re); ck('mở file gốc',s==200 and x['url'],(s,x)); s,r=call('POST',f'{I}/{b}/match',Re); t0=time.time()
    while time.time()-t0<400:
        d=det(b)['latestRun']
        if d and d['status']!='RUNNING': break
        time.sleep(3)
    ck('ghép việc',d and d['status']=='DONE' or d['status']=='COMPLETED',(s,r,d)); m=items(call('GET',f'{I}/{b}/matches',Re)[1]); ck('có kết quả ghép',len(m)>0); s,x=call('GET',f"{I}/matches/{m[0]['id'] if 'id' in m[0] else m[0]['matchId']}/explanation",Re); ck('xem giải thích điểm',s==200,(s,str(x)[:200])); ck('tóm tắt theo tin',call('GET',f'{I}/{b}/matches/summary',Re)[0]==200)
    # dọn sau 90 ngày
    s,i2=up(b,uq()); i2=i2['id']; g=new('Hết hạn cả đợt '+Z()); s,i3=up(g,uq()); i3=i3['id']; dd=sql('recruitment',f'select datediff(expires_at,created_at) from cv_import_items where id={i}'); ck('hạn lưu là 90 ngày',dd=='90',dd); kf={x:sql('recruitment',f'select file_key from cv_import_items where id={x}') for x in(i,i2,i3)}; has=lambda x: any(k.endswith(kf[x]) for k in keys()); ck('ba file đang có trong kho',all(has(x) for x in kf),kf)
    cm=sql('recruitment',f'select cvmatch_cv_id from cv_import_items where id={i}'); sql('recruitment',f'update cv_import_items set expires_at=now()-interval 1 minute where id in({i},{i3}); update cv_import_items set expires_at=now()+interval 1 hour where id={i2}')
    def restart():
        dc('restart','recruitment-service'); t0=time.time(); time.sleep(12)
        while time.time()-t0<150:
            if call('GET',f'{I}/{b}',Re)[0]==200: break
            time.sleep(2)
        time.sleep(8)
    row=lambda x: sql('recruitment',f'select status from cv_import_items where id={x}')
    dc('stop','cvmatch-ai')
    try: restart(); print('      cvmatch tắt, sau khi quét:',{x:row(x) or 'đã xoá' for x in kf},'cvmatch id:',cm); ck('dịch vụ ghép tắt: CV hết hạn bị ẩn ngay, chờ xoá nốt',row(i)=='DELETING' and not any(x['id']==i for x in det(b)['items']) and call('GET',f'{I}/items/{i}/file',Re)[0]==404,row(i)); ck('CV hết hạn chưa ghép (không cần dịch vụ ghép) đã xoá hẳn',row(i3)=='' and not has(i3),row(i3)); ck('đợt rỗng sau khi dọn cũng mất',call('GET',f'{I}/{g}',Re)[0]==404)
    finally: dc('start','cvmatch-ai')
    for _ in range(180):
        try:
            if call('GET','/health',base='http://localhost:8003')[0]==200: break
        except Exception: pass
        time.sleep(1)
    restart(); ck('lần quét sau: xoá hẳn khỏi DB và kho file',row(i)=='' and not has(i),(row(i),has(i))); ck('kết quả ghép của CV đó cũng mất',not any(x.get('itemId')==i for x in items(call('GET',f'{I}/{b}/matches',Re)[1]))); ck('CV còn hạn 1 giờ không bị đụng',row(i2)!='' and has(i2),row(i2)); ck('dọn đợt thử',call('DELETE',f'{I}/{b}',Re)[0] in(200,202,204))

F={'mau':s_mau,'quyen':s_quyen,'moi':s_moi,'thongbao':s_thongbao,'nhaplo':s_nhaplo}
for n in sys.argv[1:] or F:
    print('-- '+n,flush=True)
    try: F[n]()
    except Exception as e:
        import traceback; ck(n+': kịch bản chạy hết',False,traceback.format_exc()[-500:].replace('\n',' | '))
print(sum(o for _,o in R),'/',len(R)); [print('  TRƯỢT:',n) for n,o in R if not o]
