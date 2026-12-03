"""Additional contract-binding and adversarial fixtures. Not production receipt code."""
import json, hashlib, itertools as it
from pathlib import Path
from experiment import minimize,check,bfs,trace,digest,require
p=Path(__file__).parent
# A single observable output with two distinct witnesses. Add explicit witness identity to contract.
F=((0,),(1,)); G=(('result',),('result',)); H=((('result','witness-a'),),(('result','witness-b'),))
q0,_=minimize(F,G); q1,_=minimize(F,H)
require(q0==(0,0) and q1==(0,1),'witness scope')
require(check(F,H,q0)[0]=='observation','witness lost')
# A fixture-only receipt binds complete versioned table and projection, not a signed attestation.
def issue(contract,projection):
    require(check(contract['F'],contract['G'],projection) is None,'invalid claim')
    return {'contract_sha256':digest(contract),'projection_sha256':digest(projection)}
def verify(contract,projection,receipt):
    if digest(contract)!=receipt['contract_sha256'] or digest(projection)!=receipt['projection_sha256']: return 'STALE_OR_CHANGED'
    try: return 'EXACT_SCOPED' if check(contract['F'],contract['G'],projection) is None else 'INVALID'
    except (ValueError,TypeError): return 'BLOCKED'
contract={'version':1,'U':['read'],'F':F,'G':G}; receipt=issue(contract,q0)
cases={'original':verify(contract,q0,receipt),'version_changed':verify(dict(contract,version=2),q0,receipt),'observation_changed':verify(dict(contract,G=H),q0,receipt),'input_changed':verify(dict(contract,U=['inspect']),q0,receipt),'projection_changed':verify(contract,q1,receipt)}
require(cases=={'original':'EXACT_SCOPED','version_changed':'STALE_OR_CHANGED','observation_changed':'STALE_OR_CHANGED','input_changed':'STALE_OR_CHANGED','projection_changed':'STALE_OR_CHANGED'},'receipt binding')
# A forged self-consistent digest is not evidence of validity.
forged={'contract_sha256':digest(dict(contract,G=H)),'projection_sha256':digest(q0)}
require(verify(dict(contract,G=H),q0,forged)=='INVALID','digest only')
# Denied action changes a protected audit counter even though authorization remains denied.
S=list(it.product(range(2),range(2))); ix={s:i for i,s in enumerate(S)}
F=tuple((ix[(g,c if g else 1-c)],ix[(1,c)],i) for i,(g,c) in enumerate(S)); G=tuple(('ALLOW' if g else 'DENY','GRANT',c) for g,c in S)
require(check(F,G,(0,0,1,1))[0]=='observation','audit distinction')
require(trace(F,G,0,(0,2))==('DENY',1),'denied event effect')
result={'status':'PASS','witness_output_only_classes':len(set(q0)),'witness_identity_classes':len(set(q1)),'receipt_cases':cases,'forged_digest_claim':'INVALID','denial_trace':['DENY',1]}
(p/'supplement_results.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result))
