const {chromium}=require('playwright-core');const st=require('../state.json');const IP='192.168.48.9';
(async()=>{
const b=await chromium.launch({executablePath:process.env.BROWSER_BIN||'/usr/bin/brave-browser',args:['--host-resolver-rules=MAP minio '+IP]});
const R={
guest:['/','/jobs','/jobs/'+st.J,'/companies','/companies/1','/login','/register','/register/recruiter','/forgot-password','/khong-co'],
candidate:['/candidate','/candidate/cvs','/candidate/cv','/candidate/cv/edit?cvId='+st.cid,'/candidate/matching','/candidate/jobs/'+st.J,'/candidate/applications','/candidate/profile','/candidate/interview','/candidate/saved','/candidate/alerts','/notifications','/invitations'],
recruiter:['/recruiter','/recruiter/jobs','/recruiter/jobs/new','/recruiter/jobs/'+st.J+'/edit','/recruiter/candidates','/recruiter/candidates/'+st.AP,'/recruiter/matching','/recruiter/cv-imports','/recruiter/interview-results','/recruiter/company','/recruiter/team','/recruiter/roles'],
admin:['/admin','/admin/users','/admin/companies','/admin/jobs','/admin/cv-templates','/admin/questions','/admin/roles','/admin/roles/new','/admin/rbac/menus','/admin/rbac/screens','/admin/rbac/actions']};
for(const [role,ps] of Object.entries(R)) for(const [vw,vh] of [[1366,800],[390,844]]){
 const c=await b.newContext({viewport:{width:vw,height:vh}});const p=await c.newPage();let ev=[];
 p.on('pageerror',e=>ev.push('JS:'+e.message.slice(0,150)));p.on('console',m=>{if(m.type()=='error'&&!/Failed to load resource/.test(m.text()))ev.push('C:'+m.text().slice(0,200))});
 p.on('response',r=>{if(r.status()>=400)ev.push(r.status()+' '+r.request().method()+' '+r.url().replace('http://localhost:5173','').slice(0,90))});
 if(role!='guest'){await p.goto('http://localhost:5173/login');await p.fill('input[type=email]',role+'@hirelens.local');await p.fill('input[type=password]','demo1234');await p.click('button[type=submit]');await p.waitForURL(u=>!u.pathname.includes('login'),{timeout:15000}).catch(()=>ev.push('LOGIN FAIL'));}
 let n=0;for(const u of ps){ev.length=0;await p.goto('http://localhost:5173'+u);await p.waitForTimeout(1300);
  const i=await p.evaluate(()=>({ov:document.documentElement.scrollWidth-innerWidth,t:document.body.innerText.length,load:/Đang tải/.test(document.body.innerText),path:location.pathname}));
  const pr=[...new Set(ev)];if(i.ov>2)pr.push('tràn ngang '+i.ov+'px');if(i.t<80)pr.push('trang gần trống '+i.t);if(i.load)pr.push('kẹt Đang tải');if(i.path!=u.split('?')[0])pr.push('chuyển tới '+i.path);
  const cut=await p.evaluate(()=>{const out=new Set(),w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let n;while(n=w.nextNode()){const e=n.parentElement;if(!e||!e.offsetParent||e.closest('script,style'))continue;for(const m of n.data.matchAll(/[\p{L}\p{N}]{2,20}/gu)){const r=document.createRange();r.setStart(n,m.index);r.setEnd(n,m.index+m[0].length);const t=new Set([...r.getClientRects()].filter(x=>x.width>0).map(x=>Math.round(x.top)));if(t.size>1)out.add(m[0])}}return [...out]});if(cut.length)pr.push('từ bị ngắt: '+cut.slice(0,8).join(', '));
  await p.screenshot({path:'shot/'+role+'_'+vw+'_'+u.replace(/[^a-z0-9]/gi,'_')+'.png',fullPage:true});
  if(pr.length)console.log(role,vw,u,'=>',pr.join(' | '));else n++;}
 console.log('##',role,vw+'px',n+'/'+ps.length,'sạch');await c.close();}
await b.close();})().catch(e=>{console.log('ERR',e.message);process.exit(1)});
