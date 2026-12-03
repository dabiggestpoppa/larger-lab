import itertools as I, random, time, json, hashlib, platform, sys, tracemalloc
from fractions import Fraction as F
from collections import Counter
from pathlib import Path
P=Path(__file__).parent; CAP=65536; SEED=20261203
class Budget(Exception):pass
def req(x,msg):
 if not x:raise AssertionError(msg)
def tick(t):
 if time.monotonic()-t>10:raise Budget('10s instance')
def validate(A,n,o):
 if type(n)!=int or n<0 or any(len(r)!=n or any(type(a)!=int or a<0 for a in r) for r in A) or len(o)!=n or any(type(j)!=int for j in o) or sorted(o)!=list(range(n)):raise ValueError('schema')
def valid(A,x):return all(sum(a*b for a,b in zip(r,x))==1 for r in A)
def brute(A,n):
 t=time.monotonic();c=0;w=None
 for i,x in enumerate(I.product((0,1),repeat=n)):
  if i%1024==0:tick(t)
  if valid(A,x):c+=1;w=x if w is None else w
 return c,w,2**n
def cover(A,n):
 t=time.monotonic();cols={j:frozenset(i for i,r in enumerate(A) if r[j]) for j in range(n) if all(r[j]<2 for r in A)};free=sum(not s for s in cols.values());cols={j:s for j,s in cols.items() if s};calls=0
 def rec(rem,chosen):
  nonlocal calls
  calls+=1
  if calls%256==0:tick(t)
  if not rem:return 1,chosen
  r=min(rem,key=lambda r:sum(r in s and s<=rem for s in cols.values()));c=0;w=None
  for j,s in cols.items():
   if r in s and s<=rem:
    z,x=rec(rem-s,chosen+(j,));c+=z
    if z and w is None:w=x
  return c,w
 c,w=rec(frozenset(range(len(A))),());return c*2**free,tuple(int(j in w) for j in range(n)) if w is not None else None,calls
def supp(A):return [set(j for j,a in enumerate(r) if a) for r in A]
def greedy(A,n):
 S=supp(A);p=set();o=[]
 while len(o)<n:
  j=min(set(range(n))-p,key=lambda j:(-sum(bool(s&p) and s-p=={j} for s in S),sum(not(s&p) and j in s and len(s)>1 for s in S),j));p.add(j);o.append(j)
 return o
def dp(A,n,o=None,active=True,cap=CAP,mut=None,detail=False):
 if type(n)!=int or n<0:raise ValueError('dimension')
 o=list(range(n)) if o is None else list(o);validate(A,n,o);t=time.monotonic();m=len(A);S=supp(A);p=set();old=() if active else tuple(range(m));D={tuple(0 for _ in old):(1,0)};sizes=[1];widths=[0];attempts=0;layers=[D];edges=[]
 if any(not s for s in S):return dict(count=0,witness=None,peak=0,width=0,attempts=0,sizes=[0],bits=0)
 for j in o:
  p.add(j);new=tuple(i for i,s in enumerate(S) if s&p and s-p) if active else tuple(range(m));close=[i for i,s in enumerate(S) if j in s and s<=p];widths.append(sum(bool(s&p and s-p) for s in S));N={};E={}
  for q,(c,w) in D.items():
   if attempts%512==0:tick(t)
   raw=dict(zip(old,q))
   for b in (0,1):
    attempts+=1;v=[raw.get(i,0)+A[i][j]*b for i in range(m)]
    if mut!='overflow' and max(v,default=0)>1:continue
    if active and mut!='close' and any(v[i]!=1 for i in close):continue
    k=tuple(min(2,v[i]) for i in new);z,u=N.get(k,(0,w|(b<<j)));N[k]=(c if mut=='overwrite' else c+z,u);E[q,b]=k
    if len(N)>cap:raise Budget('live state cap')
  old=new;D=N;sizes.append(len(D))
  if detail:layers.append(D);edges.append(E)
 c,w=D.get(() if active else (1,)*m,(0,0));out=dict(count=c,witness=tuple((w>>j)&1 for j in range(n)) if c else None,peak=max(sizes),width=max(widths),attempts=attempts,sizes=sizes,bits=c.bit_length())
 if detail:out.update(layers=layers,edges=edges)
 return out
