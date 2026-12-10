"""Schemathesis contract check for all 27 operations using authored functional cases.
Only isolated keyless QA localhost; no generative or offensive probing.
"""
import json,os
from pathlib import Path
from importlib.machinery import SourceFileLoader
import schemathesis
from schemathesis.checks import status_code_conformance,content_type_conformance,response_schema_conformance
m=SourceFileLoader('qa',str(Path(__file__).with_name('api-responses.py'))).load_module()
schema=schemathesis.openapi.from_path(str(m.ROOT/'docs/06-api/openapi.json'))
LATEST=os.environ.get('QA_TARGET')=='latest'
base='http://127.0.0.1:18101' if LATEST else 'http://127.0.0.1:18098'
result=[]
for n,(method,path,op) in sorted(m.OPS.items()):
    params={'caseId':'case-1','fileId':'qa-test','key':'quantity','questionId':'qa-test','inquiryId':'qa-test','id':'qa-test','version':1}
    path_params={k:v for k,v in params.items() if '{'+k+'}' in path}
    query={'version':'work' if n==6 else '1'} if n in (6,20,23) else {}
    args={'headers':{'X-Role':m.ROLE[n]},'path_parameters':path_params,'query':query}
    if n==3:args.update(body={'files[]':[b'QA unsupported format']},media_type='multipart/form-data')
    elif 'requestBody' in op:args.update(body={9:{'value':'6'},10:{'unknown':True},12:{'reviewId':'qa-test'},13:{'reviewId':'qa-test','reason':'QA reason'},16:{'question':'장비 수량은?'},17:{'answerId':'qa-test'},19:{'answer':'QA answer'}}[n],media_type='application/json')
    row={'api':f'API-{n:02d}','method':method,'path':path,'role':m.ROLE[n],'status':'blocked'}
    try:
        case=schema[path][method].Case(**args)
        response=case.call(base_url=base,timeout=15)
        row['actual']=response.status_code
        case.validate_response(response,checks=[status_code_conformance,content_type_conformance,response_schema_conformance])
        row['status']='pass'
    except BaseException as e:
        # No request/response body content printed, only the check type.
        if isinstance(e,(KeyboardInterrupt,SystemExit)):raise
        row['status']='fail'
        row['exception_type']=type(e).__name__
    print(row['api'],row.get('actual'),row['status'],flush=True)
    result.append(row)
Path(__file__).with_name(('latest-' if LATEST else '')+'schemathesis-explicit.json').write_text(json.dumps({'version':schemathesis.__version__,'target':base,'checks':['status_code_conformance','content_type_conformance','response_schema_conformance'],'rows':result},indent=2))
print('operations',sum(r['status']=='pass' for r in result),'/',len(result))
