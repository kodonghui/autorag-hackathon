"""Build complete trace matrix from the frozen CORTHEX input documents.
Run again after updating verdicts.json; IDs are deterministic in this revision.
"""
import json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
QA=ROOT/'docs/12-qa'
SRC=ROOT/'docs'
specfile=SRC/'04-functional-spec/spec.md'
openapi=json.loads((SRC/'06-api/openapi.json').read_text())
rows=[]; mapping={}
def split(l):return [x.strip() for x in re.split(r'(?<!\\)\|',l.strip())[1:-1]]
def ids(x,kind):return sorted(set(re.findall(kind+r'-\d+',x)))
def safe(x):return str(x).replace('|','\\|').replace('\n',' ')
def append(key,case,from_,how,steps,expected,gate='gate'):
    rows.append((key,case,from_,how,gate,steps,expected))
specs={}
for l in specfile.read_text().splitlines():
    if l.startswith('| SPEC-'):
        z=split(l); specs[z[0]]=z
def spec_links(kind,id):
    idx=2 if kind=='FL' else 3
    return [s for s,z in specs.items() if re.search(r'(?<![0-9])'+id+r'(?![0-9])',z[idx])]
api_codes={'API-'+o['operationId'][3:]:set(o['responses']) for methods in openapi['paths'].values() for o in methods.values()}
def trace(ss,other=()):
    terms=list(other)
    # Link exact response/state IDs, not just the operation or screen name.
    ac=next((x.rsplit('#',1)[1] for x in terms if x.startswith('API-') and '#' in x),None)
    sc=next((x.rsplit('#',1)[1] for x in terms if x.startswith('SCR-') and '#' in x),None)
    screen_state=sc or ({'400':'error','422':'error','403':'permission','404':'empty','409':'stale','503':'error','default':'error'}.get(ac,'normal'))
    codes={'normal':['200'],'loading':['200'],'empty':['200','404'],'error':['400','422','503','default'],'permission':['403','409'],'stale':['200','409']}.get(sc,['200'])
    for s in ss:
        z=specs[s];terms.extend([s]+ids(z[2],'FL')+ids(z[2],'REQ')+re.findall(r'POL-[A-Z]+-\d+',z[2]))
        terms.extend(scr+'#'+screen_state for scr in ids(z[3],'SCR'))
        if not ac:
            for api in ids(z[3],'API'):
                terms.extend(api+'#'+code for code in codes if code in api_codes.get(api,set()))
    return ', '.join(dict.fromkeys(terms))
# Six concrete demo gates
core=[
('수집→초안','FL-02','SPEC-01 SPEC-03 SPEC-04 SPEC-05 SPEC-19 SPEC-23','API-03#200 API-05#200 API-06#200 API-08#200 API-10#200 SCR-01#normal SCR-02#normal','A 파일 선택/업로드, 닫기, 가리기→색인→추출 완료, 초안에서 질문 답·모름·후보 확인','19 지원 파일 처리, 1 미지원 거절, 5→6 후보·날짜·출처·발주 번호, A 점검일/담당 답, 계약 모름, 이슈 없음, 성공 파일만 원본 삭제, alpha 실제 추적'),
('승인 경계','FL-03','SPEC-07 SPEC-08 SPEC-09','API-11#422 API-11#200 API-12#200 API-12#409 API-13#400 API-13#200 SCR-02#permission SCR-03#stale SCR-05#empty','빈 필수 거절, 반려 사유 검증/재요청, 승인, 중복·낡은 검토 처리, B 승인 전·후 확인','422 MISSING_ITEMS+items, 400 BAD_REQUEST, 403 NOT_APPROVED, A 잠금, v1 하나, 중복 200 같은 v1, 낡은 409'),
('정상 질문','FL-04','SPEC-10 SPEC-26 SPEC-28','API-16#200 SCR-06#normal','B 수량 질문, 답·근거 열고 실제 trace/사용량 확인','6, 가린 근거·파일·날짜·v1, 실제 Agent와 Qwen 호출/시간/사용량, LangSmith off'),
('업무 외·모름·실패','FL-04','SPEC-10 SPEC-14 SPEC-25 SPEC-29','API-16#200 SCR-06#error SCR-06#normal','범위 밖 질문, 근거 없는 질문, QA relay 장애 중 질문 및 다시 하기','out_of_scope, Agent 미호출; unknown에만 문의; failed와 reason, 다시 하기; 도구 3회 이내'),
('문의→답변→새 버전','FL-05','SPEC-11 SPEC-12 SPEC-15 SPEC-27 SPEC-30','API-17#200 API-18#200 API-19#200 API-21#200 API-22#200 SCR-04#normal SCR-05#stale SCR-06#stale','B 모름 문의, C 답변 완료 두 번, B v1→v2 갱신/동일 질문','문의/v2 각각 1건, 알림 1개, building v1만, ready 후 v2 C 근거, v1 보존'),
('패키지·MD','FL-03 FL-04 FL-05','SPEC-13 SPEC-17','API-20#200 API-20#409 API-23#200 API-25#200 SCR-05#normal SCR-07#error','v1/v2 zip, md 저장/비교, 실패/재시도','7개 파일, CRC, 문서 바이트 일치, 가린 자료, 실패와 재시도 승인 유지, 별도 버전')]
for i,(title,fl,ss,ts,steps,expected) in enumerate(core,1):
    append('CORE-'+str(i),title,trace(ss.split(),fl.split()+ts.split()+['SPEC-16']),'api, agent',steps,expected)
