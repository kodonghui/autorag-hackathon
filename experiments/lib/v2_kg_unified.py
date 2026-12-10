"""Single-pass revised KG extraction with dev failure pilot and token preflight."""
from collections import Counter
import json
import hashlib
from pathlib import Path
import random
import signal
import shutil
import subprocess
import time
import v2_kg as kg
from v2_kg_quality import value, freeze, quality

R3=kg.ROOT.parent/'ALL300/R3'
GOLD=Path('/home/orca/data/bootcamp-dummynator-scale')

def pilot_set(records):
    # Read only the test type distribution/counts; use dev IDs and evidence only
    # for the actual pilot so held-out V2 evaluation is never tuned.
    distribution=Counter()
    missed=[]
    for split in ('dev','test'):
        distribution.update(r['type'] for r in kg.read_rows(GOLD/f'golden-{split}.jsonl'))
        missed.extend(r for r in kg.read_rows(R3/f'{split}.judged.jsonl')
                      if r['type'] in ('summary','relation') and r['verdict']!='correct' and r['hit']<r['need'])
    dev=[r for r in missed if r['id'].startswith('DEV-')]
    assert len(missed)==46 and len(dev)>=15
    selected=random.Random(0).sample(sorted(dev,key=lambda x:x['id']),15)
    gold={q['id']:q for q in kg.read_rows(GOLD/'golden-dev.jsonl')}
    items=[]
    for r in selected:
        q=gold[r['id']]
        evidence=[e for e in q['evidence'] if e['file'] not in r['docs']]
        items.append({'id':r['id'],'type':q['type'],'missed_evidence':evidence})
    sources={e['file'] for q in items for e in q['missed_evidence']}
    pilot=[r for r in records if r['source'] in sources]
    kg.dump(kg.OUT/'pilot15.selection.json',{'distribution':dict(distribution),
            'r3_missed':len(missed),'dev_missed':len(dev),'selection_seed':0,
            'questions':items,'chunk_ids':[r['chunk_id'] for r in pilot],
            'input_cap':kg.INPUT_CAP})
    return items,pilot

def check_pilot(items, rows):
    cases=[]
    for q in items:
        checks=[]
        for e in q['missed_evidence']:
            matched=[r for r in rows if r['source']==e['file']
                  and kg.relation(r['relation'])==kg.relation(e['field'])]
            exact=[r for r in matched if value(r['value'])==value(e['value'])]
            checks.append({'field':e['field'],'source':e['file'],'expected':e['value'],
                           'verdict':'correct' if exact else 'wrong' if matched else 'missing',
                           'chunk_ids':sorted({r['chunk_id'] for r in exact})})
        cases.append({'id':q['id'],'checks':checks,'all':all(c['verdict']=='correct' for c in checks),
                      'any':any(c['verdict']=='correct' for c in checks)})
    totals=Counter(c['verdict'] for r in cases for c in r['checks'])
    return {'questions':len(cases),'all':sum(c['all'] for c in cases),'any':sum(c['any'] for c in cases),
            'fields':dict(totals),'cases':cases}

def preflight(pilot, attempt):
    # Select ten longest pilot chunks to stress the cap. Full pilot reuses cache.
    sample=sorted(pilot,key=lambda r:(-len(r['text']),r['chunk_id']))[:10]
    data=kg.extract('unified',sample)
    version=kg.PROMPTS['unified'][0]
    keys={r['chunk_id'] for r in sample}
    tokens=[(r['identity'][1],r['usage']['prompt_tokens']) for p in (kg.OUT/'unified/cache').glob('*.json')
            if (r:=json.loads(p.read_text()))['identity'][1] in keys and r['identity'][4]==version]
    assert len(tokens)==10 and max(t for _,t in tokens)<=kg.INPUT_CAP
    kg.dump(kg.OUT/f'preflight-{attempt}.json',{'version':version,'tokens':tokens,
            'maximum':max(t for _,t in tokens),'mean':sum(t for _,t in tokens)/10,'cap':kg.INPUT_CAP,
            'stats':data})

