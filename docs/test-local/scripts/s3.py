import http.server,urllib.parse
D={}
class H(http.server.BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def k(s): return urllib.parse.unquote(urllib.parse.urlparse(s.path).path)
    def r(s,c,b=b'',t='application/xml',h={}):
        s.send_response(c); s.send_header('Content-Length',str(len(b))); s.send_header('Content-Type',t); s.send_header('ETag','"x"')
        for a,v in h.items(): s.send_header(a,v)
        s.end_headers(); 
        if s.command!='HEAD': s.wfile.write(b)
    def do_PUT(s):
        n=int(s.headers.get('Content-Length',0)); b=s.rfile.read(n)
        if 'aws-chunked' in s.headers.get('Content-Encoding','') or 'STREAMING' in s.headers.get('x-amz-content-sha256',''):
            o=b'';i=0
            while True:
                j=b.index(b'\r\n',i); z=int(b[i:j].split(b';')[0],16)
                if z==0: break
                o+=b[j+2:j+2+z]; i=j+2+z+2
            b=o
        D[s.k()]=(b,s.headers.get('Content-Type','application/octet-stream')); s.r(200)
    def do_GET(s):
        if s.k()=='/_keys': return s.r(200,'\n'.join(f'{k} {len(v[0])}' for k,v in D.items()).encode(),'text/plain')
        if s.k() in D: return s.r(200,D[s.k()][0],D[s.k()][1])
        s.r(404,b'<Error><Code>NoSuchKey</Code><Message>x</Message></Error>')
    do_HEAD=do_GET
    def do_DELETE(s): D.pop(s.k(),None); s.r(204)
    def log_message(s,*a): pass
http.server.ThreadingHTTPServer(('0.0.0.0',9000),H).serve_forever()
