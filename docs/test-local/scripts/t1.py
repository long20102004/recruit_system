from lib import *
C,Re,A=login('candidate@hirelens.local'),login('recruiter@hirelens.local'),login('admin@hirelens.local')
g={C:['/api/auth/me','/api/account/menus','/api/account/notifications','/api/account/profile','/api/applications/mine','/api/applications/mine/counts','/api/applications/mine/notifications','/api/cvs','/api/cvs/documents','/api/cvs/visibility','/api/cv-templates','/api/interviews/sessions/mine','/api/matching/mine','/api/notifications','/api/notifications/unread-count','/api/saved-jobs','/api/jobs/saved','/api/jobs','/api/jobs/1','/api/jobs/1/similar','/api/companies','/api/companies/1','/api/companies/1/jobs','/api/invitations/mine'],
Re:['/api/auth/me','/api/account/menus','/api/applications/recruiter','/api/company/members','/api/company/invitations','/api/company/roles','/api/company/roles/matrix-template','/api/cv-imports','/api/dashboard/recruiter','/api/jobs/mine','/api/jobs/mine/counts','/api/recruiter/company','/api/recruiter/companies','/api/notifications','/api/matching/jobs/1'],
A:['/api/admin/companies','/api/admin/companies/counts','/api/admin/cv-templates','/api/admin/cv-templates/options','/api/admin/dashboard','/api/admin/jobs','/api/admin/jobs/counts','/api/admin/jobs/locks','/api/admin/jobs/company-options','/api/admin/rbac/actions','/api/admin/rbac/screens','/api/admin/rbac/menus','/api/admin/rbac/roles','/api/admin/rbac/roles/matrix-template','/api/admin/users','/api/interviews/admin/questions','/api/interviews/admin/questions/topics','/api/jobs/moderation']}
n={C:'candidate',Re:'recruiter',A:'admin'}
for t,ps in g.items():
    bad=[(p,s,str(d)[:130]) for p in ps for s,d in [call('GET',p,t)] if s!=200]
    ck(f'GET {len(ps)} màn của {n[t]}',not bad,bad)
# RBAC: candidate hits every recruiter/admin screen, recruiter hits admin, anonymous hits all
only=lambda ps:[p for p in ps if '/auth/me' not in p and '/menus' not in p.replace('rbac/menus','') and '/notifications' not in p]
for who,t,ps in (('ứng viên -> admin',C,g[A]),('ứng viên -> nhà tuyển dụng',C,only(g[Re])),('nhà tuyển dụng -> admin',Re,[p for p in g[A]])):
    ok=[(p,s) for p in ps for s,_ in [call('GET',p,t)] if s not in(403,404)]; ck(f'Phân quyền {who}: bị chặn',not ok,ok)
ok=[(p,s) for ps in g.values() for p in ps for s,_ in [call('GET',p)] if s!=401]; print('INFO không đăng nhập mà không phải 401:',ok)
