"""Reconstruct G1's original embedding batches and audit the F100 ranking.

Uses the original batch responses rather than relying on the shared per-text
cache (which other arms may have written later). No remote calls.
"""
import argparse
from array import array
from collections import Counter
import json
import math
from pathlib import Path
import re
import statistics

from g_rag_common import (DATASET, EMBED_MODEL, GOLDEN, LIB, ROOT, STAGING,
                          atomic_json, cache_key, canonical, now, kst,
                          read_jsonl, sha256_file)
from validate_g_arms import independently_build_chunks


def batches(xs):
    return [xs[i:i+10] for i in range(0,len(xs),10)]


def norm(x):
    return math.sqrt(math.sumprod(x, x))


def basic_metrics(rows):
    ev = [r for r in rows if r['need']]
    return {'n': len(rows), 'with_evidence': len(ev),
            'all_found': sum(r['hit']==r['need'] for r in ev),
            'any_found': sum(r['hit']>0 for r in ev)}


def load_original():
    folder = ROOT / 'results' / 'G1'
    chunks = read_jsonl(folder/'chunks.jsonl')
    source, entries = independently_build_chunks()
    assert chunks == source
    full = read_jsonl(GOLDEN)
    small_ids = (LIB/'sample30.txt').read_text().split()
    lookup = {q['id']: q for q in full}
    corpus_texts = list(dict.fromkeys(c['text'] for c in chunks))
    s30_texts = list(dict.fromkeys(lookup[i]['question'] for i in small_ids))
    f100_texts = list(dict.fromkeys(q['question'] for q in full))
    expected_batches = batches(corpus_texts) + batches(s30_texts)
    expected_batches += [missing for group in batches(f100_texts)
                         if (missing := [q for q in group if q not in set(s30_texts)])]
    events = [e for e in read_jsonl(folder/'qwen.calls.jsonl')
              if e['model']==EMBED_MODEL and not e['cache_hit']]
    actual = Counter(e['cache_id'] for e in events)
    expected = Counter(cache_key(EMBED_MODEL, 'emb-v1', canonical(b)) for b in expected_batches)
    assert expected == actual and not any(e['err'] for e in events)
    vectors = {}
    batch_stats = []
    for batch in expected_batches:
        key = cache_key(EMBED_MODEL,'emb-v1',canonical(batch))
        obj = json.loads((ROOT/'cache'/'emb'/'batches'/(key+'.json')).read_text())
        response = obj['response']
        assert obj['model']==response['model']==EMBED_MODEL
        items = sorted(response['data'],key=lambda item:item['index'])
        assert [it['index'] for it in items]==list(range(len(batch)))
        for text,item in zip(batch,items):
            v = item['embedding']
            assert len(v)==1024 and all(math.isfinite(x) for x in v) and norm(v)>0
            assert text not in vectors
            vectors[text] = v
        batch_stats.append({'rows':len(batch),'tokens':response['usage']['prompt_tokens'],
                            'max_row_bytes':max(len(t.encode('utf-8')) for t in batch)})
    flat=array('f')
    with (folder/'vectors.f32').open('rb') as f:
        flat.fromfile(f,len(chunks)*1024)
        assert not f.read(1)
    rows=[flat[i:i+1024] for i in range(0,len(flat),1024)]
    assert all(v==array('f',vectors[c['text']]) for c,v in zip(chunks,rows))
    return folder,chunks,entries,full,rows,vectors,expected_batches,batch_stats


