import json,urllib.request,urllib.error,time,uuid
B='http://localhost:8080'; R=[]
def call(m,p,tok=None,body=None,files=None,raw=False,timeout=400,base=B):
    h={}
    if tok: h['Authorization']='Bearer '+tok
    data=None
    if files:
        b='x'+uuid.uuid4().hex; h['Content-Type']='multipart/form-data; boundary='+b; data=b''
        for n,fn,ct,c in files: data+=(f'--{b}\r\nContent-Disposition: form-data; name="{n}"; filename="{fn}"\r\nContent-Type: {ct}\r\n\r\n').encode()+c+b'\r\n'
        for k,v in (body or {}).items(): data+=(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n').encode()
        data+=f'--{b}--\r\n'.encode()
    elif body is not None: h['Content-Type']='application/json'; data=json.dumps(body).encode()
    r=urllib.request.Request(base+p,method=m,headers=h,data=data); t=time.time()
    try:
        with urllib.request.urlopen(r,timeout=timeout) as x: s,b=x.status,x.read()
    except urllib.error.HTTPError as e: s,b=e.code,e.read()
    if raw: return s,b
    try: d=json.loads(b) if b else None
    except Exception: d=b[:200]
    if isinstance(d,dict) and set(d)>={'code','data'}: d=d['data']
    return s,d
def ck(name,ok,info=''):
    R.append((name,bool(ok))); print(('PASS ' if ok else 'FAIL ')+name+('' if ok and not info else '  -> '+str(info)[:330]),flush=True); return ok
def login(e,p='demo1234'):
    s,d=call('POST','/api/auth/login',None,{'email':e,'password':p}); return d['token'] if s==200 else (_ for _ in ()).throw(Exception((e,s,d)))
def items(d): return d.get('content',d) if isinstance(d,dict) else d
