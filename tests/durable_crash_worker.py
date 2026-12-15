"""Crash harness: exits without Python cleanup at exact persistence boundaries."""
import os, sys
from pathlib import Path
from c3t_cash.witness import Witness
from c3t_cash.secure import harden_process
from c3t_cash.codec import decode
harden_process()
path, payload, stage, occurrence = sys.argv[1:]
w=Witness(path)
x=decode(Path(payload).read_bytes()); occurrence=int(occurrence); count=0

def fault(point):
    global count
    if point==stage:
        count+=1
        if count==occurrence: os._exit(73)
w.fault=fault
getattr(w,x['method'])(*x['args'])
w.close()
raise SystemExit(74)
