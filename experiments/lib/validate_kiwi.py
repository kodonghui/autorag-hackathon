"""Check K-prep, mirrored BM25 indexes, and the F100 retrieval-only cells."""
import json, hashlib, tomllib, re
from pathlib import Path
from collections import Counter
from statistics import median
E=Path('/home/orca/work/qwen-exp')
P=E/'kiwi'
SRC=Path('/home/orca/work/qwen-kiwi-exp/extracted/documents')
GOLD=Path('/home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl')
def read(p): return json.loads(p.read_text())
def rows(p): return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
qs=rows(GOLD); kqs=rows(P/'questions.k.jsonl')
assert len(qs)==len(kqs)==100 and all({k:v for k,v in q.items() if k!='question_k'}==g for q,g in zip(kqs,qs))
files=sorted(SRC.rglob('*.md'))
assert len(files)==976
for a in 'XK':
    root=P/a/'documents'
    mapped={f.relative_to(root) for f in root.rglob('*.md')}
    assert mapped=={f.relative_to(SRC) for f in files}
    assert all(len((root/f.relative_to(SRC)).read_text().splitlines())==len(f.read_text().splitlines()) for f in files)
    if a=='X': assert all((root/f.relative_to(SRC)).read_bytes()==f.read_bytes() for f in files)
    ws=E/'ws'/('K'+a+'-B')/'.autorag/minsync'
    out=E/'results'/('R4-'+a)
    config=tomllib.loads((ws/'.minsync/config.toml').read_text())
    cursor=read(ws/'.minsync/cursor.json')
    verify=read(out/'minsync-verify.json')
    assert verify['all_passed'] and verify['index_state']['bm25_indexed'] and not verify['index_state']['sparse_indexed']
    assert config['embedder']['id']=='none' and config['sparse']['id']=='none' and cursor['sparse_id'] is None
    assert config['bm25']=={'enabled':True,'language':'multilingual'} and config['chunker']['options']['max_chunk_size']==4096
    staged=list((ws/'files').rglob('*.md'))
    assert len(staged)==976 and all(p.read_bytes()==(P/a/p.relative_to(ws/'files').as_posix()[:-3]).read_bytes() for p in staged)
    ix=read(out/'index-result.json')['result']
    assert ix['minsync']['ok'] and ix['minsync']['synced']==976 and ix['scanned']==976 and ix['skipped']==0
    r=rows(out/'f100.retrieval.jsonl')
    assert len(r)==100 and [x['id'] for x in r]==[q['id'] for q in qs]
    for x,q in zip(r,qs):
        g=list(dict.fromkeys(e['file'] for e in q['evidence']))
        assert x['gold']==g and x['type']==q['type'] and x['need']==len(g) and x['hit']==len(set(g)&set(x['docs']))
        assert x['err'] is None and len(x['docs'])<=5 and len(x['docs'])==len(set(x['docs']))
        assert all((P/a/(d+'.md')).is_file() for d in x['docs'])
        assert x['pj_number_question']==bool(re.search(r'PJ\s*-\s*\d+',q['question'],re.I))
    with_gold=[x for x in r if x['need']]
    s=read(out/'f100.retrieval.summary.json')
    assert s['questions']==100 and s['with_evidence']==len(with_gold) and s['all_found']==sum(x['hit']==x['need'] for x in with_gold) and s['any_found']==sum(x['hit']>0 for x in with_gold)
    pj=[x for x in with_gold if x['pj_number_question']]
    result={'arm':'R4-'+a,'retrieval_n':100,'source_documents':1062,'mirror_files':976,'index_file_bytes_match':len(staged),
            'source_line_counts_match':True,'original_question_fields_match':True,'minsync_verify_passed':True,
            'bm25_only_verified':True,'all_checks_passed':True,'qwen_calls':0,'qwen_tokens':0,
            'pj_questions':sum(x['pj_number_question'] for x in r),'pj_with_evidence':len(pj),
            'pj_hit_all':sum(x['hit']==x['need'] for x in pj),'pj_hit_any':sum(x['hit']>0 for x in pj),
            'gold_evidence_refs_missing_mirror':sum(not (P/a/(d+'.md')).is_file() for x in r for d in x['gold']),
            'retrieval_sha256':sha(out/'f100.retrieval.jsonl')}
    (out/'retrieval-validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result))
