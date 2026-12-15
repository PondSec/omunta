from c3t.audit.election import assess, review, WINDOW
from c3t.core.codec import Reject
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
