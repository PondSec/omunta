import argparse,json,sys
from pathlib import Path
from .policy import INITIAL,HALVING,ROUND_SECONDS,ATOMS,reward,cap
from .codec import *
from .ledger import Ledger
from .witness import init_identity
from .network import serve

def coins(atoms): return f'{atoms//ATOMS}.{atoms%ATOMS:08d}'
def main(argv=None):
    p=argparse.ArgumentParser(prog='c3t',description='C3T Cash research tools; test coins have no monetary value')
    sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('policy'); a.add_argument('--epoch',type=int,default=0)
    a=sub.add_parser('init-identity'); a.add_argument('--dir',required=True)
    a=sub.add_parser('serve'); a.add_argument('--dir',required=True); a.add_argument('--port',type=int,default=0); a.add_argument('--relay',action='store_true')
    a=sub.add_parser('verify'); a.add_argument('file'); a.add_argument('--pin',required=True)
    a=sub.add_parser('balance'); a.add_argument('file'); a.add_argument('--pin',required=True); a.add_argument('--owner',required=True)
    sub.add_parser('doctor')
    a=sub.add_parser('demo'); a.add_argument('--output')
    a=p.parse_args(argv)
    if a.cmd=='policy': print(json.dumps({'initial_reward_coins':coins(INITIAL),'halving_rounds':HALVING,'round_seconds':ROUND_SECONDS,'halving_seconds':HALVING*ROUND_SECONDS,'epoch':a.epoch,'reward_coins':coins(reward(a.epoch)),'max_supply_atoms':cap(),'max_supply_coins':coins(cap())},indent=2))
    elif a.cmd=='init-identity': print(init_identity(a.dir))
    elif a.cmd=='serve': serve(a.dir,a.port,a.relay)
    elif a.cmd in ('verify','balance'):
        x=decode(Path(a.file).read_bytes()); l=Ledger(x['genesis'],a.pin,x['records']); data={'state':'VERIFIED_PREFIX','records':len(l.records),'minted_atoms':l.total}
        if a.cmd=='balance': require(hexstr(a.owner,32),'owner public key'); data['balance_atoms']=sum(s['units'] for s in l.unspent.values() if s['kind']=='coin' and s['owner']==a.owner)
        print(json.dumps(data,indent=2))
    elif a.cmd=='doctor':
        from .doctor import run
        print(json.dumps(run(),indent=2))
    elif a.cmd=='demo':
        from .demo import run
        print(json.dumps(run(a.output),indent=2))
if __name__=='__main__': main()
