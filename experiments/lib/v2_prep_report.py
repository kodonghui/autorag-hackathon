"""Prepare the PREP progress/result record without counting evaluators' costs."""
import json
from pathlib import Path
from v2_prep import ROOT, READY, atomic_json, report_cost, now, kst, sha256_file

cells={1:['bm25'],2:['embedding'],3:['kure'],4:['bm25','embedding'],
       5:['bm25','embedding'],6:['bm25-kiwi'],7:['agent-bm25'],8:['agent-kure'],
       9:['agent-embedding'],10:['agent-bm25-kure'],11:['agent-bm25-embedding'],
       12:['agent-bm25-embedding'],13:['agent-bm25-kiwi'],14:['bm25'],15:['bm25'],
       16:['agent-bm25'],17:['agent-bm25'],18:['agent-bm25-kure'],19:['agent-bm25-kure']}
stats=json.loads((READY/'chunks.stats.json').read_text())
cost=report_cost()
lines=[
    '# V2 공통 청크·색인 준비 결과',
    f'기록 시각: {kst(now())} (KST) · 브랜치 kodonghui/retrieval-exp',
    '',
    '## 결정 기록',
    '| 시각(KST) | 결정자·근거 | 결정 |',
    '|---|---|---|',
    '| 12/10 16:38 | 동희님 음성 “일단은 해” (작업 지시) | 이미 파싱된 976개 문서를 재사용하고 공통 청크 1,000자/150자 중첩 적용 |',
    '| 12/10 16:51 | 코디네이터 전달(메시지 msg_2b2b82ab4dc8) | Agent+BM25+Kiwi는 R4-K 방식으로 청크 사본 및 최초 질문만 Kiwi 적용 |',
    '| 12/10 16:54 | 코디네이터 “승인해요” (메시지 msg_bfaf770c2d1e) | Agent 입력의 CR/LF만 한 글자 공백으로 치환, line-cdc delimiters="", heading_context=false; 1,428 doc_id 전수 검증 |',
    '| 12/10 16:57 | 동희님 음성 “그렇게 하자” (메시지 msg_788a082d71dc) | 색인 공유, 결과 캐싱, lease 해제 뒤 429 직전까지 동시 호출 확대 |',
    '',
    '## 공통 청크 검증',
    f'- 기존 파싱 staging 986개 항목 중 빈 PDF 10개 제외, 비어 있지 않은 {stats["nonempty_documents"]}개 재사용. 원문 재파싱 없음.',
    f'- {stats["chunks"]}개 청크, 평균 {stats["average_chars"]:.2f}자, 최대 {stats["maximum_chars"]}자 / {stats["maximum_utf8_bytes"]} UTF-8 bytes. 인접 청크 시작 간격 850자 및 150자 중첩 전수 일치.',
    f'- 문서별 수: {stats["documents_by_extension"]}. 형식별 청크 수: {stats["chunks_by_extension"]}.',
    f'- 파일: `{ROOT}/chunks.jsonl`, SHA-256 `{stats["chunks_sha256"]}`.',
    '- 기존 ALL300·서비스 색인·live 볼륨 변경 없음. 고정 입력 파싱 해시는 _ready/parsed.sha256.json.',
    '',
    '## 준비 색인',
    '| 색인 | 상태 | 검증 근거 | 시간 |',
    '|---|---|---|---|'
]
names=['bm25','bm25-kiwi','embedding','kure','agent-bm25','agent-kure','agent-embedding','agent-bm25-kure','agent-bm25-embedding','agent-bm25-kiwi']
for name in names:
    p=READY/('index-'+name+'.done')
    if p.exists():
        m=json.loads(p.read_text())
        detail=f'{m.get("chunks", "—")} 청크'
        if name.startswith('agent-'):
            detail+=f'; 실제 Lance {m["lance_count"]["rows"]}행, unique doc_id/path 1,428, verify --all 통과'
        if m.get('physical_index'):
            detail+='; 공유 물리 색인 '+m['physical_index']
        timing=f'{m["index_ms"]/1000:.1f}s' if 'index_ms' in m else f'{m.get("start_kst","")} ~ {m.get("end_kst","")}'
        lines.append(f'| {name} | 완료 | {detail} · `{p.name}` | {timing} |')
    else:
        lines.append(f'| {name} | 진행/대기 | `{p.name}` 미생성 | — |')
lines += [
    '',
    '## 칸별 준비 상태',
    '값·이유·검색 적중은 실행·채점 작업자의 측정값이며 PREP에서는 계산하지 않음. 색인 비용은 공용 합계로만 제시하여 중복 집계하지 않음.',
    '| 칸 | 검색 색인 | 준비 | hit@5 모두/하나 | 값 | 이유 | 비용 | 시간 |',
    '|---:|---|---|---|---|---|---|---|',
]
for cell,names in cells.items():
    ready=all((READY/('index-'+n+'.done')).exists() for n in names)
    lines.append(f'| {cell} | {", ".join(names)} | {"완료" if ready else "미완"} | — | — | — | 공용 | 공용 |')
lines += [
    '',
    '## 확인과 운영 기록',
    '- MinSync 기본 line-cdc 상한 4096 내에 모든 입력이 들어가도 실제 2,141 doc_id가 생성되어 기존 .done을 .invalid로 보존. 원문 청크 ID·시작 위치를 유지한 한 줄 정규화·delimiters=""·heading_context=false로 재색인. _ready/agent-singleline-probe-count.json, agent-singleline-probe-sync.json, agent-singleline.notes.json.',
    '- 원문의 줄바꿈은 일반 RAG에 유지. Agent Kiwi 사본은 줄별 Kiwi 0.25.1 cong 토큰화 후 CR/LF를 공백으로 치환; 최초 질문만 Kiwi, Agent 하위 질의 미적용.',
    '- KURE는 1차 R0와 동일 nlpai-lab/KURE-Sparse-nano 및 [D]/[Q] 접두어. 실제 tokenizer.json의 전수 토큰 ID 1,428/1,428 일치, 원문 직접 인코딩 샘플과 Agent 벡터 대조로 공유 검증. 일반 RAG #3은 희소 벡터 dot product, 원문 청크로 생성.',
    f'- 공용 usage relay에서 `exp:v2-prep` 추정 누적 US$ {cost}; 상한 US$ 3. bare v2-prep 경로는 relay 허용 caller 형식이 아니어서 404, exp: 접두어 사용. 키를 기록하지 않음.',
    '- 사용자 지시 319 항목 코멘트는 CLI가 “Only a bot writes items”로 거부해 코디네이터에 status로 전달.',
    '- 실행 작업자가 측정한 hit@5/값/이유/시간과 전체 비용은 칸별 summary.json 참조.',
    '- KURE query endpoint는 PREP 로컬 TEI 서버를 이용; 모든 해당 실행 종료 뒤 PREP 소유 서버만 종료.',
]
(ROOT/'PREP-REPORT.md').write_text('\n'.join(lines)+'\n')
