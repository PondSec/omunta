"""Crash harness: exits without Python cleanup at exact persistence boundaries."""
import os, sys
from pathlib import Path
from omunta_legacy.witness import Witness
from omunta_legacy.secure import harden_process
from omunta_legacy.codec import decode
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
