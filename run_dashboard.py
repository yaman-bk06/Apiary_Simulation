"""Local-only Python bridge for the existing 3D HTML. No packages required."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import argparse,json,webbrowser,threading
from report_model import compute,demo,verify_source
ROOT=Path(__file__).resolve().parent
class Handler(BaseHTTPRequestHandler):
    def respond(self,status,data,kind='application/json; charset=utf-8'):
        if isinstance(data,dict):data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
    def do_GET(self):
        path=urlsplit(self.path).path
        if path in ('/','/dashboard.html'):
            self.respond(200,(ROOT/'dashboard/index.html').read_bytes(),'text/html; charset=utf-8')
        elif path=='/bridge.js':
            self.respond(200,(ROOT/'dashboard/bridge.js').read_bytes(),'text/javascript; charset=utf-8')
        elif path=='/api/health':self.respond(200,{'ok':True,'source':'V5 HTML','mode':'reference computations / illustrative demo'})
        else:self.respond(404,{'error':'Not found'})
    def do_POST(self):
        path=urlsplit(self.path).path
        if path not in ('/api/calculate','/api/demo'):return self.respond(404,{'error':'Not found'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 1<=n<=100_000:raise ValueError('Invalid request size.')
            p=json.loads(self.rfile.read(n))
            if not isinstance(p,dict):raise ValueError('JSON object required.')
            self.respond(200,(compute if path=='/api/calculate' else demo)(p))
        except (ValueError,KeyError,TypeError,OverflowError) as e:self.respond(400,{'error':str(e)})
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8502);parser.add_argument('--no-browser',action='store_true');args=parser.parse_args()
    verify_source()
    with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
        url=f'http://127.0.0.1:{server.server_port}'
        print('Honey Line V5 + Python report bridge: '+url,flush=True)
        if not args.no_browser:threading.Timer(.5,lambda:webbrowser.open(url)).start()
        try:server.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':main()
