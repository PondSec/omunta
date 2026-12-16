from omunta.audit.election import assess, review, WINDOW
from omunta.core.codec import Reject
import pytest


def candidate():
    return dict(since=0, opt_in=True, synced=True, independent_path=True, maintenance_until=0,
        locked=100000000, conviction=False, days=[dict(end=288*d,observed=288,up=283,assigned=20,delivered=19)
                                                 for d in range(1,181)])


def test_qualification_without_seat_and_expiration():
    c = candidate()
    assert not assess(c,WINDOW)
    pool = {str(i):c for i in range(3)}
    no_seat = review('head',WINDOW,pool,list('abcd'))
    assert len(no_seat['eligible']) == 3 and not no_seat['proposals']
    assert len(review('head',WINDOW,pool,list('abcd'),True)['proposals']) == 3
    assert review('head',WINDOW,pool,['a','b','c',None],True)['proposals'] == [[3,'0']]
    c['days'].pop(0)
    assert 'coverage' in assess(c,WINDOW+288)
    c['days'].append(dict(end=WINDOW+288,observed=288,up=288,assigned=0,delivered=0))
    assert not assess(c,WINDOW+288)


@pytest.mark.parametrize('field,value,reason',[('locked',0,'reserve'),('conviction',True,'revoked'),
    ('maintenance_until',WINDOW+1,'maintenance'),('opt_in',False,'opt_in'),('since',1,'age')])
def test_screen(field,value,reason):
    c = candidate()
    c[field] = value
    assert assess(c,WINDOW) == [reason]


def test_demand_is_unknown_and_duplicates_do_not_count():
    c = candidate()
    for d in c['days']:
        d.update(assigned=0,delivered=0)
    assert assess(c,WINDOW) == ['demand']
    c['days'][1] = c['days'][0]
    with pytest.raises(Reject):
        assess(c,WINDOW)


def test_freeze_signed_locks_and_conflicting_reports():
    from omunta import devnet
    from omunta.audit.handoff import boundary, report, combine
    from omunta.core.registry import Registry
    from dataclasses import replace
    for old_n,new_n in [(4,7),(7,10),(10,16)]:
        ops = devnet.make_operators([old_n])
        old = Registry(devnet.make_genesis(ops)).config()
        new = replace(Registry(devnet.make_genesis(devnet.make_operators([new_n]))).config(),version=1)
        cut = boundary('aa'*32,'bb'*32,old,new,'cc'*32,'dd'*32,'ee'*32)
        row = dict(coin='01'*32,step=0,phase='commit',value='02'*32)
        reports = [report(cut,o.seat,[row] if i==0 else [],o.guardian_seed)
                   for i,o in enumerate(ops[:old.geometry.flat])]
        result = combine(cut,old,reports)
        assert not result['activation'] and result['restrictions']==[[row['coin'],0,row['value']]]
        with pytest.raises(Reject,match='freeze quorum'):
            combine(cut,old,reports[1:])
        with pytest.raises(Reject,match='boundary'):
            combine('00'*32,old,reports)
        reports[1] = report(cut,ops[1].seat,[dict(row,value='03'*32,phase='lock')],ops[1].guardian_seed)
        with pytest.raises(Reject,match='conflicting reports'):
            combine(cut,old,reports)
