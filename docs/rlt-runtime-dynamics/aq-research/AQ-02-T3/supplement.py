import json,itertools as I,math,hashlib,time
from pathlib import Path
from experiment import T,brute,dp,cover,rational,valid,req,Budget,greedy
P=Path(__file__).parent
# Independent integer rank by row combinations and gcd normalization, no Fraction/RREF.
def rank(A,n):
 M=[list(r) for r in A];k=0
 for j in range(n):
  i=next((i for i in range(k,len(M)) if M[i][j]),None)
  if i is None:continue
  M[k],M[i]=M[i],M[k];a=M[k][j]
  for i in range(k+1,len(M)):
   b=M[i][j]
   if b:
    v=[a*x-b*y for x,y in zip(M[i],M[k])];g=math.gcd(*v) or 1;M[i]=[x//g for x in v]
  k+=1
 return k
# Distinct schema validation from candidate DP, serving as input boundary for other solvers.
def typed(A,n,o):
 if type(n) is not int or n<0 or type(A) not in (tuple,list):raise ValueError('dimensions')
 for r in A:
  if type(r) not in (tuple,list) or len(r)!=n:raise ValueError('row')
  for a in r:
   if type(a) is not int or a<0:raise ValueError('coefficient')
 if len(o)!=n or any(type(j) is not int or not 0<=j<n for j in o) or len(set(o))!=n:raise ValueError('ordering')
 return True
c=0;inconsistent=0;family={};t=time.monotonic()
for line in (P/'cases.jsonl').open():
 z=json.loads(line);A=z['A'];n=z['n'];typed(A,n,list(range(n)));r=rank(A,n);rr=rank([row+[1] for row in A],n+1);req(r==z['rank'] and (r==rr)==z['consistent'],'independent rank/consistency');c+=1;inconsistent+=r!=rr
 f=family.setdefault(z['family'],{'rank_checks':0,'rational_candidates':0,'brute_assignments':0,'count_bit_max':0,'dp_attempts':0});f['rank_checks']+=1;f['rational_candidates']+=z['rational_candidates'];f['brute_assignments']+=z['assignments'];f['count_bit_max']=max(f['count_bit_max'],z['count'].bit_length());f['dp_attempts']+=sum(x['attempts'] for x in z['dp'])
for A in T.values():z=rational(A,9);req(rank(A,9)==z[2] and rank([list(r)+[1] for r in A],10)==z[2],'twin rank');c+=1
# Both fixed-domain and RHS transformation controls are actual count differences.
# A=[0,1], right shear [[1,0],[1,1]], A'= [1,1]; same count but witness mapping fails.
# Stronger count collision: A=[1,1], R=[[1,1],[0,1]], A'=[1,2].
old=brute(((1,1),),2);new=brute(((1,2),),2);req(old[0]==2 and new[0]==1,'shear count');req(brute(((1,),),1)[0]==1 and brute(((2,),),1)[0]==0,'rhs change')
# A signed system permits cancellation; outside nonnegative frontier contract.
req(valid(((2,-1),),(1,1)),'signed cancellation')
try:dp(((2,-1),),2)
except ValueError:pass
else:raise AssertionError('signed accepted')
# Same numerical coverage, distinct frozen authorization labels. Solver alone admits both.
A=((1,1),);ws=[x for x in I.product((0,1),repeat=2) if valid(A,x)];eligible=(True,False);accepted=[x for x in ws if all(not b or e for b,e in zip(x,eligible))];req(len(ws)==2 and accepted==[(1,0)],'eligibility');
# Explicit budget control for coordinate solver.
try:rational((),17)
except Budget:budget='INCONCLUSIVE'
else:raise AssertionError('coordinate cap')
# Strong malformed schema controls on independent boundary.
invalid=[((),True,[]),(((True,),),1,[0]),(((1.0,),),1,[0]),(((float('nan'),),),1,[0]),((('1',),),1,[0]),(((-1,),),1,[0]),(((1,),()),1,[0]),((),-1,[]),(((1,1),),2,[0,0]),(((1,1),),2,[0]),(((1,1),),2,[False,1]),(None,1,[0]),((None,),1,[0])]
for A,n,o in invalid:
 try:typed(A,n,o)
 except ValueError:continue
 raise AssertionError('bad schema accepted')
# Verify source greedy orders and exact independent matrix signature counts using Gram characteristic polynomial.
def matmul(A,B):return [[sum(a*b for a,b in zip(r,col)) for col in zip(*B)] for r in A]
def cp(A):
 B=matmul(A,list(zip(*A)));n=len(B);M=[[int(i==j) for j in range(n)] for i in range(n)];out=[1]
 for k in range(1,n+1):
  M=matmul(B,M);tr=sum(M[i][i] for i in range(n));req(tr%k==0,'charpoly');v=-tr//k;out.append(v)
  for i in range(n):M[i][i]+=v
 return out
spec={k:cp(A) for k,A in T.items()};req(spec['PST-U']==spec['PST-S'] and spec['HNC-U']==spec['HNC-M'] and spec['PST-U']!=spec['HNC-U'],'spectral')
expected={'PST-U':[1,8,9,2,7,3,4,5,6],'PST-S':[1,3,7,8,2,9,5,4,6],'HNC-U':[1,3,5,6,9,2,7,4,8],'HNC-M':[1,2,5,9,3,7,4,6,8]};actual={k:[j+1 for j in greedy(A,9)] for k,A in T.items()};req(actual==expected,'source order')
# Source optional 2000 permutation trials, independent row/column maps. Count and witnesses.
import random
rng=random.Random(20261201);perms=0
for _ in range(500):
 for name,A in T.items():
  col=list(range(9));row=list(range(9));rng.shuffle(col);rng.shuffle(row);B=tuple(tuple(A[i][j] for j in col) for i in row);z=dp(B,9,greedy(B,9));req(z['count']=={'PST-U':0,'PST-S':1,'HNC-U':0,'HNC-M':3}[name],'permutation');
  if z['count']:
   x=[0]*9
   for i,j in enumerate(col):x[j]=z['witness'][i]
   req(valid(A,x),'mapped witness')
  perms+=1
out=dict(status='PASS',independent_rank_checks=c,inconsistent_census=inconsistent,family=family,invalid_independent_boundary=len(invalid),shear_counts=[old[0],new[0]],rhs_fixed_counts=[1,0],signed_cancellation_witness=[1,1],coverage_witnesses=ws,eligible_witnesses=accepted,coordinate_budget=budget,gram_coefficients=spec,source_greedy=actual,permutations=perms,elapsed_seconds=time.monotonic()-t)
(P/'supplement_results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out))