def rational(A,n):
 t=time.monotonic();M=[[F(a) for a in row]+[F(1)] for row in A];piv=[];r=0
 for j in range(n):
  k=next((k for k in range(r,len(M)) if M[k][j]),None)
  if k is None:continue
  M[r],M[k]=M[k],M[r];a=M[r][j];M[r]=[x/a for x in M[r]]
  for k in range(len(M)):
   if k!=r and M[k][j]:a=M[k][j];M[k]=[x-a*y for x,y in zip(M[k],M[r])]
  piv.append(j);r+=1
 free=[j for j in range(n) if j not in piv];d=len(free)
 if any(not any(row[:n]) and row[n] for row in M):return 0,None,r,d,0,False
 if 2**d>CAP:raise Budget('coordinate cap')
 c=0;w=None
 for i,u in enumerate(I.product((0,1),repeat=d)):
  if i%256==0:tick(t)
  x=[0]*n
  for j,a in zip(free,u):x[j]=a
  for k,j in enumerate(piv):x[j]=M[k][n]-sum(M[k][f]*x[f] for f in free)
  if all(a in (0,1) for a in x):
   x=tuple(int(a) for a in x);req(valid(A,x),'rref witness');c+=1;w=x if w is None else w
 return c,w,r,d,2**d,True
T={'PST-U':[(1,2,8),(2,4,6),(7,8,9),(3,5,9),(1,8,9),(5,6,7),(3,6,7),(2,3,4),(1,4,5)],'PST-S':[(4,5,6),(1,3,7),(1,5,9),(2,3,9),(4,7,8),(2,7,8),(3,6,8),(2,5,9),(1,4,6)],'HNC-U':[(1,3,5),(1,3,6),(1,3,9),(2,4,7),(2,4,8),(2,5,6),(4,7,8),(5,7,9),(6,8,9)],'HNC-M':[(1,2,5),(1,3,7),(1,4,8),(2,3,9),(2,5,9),(3,4,6),(4,6,8),(5,7,9),(6,7,8)]};T={k:tuple(tuple(int(j in r) for j in range(1,10)) for r in v) for k,v in T.items()}
def trial(A,n,orders):
 b,w,checks=brute(A,n);c,cw,calls=cover(A,n);z,zw,rank,d,rc,consistent=rational(A,n);req(b==c==z,'counts');out=[]
 for o in orders:
  for active in (False,True):
   a=dp(A,n,o,active);req(a['count']==b and (not b or valid(A,a['witness'])),'dp');out.append(a)
 for x in (w,cw,zw):req((x is None)==(b==0) and (x is None or valid(A,x)),'witness')
 return dict(A=A,n=n,count=b,assignments=checks,cover_calls=calls,rank=rank,nullity=d,rational_candidates=rc,consistent=consistent,witnesses=[w,cw,zw],dp=out)
def exhaustive(dims,k):
 for m,n in dims:
  for v in I.product(range(k),repeat=m*n):
   if k==3 and 2 not in v:continue
   yield tuple(tuple(v[i*n:(i+1)*n]) for i in range(m)),n,'exhaustive'
