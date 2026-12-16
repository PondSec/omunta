import os, sys
from pathlib import Path
from omunta_legacy.codec import decode
from omunta_legacy.dsce_store import Node
p,request,point=sys.argv[1:]
x=decode(Path(request).read_bytes())
def crash(here):
    if here==point: os._exit(73)
n=Node(p,clock=lambda:x['now'],fault=crash)
try: n.accept(x['g'],x['records'],x['body'],x['authorization'])
finally: n.close()
