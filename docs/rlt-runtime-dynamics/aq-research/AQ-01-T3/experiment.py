import itertools as it, json, hashlib, random, sys, platform, time
from collections import deque, Counter
from pathlib import Path
ROOT=Path(__file__).parent
P=json.loads((ROOT/'protocol.json').read_text())
def digest(x): return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def require(b,msg):
    if not b: raise AssertionError(msg)
def validate(F,G):
    n=len(F)
    if not n or len(G)!=n or not F[0]: raise ValueError('domain')
    m=len(F[0])
    if any(len(r)!=m for r in (*F,*G)): raise ValueError('incomplete table')
    if any(type(t)!=int or not 0<=t<n for r in F for t in r): raise ValueError('successor outside domain')
    for r in G:
        for y in r: hash(y)
    return n,m

def normalize(keys):
    d={}; return tuple(d.setdefault(k,len(d)) for k in keys)

def minimize(F,G):
    n,m=validate(F,G); p=(0,)*n; sizes=[1]
    while True:
        q=normalize((p[s],tuple((G[s][u],p[F[s][u]]) for u in range(m))) for s in range(n))
        if p==q: return p,sizes
        p=q; sizes.append(len(set(p)))

def check(F,G,p):
    n,m=validate(F,G)
    if len(p)!=n or any(type(q)!=int or q<0 for q in p) or set(p)!=set(range(len(set(p)))): raise ValueError('invalid projection')
    reps={}
    for s,b in enumerate(p): reps.setdefault(b,s)
    for s in range(n):
        t=reps[p[s]]
        for u in range(m):
            if G[s][u]!=G[t][u]: return ('observation',s,t,u)
            if p[F[s][u]]!=p[F[t][u]]: return ('transition',s,t,u)
    return None

def quotient(F,G,p):
    require(check(F,G,p) is None,'invalid quotient')
    reps=[p.index(b) for b in range(len(set(p)))]
    return tuple(tuple(p[t] for t in F[s]) for s in reps),tuple(tuple(G[s]) for s in reps)

def bfs(F,G,a,b):
    start=(a,b); todo=deque([start]); pred={start:None}
    while todo:
        x,y=pair=todo.popleft()
        for u in range(len(F[0])):
            if G[x][u]!=G[y][u]:
                word=[u]
                while pred[pair] is not None:
                    pair,v=pred[pair]; word.append(v)
                return tuple(reversed(word))
            nxt=(F[x][u],F[y][u])
            if nxt not in pred: pred[nxt]=(pair,u); todo.append(nxt)
    return None

def trace(F,G,s,w):
    out=[]
    for u in w: out.append(G[s][u]); s=F[s][u]
    return tuple(out)

def partitions(n):
    def rec(p):
        if len(p)==n: yield p; return
        for x in range(max(p,default=-1)+2): yield from rec(p+(x,))
    return list(rec(()))

def brute_valid(F,G,p):
    # independent pairwise implementation, no representative checker
    return all(G[s][u]==G[t][u] and p[F[s][u]]==p[F[t][u]] for s in range(len(F)) for t in range(s) if p[s]==p[t] for u in range(len(F[0])))

def rows(x,m): return tuple(tuple(x[i:i+m]) for i in range(0,len(x),m))

def test(F,G,small=False):
    n,m=validate(F,G); p,sizes=minimize(F,G); require(sizes[-1]==len(set(p)),'size'); Q,H=quotient(F,G,p)
    c=Counter(machines=1,entries=n*m); c['classes']=len(Q); c['rounds']=len(sizes)-1
    for s,u in it.product(range(n),range(m)):
        require(Q[p[s]][u]==p[F[s][u]] and H[p[s]][u]==G[s][u],'identity')
    for s,t in it.combinations(range(n),2):
        w=bfs(F,G,s,t); same=p[s]==p[t]; c['pairs']+=1
        require(same==(w is None),'oracle disagreement')
        if w is not None:
            c['words']+=1; require(len(w)<=n-1,'word bound'); require(trace(F,G,s,w)!=trace(F,G,t,w),'false witness')
            if small:
                for k in range(len(w)):
                    for v in it.product(range(m),repeat=k):
                        require(trace(F,G,s,v)==trace(F,G,t,v),'nonminimal witness'); c['shorter_words']+=1
    if small:
        minimum=n
        for candidate in partitions(n):
            truth=brute_valid(F,G,candidate); got=check(F,G,candidate) is None
            require(truth==got,'candidate checker mismatch'); c['candidate_partitions']+=1; c['valid_partitions']+=truth
            if truth: minimum=min(minimum,len(set(candidate)))
        require(minimum==len(Q),'not minimum')
    return c,p,sizes

