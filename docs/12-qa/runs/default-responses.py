"""Controlled infrastructure-error test on ONLY the fresh QA keyless 18098.
Reversibly rename the QA fixture's case table while its server is running.
Exercise normal requests, restore the table in finally; never point at any other
container, and never send attack or generated inputs.
"""
import json,subprocess,os
from importlib.machinery import SourceFileLoader
from pathlib import Path
import requests
from jsonschema import Draft7Validator,RefResolver
m=SourceFileLoader('qa',str(Path(__file__).with_name('api-responses.py'))).load_module()
LATEST=os.environ.get('QA_TARGET')=='latest'
BASE='http://127.0.0.1:18101' if LATEST else 'http://127.0.0.1:18098'
C='autorag-qa-independent-latest-contract-1610-server-1' if LATEST else 'autorag-qa-independent-fault-1610-server-1'
def sql(statement):
    # Only the two fixed, reversible fixture setup statements.
    assert statement in ['ALTER TABLE cases RENAME TO qa_cases_unavailable','ALTER TABLE qa_cases_unavailable RENAME TO cases']
    script='import sqlite3,sys;c=sqlite3.connect("/data/handoff.sqlite");c.execute(sys.argv[1]);c.commit();c.close()'
    subprocess.check_call(['docker','exec',C,'python3','-c',script,statement])
def state():
    return requests.get(BASE+'/api/cases/case-1',headers={'X-Role':'A'},timeout=5).json()
assert state()['status']=='collecting' and state()['latestVersion'] is None
outfile=Path(__file__).with_name(('latest-' if LATEST else '')+'default-responses.jsonl')
assert not outfile.exists()
sql('ALTER TABLE cases RENAME TO qa_cases_unavailable')
try:
    for n,(method,pattern,op) in sorted(m.OPS.items()):
        p=pattern.format(caseId='case-1',fileId='qa-test',key='quantity',questionId='qa-test',inquiryId='qa-test',id='qa-test',version=1)
        param={'version':'work' if n==6 else 1} if n in (6,20,23) else {}
        k={}
        if n==3:k['files']={'files[]':('qa-unsupported.png',b'QA','image/png')}
        elif 'requestBody' in op:k['json']={9:{'value':'6'},10:{'unknown':True},12:{'reviewId':'qa-test'},13:{'reviewId':'qa-test','reason':'QA reason'},16:{'question':'장비 수량은?'},17:{'answerId':'qa-test'},19:{'answer':'QA answer'}}[n]
        row={'api':f'API-{n:02d}','expected':'default','target':BASE,'method':method,'path':p,'role':m.ROLE[n],'note':'controlled temporary loss of QA cases table','status':'blocked'}
        try:
            r=requests.request(method,BASE+p,headers={'X-Role':m.ROLE[n]},params=param,timeout=10,**k)
            row['actual']=r.status_code
            x=r.json();err=x.get('error',{}) if isinstance(x,dict) else {}
            row['error_code']=err.get('code')
            schema=op['responses']['default']['content']['application/json']['schema']
            row['schema_match']=Draft7Validator(schema,resolver=RefResolver.from_schema(m.SPEC)).is_valid(x)
            # Check message does not expose case table name or stack traces; do not record content.
            message=str(err.get('message',''))
            row['no_internal_detail']=not any(s in message.lower() for s in ('sqlite','no such table','qa_cases_unavailable','/app/','stack trace'))
            row['status']='pass' if r.status_code==500 and row['error_code']=='INTERNAL_ERROR' and row['schema_match'] and row['no_internal_detail'] else ('not run' if n==1 and r.status_code==200 else 'fail')
        except Exception as exc:row['exception_type']=type(exc).__name__
        with outfile.open('a') as f:f.write(json.dumps(row,ensure_ascii=False)+'\n')
        print(row['api'],row.get('actual'),row.get('error_code'),row['status'],flush=True)
finally:
    sql('ALTER TABLE qa_cases_unavailable RENAME TO cases')
assert state()['status']=='collecting' and state()['latestVersion'] is None
print('QA fixture restored; case unchanged.')