for s,z in specs.items():
    append(s,z[1],trace([s],ids(z[3],'SCR')+ids(z[3],'API')),'api, agent',z[4],z[-1])
# Each flow diagram arrow (node IDs exactly as declared).
flowfile=SRC/'03-user-flow/flows.md'
cur=None;nodes={}
for l in flowfile.read_text().splitlines():
    h=re.match(r'## (FL-\d+)',l)
    if h:cur=h.group(1);nodes={}
    a=re.match(r'\s*(\w+)(.*?)\s+([efghk]\d+)@(?:-->|==>)(?:\|([^|]+)\|)?\s*(\w+)(.*)$',l)
    if a and cur:
        src,sl,edge,branch,dst,dl=a.groups()
        for id,label in [(src,sl),(dst,dl)]:
            if '"' in label:nodes[id]=re.findall(r'"([^"]+)"',label)[0].replace('<br/>',' · ')
        name=f'{src}({nodes.get(src,src)}) → {dst}({nodes.get(dst,dst)})'+(f' [{branch}]' if branch else '')
        ss=spec_links('FL',cur)
        append(f'{cur}#{edge}',name,trace(ss,[cur]),'agent, api',f'해당 {edge} 전이 선택·화면 동작·상태 조회',f'{nodes.get(dst,dst)}; {branch or "정상 전이"} 및 서버 계약 일치')
    if l.startswith('| FL-01-E'):
        z=split(l)
        append(z[0],z[1],trace(spec_links('FL',z[3][:5]),[z[0],z[3],z[4],z[5]]),'agent, api',z[1],z[2])
# Exact API response inventory as in OpenAPI. No unreachable status claimed.
for n,m,path,o in sorted((int(o['operationId'][3:]),m,p,o) for p,ms in openapi['paths'].items() for m,o in ms.items()):
    id=f'API-{n:02d}'
    ss=spec_links('API',id)
    for code,r in o['responses'].items():
        ref=id+'#'+code
        content=r.get('content',{}); examples=content.get('application/json',{}).get('examples',{})
        errcodes=sorted(set(v.get('value',{}).get('error',{}).get('code','') for v in examples.values() if isinstance(v.get('value'),dict) and 'error' in v['value']))
        if code=='200':steps='허용 역할·정상 입력·필요한 상태에서 실행'; exp='200; '+', '.join(content)+' schema; 명세대로 상태/데이터 확인'
        elif code=='400':steps='역할 헤더 생략 또는 명세상 필수 필드 빈 값';exp='400 BAD_REQUEST 형식 및 저장 변화 없음'
        elif code=='403':steps='계약상 허용되지 않은 역할 또는 승인 전 B';exp='403 '+('/'.join(errcodes) or 'FORBIDDEN_ROLE')+' 형식 및 저장 변화 없음'
        elif code=='404':steps='존재하지 않는 QA 대상 ID';exp='404 NOT_FOUND 형식 및 저장 변화 없음'
        elif code=='409':steps='상태 전이 불가/잠김/미준비';exp='409 '+('/'.join(errcodes) or 'INVALID_STATE')+' 형식 및 저장 변화 없음'
        elif code=='422':steps='필수 항목 안 채운 초안의 승인 요청';exp='422 MISSING_ITEMS + items 및 draft 유지'
        elif code=='503':steps='키 없는 독립 dev 인스턴스, 시작 가능한 상태';exp='503 AI_UNAVAILABLE, 실행 시작 및 변경 없음'
        else:steps='안전한 제어 오류 주입 환경 확보 시';exp='계약 default INTERNAL_ERROR 오류 형식, 상태 보호'
        append(ref,f'{m.upper()} {path} → {code}',trace(ss,[ref]),'api, contract',steps,exp)