def reach(F,starts):
    seen=set(starts); todo=list(starts)
    while todo:
        for t in F[todo.pop()]:
            if t not in seen: seen.add(t); todo.append(t)
    return sorted(seen)

def restrict(F,G,ss):
    ix={s:i for i,s in enumerate(ss)}; return tuple(tuple(ix[t] for t in F[s]) for s in ss),tuple(G[s] for s in ss)

def lift(F,G,k,rng):
    return tuple(tuple(t*k+rng.randrange(k) for t in F[s]) for s in range(len(F)) for _ in range(k)),tuple(G[s] for s in range(len(F)) for _ in range(k))

def main():
    start=time.perf_counter(); result={'protocol':P,'python':sys.version,'platform':platform.platform(),'exhaustive':{},'random':{},'fixtures':{}}; rng=random.Random(P['seed'])
    for n in P['exhaustive']['states']:
        counts=Counter(); hist=Counter(); h=hashlib.sha256(); m=2
        for f in it.product(range(n),repeat=n*m):
            F=rows(f,m)
            for g in it.product(range(2),repeat=n*m):
                G=rows(g,m); c,p,sizes=test(F,G,True); counts.update(c); hist[len(set(p))]+=1; h.update((digest([F,G,p])+'\n').encode())
        result['exhaustive'][str(n)]={'counts':dict(counts),'hist':dict(hist),'ordered_table_projection_sha256':h.hexdigest()}
        print('exhaustive',n,dict(counts),dict(hist),flush=True)
    for n,m in it.product(P['random']['states'],P['random']['inputs']):
        for kind,N in [('random',P['random']['machines_per_cell']),('cloned',P['random']['cloned_machines_per_cell'])]:
            counts=Counter(); hist=Counter(); h=hashlib.sha256()
            for _ in range(N):
                b=n if kind=='random' else n//2
                F=tuple(tuple(rng.randrange(b) for u in range(m)) for s in range(b)); G=tuple(tuple(rng.randrange(2) for u in range(m)) for s in range(b))
                if kind=='cloned': F,G=lift(F,G,2,rng)
                c,p,sizes=test(F,G); counts.update(c); hist[len(set(p))]+=1; h.update((digest([F,G,p])+'\n').encode())
                if kind=='cloned': require(len(set(p))<=b,'clones not merged')
            result['random'][f'{n}x{m}:{kind}']={'counts':dict(counts),'hist':dict(hist),'ordered_table_projection_sha256':h.hexdigest()}
    def fixture(name,F,G,expected):
        c,p,sizes=test(F,G); require(len(set(p))==expected,name); result['fixtures'][name]={'F':F,'G':G,'projection':p,'sizes':sizes,'hash':digest([F,G,p])}; return p
    # delayed distinction and structural-only rejection
    F=tuple((min(s//2+1,2)*2+(1-s%2),s) for s in range(6)); G=tuple(('ACK','ALLOW' if s//2==2 else 'DENY') for s in range(6)); p=fixture('delayed_six',F,G,3)
    require(bfs(F,G,0,2)==(0,1),'delayed word'); require(bfs(F,G,0,1) is None,'clones'); require(check(F,G,(0,0,0,0,1,1))[0]=='transition','horizon1'); require(check(F,G,(0,0,1,2,3,3))[0]=='transition','structural-only'); result['fixtures']['delayed_six'].update(shortest_word=['advance','read'],structural_only_witness=check(F,G,(0,0,1,2,3,3)))
    F=tuple((min(s+1,63),s) for s in range(64)); G=tuple((0,int(s==63)) for s in range(64)); fixture('irreducible_delayed_chain',F,G,64); w=bfs(F,G,0,1); require(len(w)==63,'chain bound'); result['fixtures']['irreducible_delayed_chain']['shortest_word_length']=len(w)
    # hidden grant and irrelevant cache, 8 protected classes x 8 cache values
    S=list(it.product(range(2),range(2),range(2),range(8))); idx={s:i for i,s in enumerate(S)}
    def step(s,u):
        g,e,p,c=s
        return [( (1,e,p,c),'ISSUED'),((0,e,p,c),'REVOKED'),((g,1,p,c),'VERIFIED'),((g,0,p,c),'INVALIDATED'),(s,'ALLOW' if g and e else 'DENY'),((g,e,int(bool(g and e)),c),'REVIEW'),((g,e,p,(c+1)%8),'CACHE'),(s,(e,p))][u]
    F=tuple(tuple(idx[step(s,u)[0]] for u in range(8)) for s in S); G=tuple(tuple(step(s,u)[1] for u in range(8)) for s in S); fixture('authority_cache',F,G,8); require(bfs(F,G,idx[(0,1,0,0)],idx[(1,1,0,0)])==(4,),'grant mismatch')
    # rejected action increments audit counter; rejection side effects must survive
    S=list(it.product(range(2),range(2))); ix={s:i for i,s in enumerate(S)}; F=tuple((ix[(g,c if g else 1-c)],ix[(1,c)],i) for i,(g,c) in enumerate(S)); G=tuple(('ALLOW' if g else 'DENY','GRANT',c) for g,c in S); fixture('denial_side_effect',F,G,4)
    # reachable subset, joint contracts, witnesses
    F=((1,0),(1,0),(2,2)); G=((0,0),(1,0),(2,2)); fixture('all_states',F,G,3); ss=reach(F,[0]); require(ss==[0,1],'reachable'); fixture('reachable_only',*restrict(F,G,ss),2)
    S=list(it.product(range(4),range(3),range(8))); F=tuple((i,) for i in range(len(S))); ps=[]
    for k in range(3): ps.append(fixture('contract_'+str(k),F,tuple((s[k],) for s in S),[4,3,8][k]))
    joint=fixture('joint_authority_evidence',F,tuple(((s[0],s[1]),) for s in S),12); require(all((joint[a]==joint[b])==all(p[a]==p[b] for p in ps[:2]) for a,b in it.combinations(range(len(S)),2)),'joint intersection')
    witnesses={'a':'same','b':'same'}; require(len(set(witnesses.values()))==1 and len(witnesses)==2,'witness distinction'); result['fixtures']['witness_collision']={'outputs':1,'witnesses':2,'status':'distinction retained in claim checks only'}
    contract={'version':1,'F':((0,),),'G':((0,),)}; altered=dict(contract,version=2); require(digest(contract)!=digest(altered),'version binding'); result['fixtures']['stale_version']={'old':digest(contract),'new':digest(altered),'status':'digest mismatch, not full receipt implementation'}
    for name,F,G in [('missing',((0,1),(1,)),((0,0),(0,0))),('out_of_domain',((2,),),((0,),)),('empty',(),())]:
        try: minimize(F,G)
        except ValueError as e: result['fixtures'][name]={'status':'BLOCKED','reason':str(e)}
        else: raise AssertionError(name)
    try: check(((0,),),((0,),),(2,))
    except ValueError: result['fixtures']['invalid_projection']={'status':'BLOCKED'}
    else: raise AssertionError('invalid projection')
    result['elapsed_seconds']=round(time.perf_counter()-start,3); result['status']='PASS'; result['script_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(); result['protocol_sha256']=hashlib.sha256((ROOT/'protocol.json').read_bytes()).hexdigest(); (ROOT/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n'); print('PASS',result['elapsed_seconds'],flush=True)
if __name__=='__main__': main()