def seeded():
 rng=random.Random(SEED)
 for n in (6,9,12):
  for m in (n//2,n):
   for kind in ('binary','weighted','planted'):
    for _ in range(12):
     if kind=='binary':A=tuple(tuple(int(rng.random()<.35) for j in range(n)) for i in range(m))
     elif kind=='weighted':A=tuple(tuple(rng.randrange(4) for j in range(n)) for i in range(m))
     else:
      x=tuple(rng.randrange(2) for j in range(n))
      while not any(x):x=tuple(rng.randrange(2) for j in range(n))
      A=[]
      for i in range(m):
       j=rng.choice([j for j in range(n) if x[j]]);A.append(tuple(1 if k==j else (rng.choice((1,2)) if not x[k] and rng.random()<.35 else 0) for k in range(n)))
      A=tuple(A);req(valid(A,x),'plant')
     yield A,n,kind
def subset(A,n):
 S=supp(A);W={};R={}
 for mask in range(1<<n):
  p=[j for j in range(n) if mask>>j&1];ps=set(p);a=[i for i,s in enumerate(S) if s&ps and s-ps];c=[i for i,s in enumerate(S) if s<=ps];W[mask]=len(a);h=set()
  for x in I.product((0,1),repeat=len(p)):
   v=[sum(r[j]*b for j,b in zip(p,x)) for r in A]
   if max(v,default=0)<=1 and all(v[i]==1 for i in c):h.add(tuple(v[i] for i in a))
  R[mask]=len(h)
 return W,R
def opt(n,f,add=False):
 D={0:(0 if add else f[0],())}
 for mask in range(1,1<<n):
  D[mask]=min((D[mask^(1<<j)][0]+2*f[mask^(1<<j)] if add else max(D[mask^(1<<j)][0],f[mask]),D[mask^(1<<j)][1]+(j,)) for j in range(n) if mask>>j&1)
 return D[(1<<n)-1]
def score(o,W,R):
 mask=0;w=W[0];r=R[0];a=0
 for j in o:a+=2*R[mask];mask|=1<<j;w=max(w,W[mask]);r=max(r,R[mask])
 return w,r,a

def main():
 out={'seed':SEED,'python':sys.version,'platform':platform.platform(),'families':{}};raw=P/'cases.jsonl';raw.write_text('');seeds=[];rng=random.Random(SEED)
 def save():(P/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
 def fam(k,fn):
  t=time.monotonic();print(k,flush=True)
  try:z=fn(t);z['status']='PASS' if z.get('complete',True) else 'INCONCLUSIVE'
  except Budget as e:z={'status':'INCONCLUSIVE','reason':str(e)}
  except Exception as e:out['families'][k]={'status':'FAIL','error':repr(e)};save();raise
  z['seconds']=round(time.monotonic()-t,4);out['families'][k]=z;save();print(k,z['status'],z['seconds'],flush=True)
 def census(t,gen,k,target):
  C=Counter();H=Counter();S=Counter();K=Counter();h=hashlib.sha256()
  with raw.open('a') as f:
   for A,n,kind in gen:
    if time.monotonic()-t>120:break
    try:z=trial(A,n,[list(range(n)),list(reversed(range(n)))]+([greedy(A,n)] if k=='E03' else []))
    except Budget as e:C['incomplete']+=1;f.write(json.dumps(dict(A=A,n=n,family=k,incomplete=str(e)))+'\n');continue
    z.update(family=k,kind=kind);s=json.dumps(z,sort_keys=True,separators=(',',':'))+'\n';f.write(s);h.update(s.encode());C.update(matrices=1,assignments=z['assignments'],rational_candidates=z['rational_candidates'],cover_calls=z['cover_calls'],sat=int(z['count']>0),inconsistent=int(not z['consistent']),dp_runs=len(z['dp']));H[z['count']]+=1;K[kind]+=1;S[kind]+=int(z['count']>0)
    if k=='E03':seeds.append((A,n,z['count'],kind))
  return dict(counts=C,hist=H,kinds=K,sat_by_kind=S,digest=h.hexdigest(),complete=C['matrices']==target and not C['incomplete'])
 fam('E01',lambda t:census(t,exhaustive([(m,n) for m in range(4) for n in range(5)],2),'E01',5058));fam('E02',lambda t:census(t,exhaustive([(m,n) for m in (1,2) for n in range(1,5)]+[(3,n) for n in range(1,4)],3),'E02',26985));fam('E03',lambda t:census(t,seeded(),'E03',216))
 def e04(t):
  a={};checks=0
  for name,A in T.items():
   W,R=subset(A,9);opts=[opt(9,W),opt(9,R),opt(9,R,True)];mins=[10**9]*3;num=[0]*3
   for o in I.permutations(range(9)):
    if checks%16384==0 and time.monotonic()-t>120:raise Budget('family')
    s=score(o,W,R);checks+=1
    for i,v in enumerate(s):
     if v<mins[i]:mins[i]=v;num[i]=1
     elif v==mins[i]:num[i]+=1
   req(mins==[z[0] for z in opts],'order optimality');b=brute(A,9)[0];z=rational(A,9);req(b==z[0]==cover(A,9)[0]==dp(A,9,active=False)['count'],'twins');orders={'natural':tuple(range(9)),'reverse':tuple(reversed(range(9))),'greedy':greedy(A,9),**{f'optimal_{i}':o for i,(_,o) in enumerate(opts)}};rows={}
   for k,o in list(orders.items())+[(f'random_{i}',rng.sample(range(9),9)) for i in range(100)]:
    r=dp(A,9,o);s=score(o,W,R);req(r['count']==b and (not b or valid(A,r['witness'])) and s==(r['width'],r['peak'],r['attempts']),'order score');rows[k]=dict(order=[j+1 for j in o],scores=s,sizes=r['sizes'])
   a[name]=dict(count=b,rank=z[2],nullity=z[3],rational_candidates=z[4],minima=mins,optimal_order_counts=num,orders=rows)
  return dict(instances=a,permutation_scores=checks)
 fam('E04',e04)
 def e05(t):
  rows=[]
  for r in (4,8,12,16,24,32):
   A=tuple(tuple(int(j//2==i) for j in range(2*r)) for i in range(r));a=dp(A,2*r);req(a['count']==2**r and a['peak']==2,'pair');b={'status':'ANALYTICAL_ONLY','peak':2**r}
   if r<=12:b=dp(A,2*r,list(range(0,2*r,2))+list(range(1,2*r,2)));req(b['count']==2**r and b['peak']==2**r,'separated')
   rows.append(dict(r=r,interleaved=a,separated=b))
  A=((1,1,0,0,0),(0,0,1,1,0));req(brute(A,5)[0]==cover(A,5)[0]==8,'component');A=((1,1,0,0),(1,0,1,1));terms=[sum(z+a==1 for a in (0,1))*sum(z+b+c==1 for b,c in I.product((0,1),repeat=2)) for z in (0,1)];req(sum(terms)==brute(A,4)[0],'separator');return dict(pairs=rows,component_count=8,separator_terms=terms)
 fam('E05',e05)
 def e06(t):
  a={};pairs=0
  for name,A in T.items():
   S=supp(A);r=dp(A,9,detail=True);B={():1};mass=[r['count']]
   for k in reversed(range(9)):
    B={q:sum(B.get(r['edges'][k].get((q,b)),0) for b in (0,1)) for q in r['layers'][k]};mass.append(sum(c*B[q] for q,(c,_) in r['layers'][k].items()))
   req(all(x==r['count'] for x in mass),'mass');cuts=[]
   for k in range(10):
    p=set(range(k));active=[i for i,s in enumerate(S) if s&p and s-p];closed=[i for i,s in enumerate(S) if s<=p];data=[];h=Counter()
    for x in I.product((0,1),repeat=k):
     v=[sum(a*b for a,b in zip(row[:k],x)) for row in A];live=max(v,default=0)<=1 and all(v[i]==1 for i in closed);q=tuple(v[i] for i in active) if live else None;L=frozenset(y for y in I.product((0,1),repeat=9-k) if valid(A,x+y));req(live or not L,'dead');data.append((q,L))
     if live:h[q]+=1
    req(h==Counter({q:c for q,(c,_) in r['layers'][k].items()}),'prefix weights');alias=0
    for (q,L),(qq,LL) in I.combinations(data,2):
     pairs+=1
     if q==qq:req(L==LL,'language')
     if q!=qq and L and LL:req(not L&LL,'disjoint')
     if len(L)==len(LL) and L!=LL:alias+=1
    cuts.append(dict(k=k,prefixes=len(data),live=sum(h.values()),states=len(h),extendable=sum(bool(L) for q,L in data),count_alias_pairs=alias))
   a[name]=dict(cuts=cuts,mass=mass[::-1])
  req(valid(((1,1),),(0,1)) and valid(((1,1),),(1,0)) and not valid(((1,1),),(0,0)),'count alias');return dict(instances=a,prefix_pairs=pairs,alias_fixture=[[1],[0]])
 fam('E06',e06)
 fam('E07',lambda t:dict(comparisons=sum(out['families'][k]['counts']['matrices'] for k in ('E01','E02','E03'))+4,nonboolean=rational(((2,),),1),empty=rational((),0)))
 def e08(t):
  A=T['PST-U'];cores=[];found=[];hist={};queries=0
  for k in range(1,7):
   hist[k]=0
   for ix in I.combinations(range(9),k):
    queries+=1
    if not brute(tuple(A[i] for i in ix),9)[0]:found.append(tuple(i+1 for i in ix));hist[k]+=1
  req(found==[(2,3,4,6,7,8)],'core')
  for A,n,c,kind in seeds:
   if c:continue
   ix=list(range(len(A)));q=0
   for i in tuple(ix):
    sub=[j for j in ix if j!=i];q+=1
    if not cover(tuple(A[j] for j in sub),n)[0]:ix=sub
   req(not brute(tuple(A[j] for j in ix),n)[0],'unsat core');q+=1;w={}
   for i in ix:
    sub=tuple(A[j] for j in ix if j!=i);c,x,_=brute(sub,n);q+=1;req(c and valid(sub,x),'minimality');w[i]=x
   req(q<=64,'core cap');cores.append(dict(A=A,n=n,kind=kind,core=ix,removal_witnesses=w,queries=q))
  return dict(subsets=queries,hist=hist,minimum=found,seeded_cores=cores)
 fam('E08',e08)
 def e09(t):
  bad=[(((-1,1),),2,None),(((True,),),1,None),(((1.0,),),1,None),(((float('nan'),),),1,None),((('1',),),1,None),(((1,),()),1,None),((),-1,None),((),True,None),(((1,1),),2,[0,0]),(((1,1),),2,[0]),(((1,1),),2,[False,1])];rejected=0
  for A,n,o in bad:
   try:dp(A,n,o)
   except ValueError:rejected+=1
   else:raise AssertionError('bad schema')
  edge=[(((0,),),1,0),((),3,8),((),0,1),(((),),0,0),(((2,0),),2,0),(((1,0),),2,2)]
  for A,n,c in edge:req(trial(A,n,[range(n)])['count']==c,'edge')
  muts=[]
  for mut,A,n in [('overflow',((1,1,1),),3),('close',((1,),),1),('overwrite',(),2)]:
   a=dp(A,n);b=dp(A,n,mut=mut);req(a['count']!=b['count'] or a['sizes']!=b['sizes'],'mutant');muts.append(dict(mut=mut,correct=a['count'],wrong=b['count'],attempts=[a['attempts'],b['attempts']]))
  try:dp(((1,1),),2,cap=1)
  except Budget:budget='INCONCLUSIVE'
  else:raise AssertionError('budget')
  return dict(invalid_rejected=rejected,edges=len(edge),mutants=muts,budget=budget,spectral='counts E04; inherited T1 certificates',domain='deferred supplemental check',eligibility='deferred supplemental check')
 fam('E09',e09)
 def e10(t):
  a={}
  for name,A in T.items():
   rows={}
   for k,fn in {'brute':lambda:brute(A,9),'cover':lambda:cover(A,9),'full':lambda:dp(A,9,active=False),'active':lambda:dp(A,9),'rational':lambda:rational(A,9)}.items():
    times=[]
    for _ in range(7):s=time.perf_counter_ns();v=fn();times.append(time.perf_counter_ns()-s)
    tracemalloc.start();fn();_,peak=tracemalloc.get_traced_memory();tracemalloc.stop();rows[k]=dict(median_ns=sorted(times)[3],samples_ns=times,python_peak_bytes=peak,count=v['count'] if isinstance(v,dict) else v[0],operations=v['attempts'] if isinstance(v,dict) else v[4] if k=='rational' else v[2],peak_states=v['peak'] if isinstance(v,dict) else None)
   a[name]=rows
  return dict(instances=a,notes='7 sequential timing samples, separate tracemalloc, not end-to-end benchmark')
 fam('E10',e10);out['raw_sha256']=hashlib.sha256(raw.read_bytes()).hexdigest();out['script_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest();save()
if __name__=='__main__':main()
