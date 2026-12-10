"""Independent, bounded functional QA, only QA's disposable localhost.
No generated payloads, no credential recording. Status/schema checks + case state comparison.
"""
import json, re, sys, time, os, subprocess
from pathlib import Path
import requests
from jsonschema import Draft7Validator, RefResolver

ROOT = Path(__file__).resolve().parents[3]
SPEC = json.loads((ROOT/'docs/06-api/openapi.json').read_text())
BASE = os.environ.get('QA_BASE','http://127.0.0.1:18090')
assert BASE in {f'http://127.0.0.1:{i}' for i in range(18090,18110)}
OUT = Path(__file__).with_name(os.environ.get('QA_LOG','api-responses.jsonl'))
OPS = {int(o['operationId'][3:]): (m,p,o) for p,methods in SPEC['paths'].items() for m,o in methods.items()}
ROLE = {1:'A',2:'A',3:'A',4:'A',5:'A',6:'A',7:'A',8:'A',9:'A',10:'A',11:'A',12:'C',13:'C',14:'C',15:'C',16:'B',17:'B',18:'C',19:'C',20:'C',21:'B',22:'B',23:'C',24:'C',25:'C',26:'A',27:'C'}
DENIED = {3:'B',4:'B',5:'B',6:'B',7:'B',8:'B',9:'B',10:'B',11:'B',12:'A',13:'A',16:'A',17:'A',18:'A',19:'A',20:'A',21:'A',22:'A',23:'A',24:'A',25:'A',26:'B',27:'A'}
NOT_APPROVED = [6,14,15,16,18,20,21,23]
def state(base=BASE):
    r=requests.get(base+'/api/cases/case-1',headers={'X-Role':'A'},timeout=10)
    return r.json() if r.ok else None
def db_fingerprint(base):
    if os.environ.get('QA_VERIFY_DATA')!='1':return None
    names={18100:'autorag-qa-independent-latest-1610-server-1',18101:'autorag-qa-independent-latest-contract-1610-server-1',18102:'autorag-qa-independent-latest-review-1610-server-1',18103:'autorag-qa-independent-latest-regen-1610-server-1',18104:'autorag-qa-independent-latest-file-1610-server-1',18105:'autorag-qa-independent-latest-retry-1610-server-1',18106:'autorag-qa-independent-latest-inquiry-1610-server-1',18107:'autorag-qa-independent-latest-stale-1610-server-1'}
    name=names.get(int(base.rsplit(':',1)[1]))
    if not name:return None
    command="import sqlite3,hashlib,json;db=sqlite3.connect('file:/data/handoff.sqlite?mode=ro',uri=True);db.execute('BEGIN'); h=hashlib.sha256();ts=['cases','files','knowledge_items','drafts','reviews','questions','versions','answers','inquiries','notifications','audit_logs','rag_indexes','packages','ai_calls']; [h.update(json.dumps(sorted([list(r) for r in db.execute('SELECT * FROM '+t)],key=str),ensure_ascii=False).encode()) for t in ts];print(h.hexdigest());db.close()"
    return subprocess.check_output(['docker','exec',name,'python3','-c',command],text=True,timeout=8).strip()