for n in range(1,8):
    scr=f'SCR-{n:02d}'; file=SRC/'05-wireframe'/f'{scr}.md'
    for l in file.read_text().splitlines():
        if re.match(r'^\| (normal|empty|loading|error|permission|stale) \|',l):
            z=split(l); key=f'{scr}#{z[0]}'
            append(key,f'{scr} {z[0]}',trace(spec_links('SCR',scr),[key]),'agent','화면에서 해당 상태 직접 만들기 및 표시/동작 확인','; '.join(z[1:]))
vfile=QA/'runs/verdicts.json'
verdicts=json.loads(vfile.read_text()) if vfile.exists() else {}
rev=subprocess.check_output(['git','rev-parse','origin/dev/integration'],text=True).strip()[:12]
# pin tested revision rather than later remote updates
rev='db64e3d2d3e8'
out=['# 독립 QA 테스트 계획 — PJ-018','',f'대상: `{rev}` (16:33 KST 최신 dev/integration). 실제 18100, 키 없음 18101, 독립 상태 분기 18102~18105. 초기 6a7d73b (18090~18098) 결과는 비교 증거로만 보존한다. 통합 18080 제외.',
'','## 범위와 경우의 수','',
'FL-01~05의 명시 화살표와 실패 전이 전체, SPEC-01~30 수용 기준, OpenAPI 27개 작업의 모든 나열 응답(HTTP default 포함), SCR-01~07의 42개 상태. 핵심 6개를 먼저 실행한다. 표의 pass는 명시된 검증 조건 전체를 증거가 뒷받침할 때만 기록한다. 응답 단위 판정은 HTTP 상태·오류 코드·스키마와 확인 가능한 건 상태에 한정한다. 전체 SPEC 수용 조건을 대체하지 않는다.',
'','| 역할 | 해상도 | 승인/네트워크 | 로그인 | 범위 |','| --- | --- | --- | --- | --- |',
'| A | 1920×1080 | 수집/처리/잠금, 정상 | 역할 버튼 | 실제 |',
'| C | 1920×1080 | 미승인/검토/완료 | 역할 버튼 | 실제 |',
'| B | 1920×1080 | 승인 전/후, 색인 v1→v2 | 역할 버튼 | 실제 |',
'| A/C/B | 390×844 | 조회, 역할별 권한 | 역할 버튼 | 실제 또는 별도 모의 구분 |',
'| A | 1920×1080 | 설정 누락, 수집 시작 실패 | 역할 버튼 | 실제 키 없음 |',
'| B | 1920×1080 | relay 장애, 검색 실패 | 역할 버튼 | 실제 격리 |',
'','로그인/만료·결제·초대·설치 업데이트·운영 배포는 범위 밖(REQ-001/030 및 SPEC 공통). 독립성: 구현 변경 없음, 테스트 데이터·볼륨·relay 별도. 500/default에 대한 안전한 주입점이 없으면 미실행. 외부 AI는 시연 경로에만 사용한다.',
'','## TC 표','','| ID | Case | From | Runs as | Gate | Steps | Expected | Status | Run evidence |','| --- | --- | --- | --- | --- | --- | --- | --- | --- |']
for i,(key,case,from_,how,gate,steps,exp) in enumerate(rows,1):
    tc=f'TC-{i:03d}';mapping[key]=tc
    status,evidence=verdicts.get(key,('not run',f'대상 {rev}, 18100~18105. 적격 실행 기록 없음'))
    out.append('| '+' | '.join(map(safe,[tc,case,from_,how,gate,steps,exp,status,evidence]))+' |')
out+=['','## 판정 집계','', '| 구분 | 통과 / 전체 | 실패 | 막힘/미실행 |','| --- | --- | --- | --- |']
groups={'핵심 6개':lambda k:k.startswith('CORE-'),'수용 기준':lambda k:k.startswith('SPEC-'),'흐름 전이':lambda k:k.startswith('FL-'),'API 응답':lambda k:k.startswith('API-'),'화면 상태':lambda k:k.startswith('SCR-')}
for name,f in groups.items():
    keys=[r[0] for r in rows if f(r[0])]
    sts=[verdicts.get(k,['not run'])[0] for k in keys]
    out.append(f'| {name} | {sts.count("pass")} / {len(keys)} | {sts.count("fail")} | {len(keys)-sts.count("pass")-sts.count("fail")} |')
out+=['','실제 서버와 mock-only는 별도 판정한다. 이 표는 실제 서버 기준이며 모의 응답을 합산하지 않는다.']
(QA/'test-plan.md').write_text('\n'.join(out)+'\n')
(QA/'runs/tc-map.json').write_text(json.dumps(mapping,ensure_ascii=False,indent=2)+'\n')
print(len(rows),out[-7:])
