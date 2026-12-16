"""Non-destructive diagnostics for the volatile seal backend; no certification."""
import ctypes.util,platform,resource,sys
from pathlib import Path
from .codec import H,verify
from .ledger import seal_msg
from .secure import SealKey,harden_process

def run():
    report={'platform':platform.system(),'libsodium_found':bool(ctypes.util.find_library('sodium')),'core_limit_before':list(resource.getrlimit(resource.RLIMIT_CORE)),'memlock_limit':list(resource.getrlimit(resource.RLIMIT_MEMLOCK)),'swap_devices':None,'native_guarded_allocation':False,'native_signature_verified':False,'target_buffer_zeroized':False,'attested_erase':False,'snapshot_protection_verified':False,'hsm_backend':False}
    if sys.platform.startswith('linux'):
        try: report['swap_devices']=max(0,len(Path('/proc/swaps').read_text().splitlines())-1)
        except OSError: pass
    k=None
    try:
        harden_process(); report['core_limit_after']=list(resource.getrlimit(resource.RLIMIT_CORE)); chain,obj=H('doctor chain'),H('doctor object'); k=SealKey(chain,obj); report['native_guarded_allocation']=True
        m=seal_msg(chain,obj,H('doctor test')); report['native_signature_verified']=verify(k.public,m,k.sign(m)); k.destroy(); report['target_buffer_zeroized']=k.wiped
    except (RuntimeError,OSError,ValueError,AttributeError) as e: report['error']=str(e)
    finally:
        if k is not None and k.alive: k.destroy()
    report['lab_backend_available']=all(report[x] for x in ('native_guarded_allocation','native_signature_verified','target_buffer_zeroized'))
    report['note']='Local process test only. Does not verify absence of previous copies, snapshots, hibernation, kernel capture or compromised firmware. No real money.'
    return report