def check(n,expected, *, role='default', missing_case=False, ids=None, query=None, body=None, note='', code=None, base=BASE):
    assert base in {f'http://127.0.0.1:{i}' for i in range(18090,18110)}
    m,p,o=OPS[n]
    values={'caseId':'qa-missing' if missing_case else 'case-1','fileId':'qa-missing','key':'quantity','questionId':'qa-missing','inquiryId':'qa-missing','id':'qa-missing','version':1}
    values.update(ids or {})
    path=p.format(**values)
    if role=='default':role=ROLE[n]
    headers={'X-Role':role} if role else {}
    params=query if query is not None else ({'version':'work' if n==6 else 1} if n in (6,20,23) else {})
    kwargs={}
    if n==3:kwargs['files']={'files[]':('qa-unsupported.png',b'QA format check','image/png')}
    elif body is not None:kwargs['json']=body
    elif 'requestBody' in o:kwargs['json']={9:{'value':'6'},10:{'unknown':True},12:{'reviewId':'qa-missing'},13:{'reviewId':'qa-missing','reason':'QA reason'},16:{'question':'장비 수량은?'},17:{'answerId':'qa-missing'},19:{'answer':'QA test answer'}}.get(n,{})
    before=state(base)
    before_db=db_fingerprint(base) if int(expected)>=400 else None
    start=time.monotonic()
    row={'target':base,'api':f'API-{n:02d}','expected':str(expected),'method':m,'path':path,'role':role,'query':params,'note':note,'status':'blocked'}
    try:
        r=requests.request(m,base+path,headers=headers,params=params,timeout=100,**kwargs)
        row.update(actual=r.status_code,elapsed_ms=round((time.monotonic()-start)*1000))
        contract=o['responses'].get(str(expected),{}).get('content',{})
        typ=r.headers.get('content-type','').split(';')[0]
        row['content_type']=typ
        problems=[]
        if r.status_code!=int(expected):problems.append('status mismatch')
        if typ not in contract:problems.append('content type mismatch')
        if typ=='application/json':
            obj=r.json()
            row['error_code']=obj.get('error',{}).get('code') if isinstance(obj,dict) else None
            if code and row['error_code']!=code:problems.append('error code mismatch')
            elif int(expected)>=400 and not code:
                allowed={v.get('value',{}).get('error',{}).get('code') for v in contract.get(typ,{}).get('examples',{}).values()}
                if allowed and row['error_code'] not in allowed:problems.append('error code not in contract examples')
            spec_schema=contract.get(typ,{}).get('schema')
            if spec_schema:
                # Do not log instance content or error message payload.
                errs=list(Draft7Validator(spec_schema,resolver=RefResolver.from_schema(SPEC)).iter_errors(obj))
                if errs:problems.extend('schema:'+str(e.validator)+' at '+'.'.join(map(str,e.absolute_path)) for e in errs[:5])
            if isinstance(obj,dict):row['body_keys']=sorted(obj)
        if int(expected)>=400:
            row['case_unchanged']=before==state(base)
            if not row['case_unchanged']:problems.append('case state changed (background process may be running)')
            if before_db is not None:
                row['db_unchanged']=before_db==db_fingerprint(base)
                if not row['db_unchanged']:problems.append('QA DB state changed')
        row['problems']=problems
        row['status']='fail' if problems else 'pass'
    except Exception as e:row['exception_type']=type(e).__name__
    with OUT.open('a') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    print(row['api'],expected,row.get('actual'),row.get('error_code'),row['status'],flush=True)

if __name__=='__main__':
    phase=sys.argv[1]
    if phase=='pre':
        for n in sorted(OPS):
            check(n,400,role=None,code='BAD_REQUEST',note='required header omitted')
            if n!=1:check(n,404,missing_case=True,code='NOT_FOUND',note='nonexistent test case')
            if n in DENIED and n!=6:check(n,403,role=DENIED[n],code='FORBIDDEN_ROLE',note='ordinary disallowed role per contract')
        for n in NOT_APPROVED:check(n,403,role='B',query={'version':1} if n in [6,20,23] else {},code='NOT_APPROVED',note='before approval')
        for n in (1,2,4,6,15,18,24):check(n,200,note='initial read')
        for n in (12,13):check(n,409,note='before draft/pending')
        check(8,404,code='NOT_FOUND',note='draft not created')
        check(3,200,note='unsupported format rejected, no accepted file')
    elif phase=='post':
        for n in (1,2,4,6,8,14,15,18,20,21,23,24):check(n,200,role='C' if n==6 else 'default',query={'version':1} if n in [6,20,23] else None,note='approved read')
        for n in (3,5,7,9,10,11,12,13,25,27):check(n,409,note='after approval, invalid state')

    elif phase=='keyless':
        for n in (5,7,16,17,25,26,27):
            check(n,503,base='http://127.0.0.1:18091',code='AI_UNAVAILABLE',note='controlled missing key; other preconditions may block')
