"""Controlled dependency outage tests for remaining HTTP default branches.
Uses only the fresh keyless QA project on 18098, restores tables after each test.
No generated/malicious input, no production state.
"""
import json,subprocess,sys,os
from importlib.machinery import SourceFileLoader
from pathlib import Path
import requests
from jsonschema import Draft7Validator,RefResolver
m=SourceFileLoader('qa',str(Path(__file__).with_name('api-responses.py'))).load_module()
LATEST=os.environ.get('QA_TARGET')=='latest'
BASE='http://127.0.0.1:18101' if LATEST else 'http://127.0.0.1:18098'
C='autorag-qa-independent-latest-contract-1610-server-1' if LATEST else 'autorag-qa-independent-fault-1610-server-1'
GROUPS={'files':[4,26],'knowledge_items':[6],'drafts':[7,8,9,11,12,13],'questions':[10],'versions':[15,25,27],'inquiries':[18,19],'audit_logs':[24]}
if '--api10' in sys.argv:GROUPS={'drafts':[10]}
def set_table(name,restore=False):
    assert name in GROUPS
    before,after=(f'qa_{name}_unavailable',name) if restore else (name,f'qa_{name}_unavailable')
    script='import sqlite3,sys;c=sqlite3.connect("/data/handoff.sqlite");c.execute("ALTER TABLE "+sys.argv[1]+" RENAME TO "+sys.argv[2]);c.commit();c.close()'
    subprocess.check_call(['docker','exec',C,'python3','-c',script,before,after])
def fire(n,table):
    method,pattern,op=m.OPS[n]
    p=pattern.format(caseId='case-1',fileId='qa-test',key='quantity',questionId='qa-test',inquiryId='qa-test',id='qa-test',version=1)
    params={'version':'work' if n==6 else 1} if n in (6,20,23) else {}
    kwargs={}
    if 'requestBody' in op:kwargs['json']={9:{'value':'6'},10:{'unknown':True},12:{'reviewId':'qa-test'},13:{'reviewId':'qa-test','reason':'QA reason'},19:{'answer':'QA answer'}}[n]
    result={'api':f'API-{n:02d}','expected':'default','target':BASE,'method':method,'path':p,'role':m.ROLE[n],'note':f'controlled QA dependency unavailable: {table}','status':'blocked'}
    try:
        r=requests.request(method,BASE+p,headers={'X-Role':m.ROLE[n]},params=params,timeout=10,**kwargs);result['actual']=r.status_code
        x=r.json();err=x.get('error',{}) if isinstance(x,dict) else {}
        result['error_code']=err.get('code')
        schema=op['responses']['default']['content']['application/json']['schema']
        result['schema_match']=Draft7Validator(schema,resolver=RefResolver.from_schema(m.SPEC)).is_valid(x)
        message=str(err.get('message',''))
        result['no_internal_detail']=not any(s in message.lower() for s in ('sqlite','no such table','_unavailable','/app/','stack trace'))
        result['status']='pass' if r.status_code==500 and result['error_code']=='INTERNAL_ERROR' and result['schema_match'] and result['no_internal_detail'] else 'not run' if r.status_code!=500 else 'fail'
    except Exception as e:result['exception_type']=type(e).__name__
    with Path(__file__).with_name(('latest-' if LATEST else '')+'default-followup.jsonl').open('a') as f:f.write(json.dumps(result,ensure_ascii=False)+'\n')
    print(result['api'],result.get('actual'),result.get('error_code'),result['status'],flush=True)
assert requests.get(BASE+'/api/cases/case-1',headers={'X-Role':'A'}).json()['status']=='collecting'
for table,ns in GROUPS.items():
    set_table(table)
    try:
        for n in ns:fire(n,table)
    finally:set_table(table,True)
assert requests.get(BASE+'/api/cases/case-1',headers={'X-Role':'A'}).json()['status']=='collecting'
print('QA fixture restored')
