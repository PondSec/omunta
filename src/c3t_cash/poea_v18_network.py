"""Local v18 state persistence, proof gossip and signer gates.
No external trust service, no remote signing, no public Internet guarantees.
"""
from . import poea as old, poea_gossip as gossip, poea_v18 as v, hybrid_quorum as hq
from .codec import decode, encode, require

class Store(old.Store):
    ledger_type=v.Ledger
    record_fields='step body votes ready'

class EvidencePool(gossip.EvidencePool):
    def verify_proof(self,proof):
        v.evidence(self.ledger,proof)
        return old.verify_evidence(self.ledger,proof)

    def check_vote(self,step,proposal,vote):
        s=old.checked_vote(self.ledger,step,proposal,vote)
        require(vote['key'] in self.ledger.eligible_history[step], 'historically ineligible vote')
        return s

    def accepted_keys(self): return set(self.ledger.book.key_owner)
    def inventory_limit(self): return v.MAX_IDENTITIES

    def pending(self):
        found={}
        for k in self.inventory():
            op=self.ledger.book.key_owner[k]
            if self.ledger.book.accounts[op].status!='banned' and op not in found:
                found[op]=self.get(k)
        return [found[op] for op in sorted(found)]

    def quarantined(self,key):
        op=self.ledger.book.key_owner.get(key)
        if op is None: return False
        if self.ledger.book.accounts[op].status=='banned': return True
        return any(self.ledger.book.key_owner[k]==op for k in self.inventory())

    def status(self):
        return {'state':'FROZEN' if self.ledger.frozen else 'PROOF_PENDING' if self.pending() else 'NO_KNOWN_CONFLICT',
                'pending_operators':[v.evidence(self.ledger,p)[0] for p in self.pending()]}

class DurableSigner(old.DurableSigner):
    def vote(self,ledger,body,*,now,pool=None):
        require(isinstance(ledger,v.Ledger) and not ledger.frozen and ledger.pin==self.pin and ledger.authorized(self.key),'signer ineligible or frozen')
        _,_,_,_,convictions=ledger.prepare(body,now=now)
        require(isinstance(pool,EvidencePool) and pool.ledger is ledger,'verified local evidence pool required')
        require(not pool.quarantined(self.key),'locally quarantined signer')
        mandatory={v.evidence(ledger,p)[0] for p in pool.pending()[:v.MAX_PROOFS]}
        require(mandatory<={op for op,_ in convictions},'known proof omitted')
        pr=v.proposal(ledger,body); s=ledger.state
        with self.mu:
            self.db.execute('BEGIN IMMEDIATE')
            try:
                last=self.db.execute('SELECT step,head FROM votes ORDER BY step DESC LIMIT 1').fetchone()
                require(last is None or (last[0]<=s.step and last[0] in ledger.parents and ledger.parents[last[0]].head==last[1]),'stale or conflicting ancestry')
                row=self.db.execute('SELECT head,payload,vote FROM votes WHERE step=?',(s.step,)).fetchone()
                if row is not None:
                    require(row[:2]==(s.head,pr['payload']),'sign-once conflict'); vote=decode(row[2]); old.checked_vote(ledger,s.step,pr,vote)
                else:
                    vote=hq.vote(self.secret,s,pr)
                    self.db.execute('INSERT INTO votes VALUES (?,?,?,?)',(s.step,s.head,pr['payload'],encode(vote)))
                self.db.execute('COMMIT'); return vote
            except BaseException:
                self.db.execute('ROLLBACK'); raise

    def ready(self,ledger,body,*,now,pool=None):
        # READY does not authorize an old-state decision. It explicitly binds
        # the proposed successor policy to the exact old parent/action.
        require(isinstance(ledger,v.Ledger) and ledger.pin==self.pin,'chain')
        b,_,_,nxt,_=ledger.prepare(body,now=now)
        require(nxt is not None and b.authorized(self.key) and self.key in nxt.index,'new signer ineligible')
        require(isinstance(pool,EvidencePool) and pool.ledger is ledger,'verified local evidence pool required')
        require(not pool.quarantined(self.key) and not pool.pending(),'known proof omitted')
        return hq.vote(self.secret,ledger.state,v.ready_proposal(ledger,body,nxt),'ready',nxt)

Gossip=gossip.Gossip