def phase_comment(message):
    # Some IDE sessions are not bot chats. Retain the failed attempt locally.
    p=subprocess.run(['orca','bot','item','comment','319','--text',message],capture_output=True,text=True)
    if p.returncode:
        with (kg.OUT/'bot-comment-failures.jsonl').open('a') as f:
            f.write(json.dumps({'message':message,'exit':p.returncode,'error':p.stderr.strip() or p.stdout.strip()},ensure_ascii=False)+'\n')

def main():
    signal.signal(signal.SIGTERM, lambda *_:kg.stop.set())
    signal.signal(signal.SIGINT, lambda *_:kg.stop.set())
    report=kg.usage_report()
    kg.spent=float(report.get('estimated_usd_before_context_cache_adjustment') or 0)
    chunk_path=kg.ROOT/'chunks.jsonl'
    records=kg.chunks(chunk_path)
    items,pilot=pilot_set(records)
    freeze()
    for attempt in (1,2):
        if attempt==2:
            # Only one revision allowed, based on the first dev diagnostic.
            # Explicitly spell out complete values and key-value blocks.
            kg.PROMPTS['unified']=('kg-v2-3',kg.UNIFIED_PROMPT+
                '\n누락 방지: 표의 상세내역 및 본문에서 항목:값 또는 항목|값을 각 행마다 모두 읽고 업무 필드마다 한 행씩 만든다. 서비스 태그 목록은 생략 없이 그대로, 후속 조치 문장은 끝까지, 품목 모델명은 정확히 복사한다. 구축 시작/종료 및 검수일/결과는 각각 분리한다. 원문의 라벨과 값으로 독립 행을 만들고 요약으로 대체하지 않는다.')
        preflight(pilot,attempt)
        stats=kg.extract('unified',pilot)
        rows=kg.read_rows(kg.OUT/'unified/rows.jsonl')
        checks=check_pilot(items,rows)
        checks.update(version=kg.PROMPTS['unified'][0],stats=stats)
        kg.dump(kg.OUT/f'pilot15-attempt-{attempt}.json',checks)
        phase_comment(f'V2 KG 표본 {attempt}차: 15건 중 누락 근거 모두 추출 {checks["all"]}건, 일부 이상 {checks["any"]}건. 필드 {checks["fields"]}.')
        print(f'pilot {attempt}: {checks["all"]}/15 all, {checks["any"]}/15 any',flush=True)
        if checks['all']>=8:
            break
    else:
        raise kg.Stop('pilot failed strict majority after one allowed schema revision')
    stats=kg.extract('unified',records)
    rows=kg.read_rows(kg.OUT/'unified/rows.jsonl')
    for mode in ('table','graph'):
        d=kg.OUT/mode
        d.mkdir(exist_ok=True)
        kg.dump_rows(d/'rows.jsonl',rows)
        kg.dump(d/'stats.json',{**stats,'derived_form':mode,'shared_extraction':True})
        instance=(kg.KnowledgeTable if mode=='table' else kg.KnowledgeGraph)()
        assert len(instance.rows)==len(rows)
        qids={c['chunk_id'] for c in records}
        assert all(r['chunk_id'] in qids for r in rows)
        if mode=='graph':
            kg.graph_export()
        kg.dump(kg.READY/f'kg-{mode}.done',{'rows':str(d/'rows.jsonl'),'module':str(Path(kg.__file__).resolve()),
                'class':type(instance).__name__,'function':'search(question, limit=50) -> list[int]',
                'chunks_sha256':hashlib.sha256(chunk_path.read_bytes()).hexdigest(),**stats,'shared_extraction':True})
        phase_comment(f'V2 KG {mode}: {len(records)}/{len(records)} 청크, 공통 추출 {len(rows)}행. 준비 완료.')
    a=freeze()
    for mode in ('table','graph'):
        print(json.dumps(quality(a,mode),ensure_ascii=False),flush=True)
    kg.dump(kg.OUT/'usage.final.json',kg.usage_report())

if __name__=='__main__':
    main()
