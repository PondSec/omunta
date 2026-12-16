"""Local authenticated DSCE lab RPC. No Internet-facing service."""
import argparse, hmac
from pathlib import Path
from .codec import H, decode, encode, fields, require, hexstr, MAX_WIRE, Reject
from .network import Peer, LabServer, Handler
from .dsce_store import Node
from .dsce import Ledger
from .secure import harden_process

METHODS={'authorize':3,'accept':4,'publish':3,'fetch':1,'status':4}
class DSCEPeer(Peer):
    def __getattr__(self,name):
        if name in METHODS: return lambda *args:self.call(name,*args)
        raise AttributeError(name)

class DSCEHandler(Handler):
    def do_POST(self):
        try:
            require(self.path=='/rpc' and hmac.compare_digest(self.headers.get('X-Lab-Token',''),self.server.token),'unauthorized')
            n=self.headers.get('Content-Length',''); require(n.isascii() and n.isdigit() and len(n)<=8 and 0<int(n)<=MAX_WIRE,'length'); require(not self.headers.get('Transfer-Encoding'),'transfer encoding')
            b=self.rfile.read(int(n)); require(len(b)==int(n),'truncated'); x=decode(b)
            require(fields(x,'method args') and type(x['args']) is list and type(x['method']) is str,'RPC shape')
            m,a=x['method'],x['args']; be=self.server.backend
            if m=='identity' and not a: result=be.public
            elif m in METHODS and len(a)==METHODS[m]: result=getattr(be,m)(*a)
            else: raise Reject('unsupported RPC')
            self.reply(200,{'ok':True,'result':result})
        except (ValueError,TypeError,KeyError,IndexError,OSError) as e:
            try: self.reply(400,{'ok':False,'error':str(e)[:250] if isinstance(e,Reject) else 'invalid request'})
            except OSError: pass
        except Exception:
            try: self.reply(500,{'ok':False,'error':'internal failure; no automatic recovery'})
            except OSError: pass

def serve(path,port):
    p=Path(path); harden_process(); token=(p/'rpc.token').read_text().strip(); require(hexstr(token,32),'invalid token')
    be=Node(p); server=None
    try:
        server=LabServer(('127.0.0.1',port),DSCEHandler,token,be)
        print(encode({'port':server.server_address[1],'role':be.role,'public':be.public}).decode(),flush=True)
        server.serve_forever()
    finally:
        if server: server.server_close()
        be.close()

def main(argv=None):
    p=argparse.ArgumentParser(description='OMT DSCE v1 research-only loopback tools')
    sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('serve'); a.add_argument('--dir',required=True); a.add_argument('--port',type=int,default=0)
    a=sub.add_parser('verify'); a.add_argument('file'); a.add_argument('--pin',required=True)
    a=p.parse_args(argv)
    if a.cmd=='serve': serve(a.dir,a.port)
    else:
        x=decode(Path(a.file).read_bytes()); l=Ledger(x['genesis'],a.pin,x['records']); print(encode({'state':'VERIFIED_PREFIX','records':len(l.records),'minted_atoms':l.total}).decode())
if __name__=='__main__': main()
