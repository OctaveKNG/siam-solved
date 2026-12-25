"""Check the five cases of Lemma 3 in the proof of Theorem 2.
From the root of OctaveKNG/siam-solved: python3 -I python/verify_general_k1.py [5 6 ...].
Uses the project's rules with A=player 0 and D=player 1 throughout.
Checks every orientation, even on boards not reached from the initial position.
"""
import sys
from pathlib import Path
from collections import Counter
if not __debug__: sys.exit('Run without -O')
sys.path.insert(0,str(Path(__file__).resolve().parent))
import siam_rules as R

def verify(n):
    assert n>=5
    g=R.Geometry(n)
    m=n//2
    W=frozenset(i for i,c in enumerate(R.initial_board(n)) if c==R.ROCK)
    ends=(m*n,m*n+n-1)
    reserve=-1
    cells=[p for p in range(n*n) if p not in W]
    V=cells+[reserve]
    border={p for p in cells if g.border[p]}
    def neighbours(p):
        if p==reserve: return border
        near={t for t in g.step[p] if t is not None and t not in W}
        if p in border: near.add(reserve)
        return near
    ball={p:neighbours(p)|{p} for p in V}
    def sigma(p):
        if p==reserve or p in ends: return reserve
        h=p//n-m
        r=m-h-(1 if h>0 else -1)
        return r*n+p%n if 0<=r<n else reserve
    for p in V:
        assert all(sigma(t) in ball[sigma(p)] for t in ball[p])
        if sigma(p)!=reserve: assert p!=reserve and abs(p//n-sigma(p)//n)>=3
    def orientations(p):
        return (-1,) if p==reserve else range(4)
    def face(p,o):
        return None if p==reserve else g.step[p][o]
    def outward_or_corner(p,o):
        return (p==reserve or p in border and
                (face(p,o) is None or g.step[p].count(None)==2))
    def toward(p,o):
        return p!=reserve and (p//n-m)*(1 if o==0 else -1 if o==2 else 0)<0
    def kinds(a,u,d,v):
        # The wall is intact. Positions returned as a string to permit overlaps.
        out=''
        if d in ball[sigma(a)] and (a!=reserve or outward_or_corner(d,v)):
            if not (face(a,u) in W and d==sigma(a) and toward(d,v)): out+='I'
        if a==reserve or d==reserve: return out
        x,y=a%n,a//n
        h=y-m
        if a in ends and d%n==(1 if x==0 else n-2) and abs(d//n-m)==1 and toward(d,v):
            out+='C'
        agree=(face(a,u)==d)==(face(d,v)==a)
        if abs(h)==1 and x in (0,n-1) and d==a+(1 if x==0 else -1) and agree:
            out+='S'
        if abs(h)>=2 and d==a+(-n if h>0 else n) and (not W.intersection(g.step[d]) or agree):
            out+='H'
        return out
    def board(a,u,d,v,rocks):
        b=[0]*g.S
        for t in rocks: b[t]=1
        if a!=reserve: assert not b[a]; b[a]=R.animal(0,u)
        if d!=reserve: assert not b[d]; b[d]=R.animal(1,v)
        return tuple(b)
    def states():
        for a in V:
            for d in V:
                if a==d!=reserve: continue
                for u in orientations(a):
                    for v in orientations(d):
                        codes=kinds(a,u,d,v)
                        if codes: yield board(a,u,d,v,W),codes
        for a in sorted(W):
            for direction,u,v in ((n,0,2),(-n,2,0)):
                yield board(a,u,a+2*direction,v,W.difference([a])|{a+direction}),'B'
    good=dict(states())
    assert 'I' in good[R.initial_board(n)]
    for lab,(kind,b) in R.moves(R.initial_board(n),1,1,g):
        _,p,o=lab.split()
        if outward_or_corner(int(p),int(o)): assert 'I' in good[b]
    # Check the particular *type* of reply used in the proof, not only closure.
    def loc(b,role):
        return next((i for i,c in enumerate(b) if c>=2 and R.owner(c)==role),reserve)
    def expected(case,lab,b,x):
        a,d=loc(b,0),loc(b,1)
        aa,dd=loc(x,0),loc(x,1)
        t=lab.split()[0]
        if case=='B': return ('C' if aa in ends else 'I'), 'push', None
        if case=='C':
            if abs(aa-d)==1 and aa//n==d//n: return 'S','rotate',d
            return 'I','move',d//n*n+a%n
        if case=='S':
            if t=='rotate': return 'S','rotate',d
            return ('I' if aa==reserve or aa in ends else 'H'),'move',a
        if case=='H':
            if t=='rotate': return 'H','rotate',d
            if t=='exit': return ('I','exit',reserve) if d in border else ('I','move',a)
            if t=='push':
                if dd in ends: return 'I','move',dd+(dd-aa)
                return 'H','rotate',dd
            return 'H','move',d+aa-a
        assert case=='I'
        if t in ('push','enter-push'):
            if any(x[q]!=R.ROCK for q in W):
                goal=sigma(a)
                return 'B',('rotate' if dd==goal else 'enter' if dd==reserve else 'move'),goal
            if dd!=reserve: return 'I','exit',reserve
            return 'I','enter',None if sigma(aa)==reserve else sigma(aa)
        if d not in ball[sigma(aa)]:
            p=sigma(a)
            return 'I',('exit' if p==reserve else 'enter' if d==reserve else 'move'),p
        if d!=reserve: return ('I','exit',reserve) if aa==reserve else ('I','rotate',d)
        return 'I','enter',None if sigma(aa)==reserve else sigma(aa)
    answers={}
    totals=Counter()
    for b,cases in good.items():
        for lab,(kind,x) in R.moves(b,0,1,g):
            assert kind=='board',(R.to_str(b),lab,kind)
            if x not in answers:
                opts=set()
                for reply,(k,y) in R.moves(x,1,1,g):
                    if k!='board' or y not in good: continue
                    typ=reply.split()[0]
                    target=loc(y,1)
                    for tag in good[y]:
                        opts.add((tag,typ,target)); opts.add((tag,typ,None))
                answers[x]=opts
            for case in cases:
                req=expected(case,lab,b,x)
                assert req in answers[x],(n,case,R.to_str(b),lab,R.to_str(x),req,answers[x])
                totals[case]+=1
    expected = {5:3689, 6:5849, 7:8329, 8:11417, 9:14761, 10:18777, 11:22985}
    if n in expected: assert len(good)==expected[n]
    print(f'n={n:2d}   boards={len(good):6d}   cases I,B,C,S,H='
          +','.join(str(sum(tag in codes for codes in good.values())) for tag in 'IBCSH')
          +f'   case-move pairs={sum(totals.values()):7d}   failures=0',flush=True)
if __name__=='__main__':
    for n in (list(map(int,sys.argv[1:])) or range(5,12)): verify(n)