def main():
    p=argparse.ArgumentParser(); p.add_argument('--out',type=Path,default=ROOT/'results'/'G1'/'sanity.json'); args=p.parse_args()
    started=now()
    folder,chunks,entries,full,rows,vectors,batch_groups,batch_stats=load_original()
    orig=read_jsonl(folder/'f100.jsonl')
    g2={r['id']:r for r in read_jsonl(ROOT/'results'/'G2'/'f100.jsonl')}
    norms=[norm(v) for v in rows]; qnorms=[norm(vectors[q['question']]) for q in full]
    covered={c['doc'] for c in chunks}
    all_gold={e['file'].lstrip('/') for q in full for e in q['evidence']}
    assert all((DATASET/g).is_file() for g in all_gold)
    dot_rows=[]; cosine50=[]; gold_first=[]; exact=0; exact_sets=0; covered_all=0; covered_any=0
    pj_rows=[]; nonpj_rows=[]; pj_g2=[]; nonpj_g2=[]
    pj_rx=re.compile(r'(?i)\bPJ\s*[-–]?\s*\d+\b')
    for q,row in zip(full,orig):
        assert q['id']==row['id']
        gold={e['file'].lstrip('/') for e in q['evidence']}
        assert set(row['gold'])==gold and row['need']==len(gold)
        v=vectors[q['question']]; qn=norm(v)
        dot=[math.sumprod(doc,v) for doc in rows]
        cos=[d/(n*qn) for d,n in zip(dot,norms)]
        sort=lambda scores: sorted(range(len(scores)),key=lambda i:(-scores[i],i))
        c=sort(cos); d=sort(dot)
        ids=[chunk['id'] for chunk in row['chunks']]
        assert c[:5]==ids
        assert row['docs']==list(dict.fromkeys(chunks[i]['doc'] for i in ids))
        assert row['hit']==len(gold & set(row['docs']))
        exact+=c[:5]==d[:5]; exact_sets+=set(c[:5])==set(d[:5])
        dot_rows.append({'id':q['id'],'need':len(gold),'hit':len(gold & {chunks[i]['doc'] for i in d[:5]})})
        cosine50.append({'id':q['id'],'need':len(gold),'hit':len(gold & {chunks[i]['doc'] for i in c[:50]})})
        if gold:
            covered_all+=gold<=covered; covered_any+=bool(gold & covered)
            first=next((i+1 for i,j in enumerate(c) if chunks[j]['doc'] in gold),None)
            if first is not None: gold_first.append(first)
        if pj_rx.search(q['question']):
            pj_rows.append(row); pj_g2.append(g2[q['id']])
        else:
            nonpj_rows.append(row); nonpj_g2.append(g2[q['id']])
    summary={'checked_at_kst':kst(now()),'started_kst':kst(started),'wall_seconds':(now()-started).total_seconds(),
        'n':len(full),'chunks':len(chunks),'staging_entries':len(entries),'nonempty_documents':len(covered),
        'input_limit_official_tokens_per_row':8192,'max_batch_rows_official':10,
        'max_chunk_chars':max(len(c['text']) for c in chunks),
        'max_chunk_utf8_bytes':max(len(c['text'].encode('utf-8')) for c in chunks),
        'max_question_chars':max(len(q['question']) for q in full),
        'max_question_utf8_bytes':max(len(q['question'].encode('utf-8')) for q in full),
        'original_embedding_batches_verified':len(batch_groups),
        'original_batch_max_rows':max(b['rows'] for b in batch_stats),
        'max_batch_prompt_tokens':max(b['tokens'] for b in batch_stats),
        'batches_total_tokens_above_single_row_limit':sum(b['tokens']>8192 for b in batch_stats),
        'model':EMBED_MODEL,'dimensions':1024,'document_vectors_verified':len(rows),'question_vectors_verified':len(full),
        'document_norm_min':min(norms),'document_norm_max':max(norms),'query_norm_min':min(qnorms),'query_norm_max':max(qnorms),
        'cosine_top5_exact_logged':len(full),'dot_top5_order_agreement':exact,'dot_top5_set_agreement':exact_sets,
        'cosine':basic_metrics(orig),'dot':basic_metrics(dot_rows),'cosine_top50_chunks':basic_metrics(cosine50),
        'median_first_gold_chunk_rank_among_reachable':statistics.median(gold_first),'reachable_evidence_questions':len(gold_first),
        'unique_gold_files':len(all_gold),'gold_files_with_no_chunk':len(all_gold-covered),
        'evidence_questions_all_gold_indexed':covered_all,'evidence_questions_any_gold_indexed':covered_any,
        'pj_number':{'G1':basic_metrics(pj_rows),'G2':basic_metrics(pj_g2)},
        'no_pj_number':{'G1':basic_metrics(nonpj_rows),'G2':basic_metrics(nonpj_g2)},
        'pj_regex':pj_rx.pattern,
        'document_mapping_verified':True,'batch_index_alignment_verified':True,
        'original_chunks_sha256':sha256_file(folder/'chunks.jsonl'),
        'original_vectors_sha256':sha256_file(folder/'vectors.f32'), 'golden_sha256':sha256_file(GOLDEN)}
    atomic_json(args.out,summary); print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__': main()
