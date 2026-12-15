"""Local test harness only; faults are not enabled in the shipping RPC server."""
import os,sys
from pathlib import Path
from c3t_cash.network import LabServer, Handler
from c3t_cash.witness import Witness
from c3t_cash.secure import harden_process
from c3t_cash.codec import encode
p=Path(sys.argv[1]); stage=sys.argv[2]; harden_process()
def fault(point):
    if point==stage: os._exit(73)
w=Witness(p,fault=fault); server=LabServer(('127.0.0.1',0),Handler,(p/'rpc.token').read_text().strip(),w)
print(encode({'port':server.server_address[1],'public':w.public}).decode(),flush=True)
server.serve_forever()
