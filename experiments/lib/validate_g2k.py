"""Offline verification and paired PJ-number analysis of G2-K (F100)."""
import argparse
from collections import Counter
import datetime as dt
import json
import math
from pathlib import Path
import re
import statistics

from g2k_bm25 import KiwiTokenizer
from g2_bm25 import BM25, tokenize as bigram_tokenize
from g_rag_common import (ROOT, GOLDEN, GEN_MODEL, JUDGE_MODEL, USAGE_FIELDS,
                          atomic_json, gen_messages, judge_messages, read_jsonl,
                          sha256_file)
from validate_g_arms import chat_cache, add_usage
from judge import parse_verdict


def load_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def expected_ranker(chunks, tokenize):
    # Independent direct computation, not the postings-based production score.
    counts=[Counter(tokenize(c['text'])) for c in chunks]
    lengths=[sum(c.values()) for c in counts]; n=len(chunks); avgdl=sum(lengths)/n
    df=Counter(word for row in counts for word in row)
    def rank(query):
        q=Counter(tokenize(query)); scores=[]
        for row,dl in zip(counts,lengths):
            s=0.0
            for word,qtf in q.items():
                tf=row.get(word,0)
                if tf:
                    s+=math.log1p((n-df[word]+.5)/(df[word]+.5))*qtf*tf*2.5/(tf+1.5*(.25+.75*dl/avgdl))
            scores.append(s)
        return sorted(range(n),key=lambda i:(-scores[i],i))[:5]
    return rank


def classify(rows):
    ev=[r for r in rows if r['need']]
    return {'n':len(rows),'evidence_n':len(ev),'hit_all':sum(r['hit']==r['need'] for r in ev),
            'hit_any':sum(r['hit']>0 for r in ev),'correct':sum(r['verdict']=='correct' for r in rows),
            'partial':sum(r['verdict']=='partial' for r in rows),'wrong':sum(r['verdict']=='wrong' for r in rows)}


def paired_delta(old,new,fn):
    a=[fn(r) for r in old]; b=[fn(r) for r in new]
    return {'n':len(a),'improved':sum(y>x for x,y in zip(a,b)),
            'regressed':sum(y<x for x,y in zip(a,b)), 'unchanged':sum(y==x for x,y in zip(a,b))}


def ledger(folder):
    known=load_json(folder/'usage.json'); measured={}; n_success=n_failure=0
    for row in read_jsonl(folder/'qwen.calls.jsonl'):
        if row['cache_hit']:
            delta={'cached_hits':row.get('count',1)}
        else:
            delta={'calls':1,**row['usage']}
            if row['err']:
                n_failure+=1
            else:
                n_success+=1
                cache=load_json(ROOT/'cache'/'G2-K'/(row['cache_id']+'.json'))
                assert cache['usage']==cache['response']['usage']==row['usage']
        add_usage(measured,{row['model']:delta})
    assert known==measured
    phases=[load_json(folder/f'f100.{p}.timing.json') for p in ('index','retrieval','generate','judge')]
    total={}; traces=Counter()
    for phase in phases:
        add_usage(total,phase['usage']); traces.update(phase['tracing'])
    assert total==known and sum(traces.values())==n_success+n_failure
    assert sum(v['total_tokens'] for v in known.values())<3_000_000
    first=dt.datetime.fromisoformat(phases[0]['start_kst'])
    search_end=dt.datetime.fromisoformat(phases[1]['end_kst'])
    last=dt.datetime.fromisoformat(phases[-1]['end_kst'])
    timing={'start_kst':phases[0]['start_kst'],'retrieval_end_kst':phases[1]['end_kst'],
            'end_kst':phases[-1]['end_kst'],'retrieval_wall_seconds_including_index':(search_end-first).total_seconds(),
            'total_wall_seconds':(last-first).total_seconds(),'phases':phases,'usage':known,'tracing':dict(traces)}
    atomic_json(folder/'f100.timing.json',timing)
    return {'calls':n_success+n_failure,'success':n_success,'failure':n_failure,
            'usage_verified':True,'response_caches_verified':n_success,'tracing':dict(traces)}


def main():
    folder=ROOT/'results'/'G2-K'; baseline=ROOT/'results'/'G2'; source=baseline/'chunks.jsonl'
    chunks=read_jsonl(source); gold=read_jsonl(GOLDEN)
    meta=load_json(folder/'index.json'); assert meta['chunks_sha256']==sha256_file(source)
    assert meta['chunks']==len(chunks) and meta['documents']==len({c['doc'] for c in chunks})
    assert meta['golden_sha256']==sha256_file(GOLDEN)
    tokenizer=KiwiTokenizer(); rank=expected_ranker(chunks,tokenizer)
    baseline_ranker=BM25(chunks) # default tokenizer did not change when factorized
    rr=read_jsonl(folder/'f100.retrieval.jsonl'); gen=read_jsonl(folder/'f100.jsonl'); judged=read_jsonl(folder/'f100.judged.jsonl')
    prev=read_jsonl(baseline/'f100.judged.jsonl')
    assert len(rr)==len(gen)==len(judged)==len(prev)==len(gold)==100
    pj_rx=re.compile(r'(?i)\bPJ\s*[-–]?\s*(\d+)\b')
    doc_rx=re.compile(r'^documents/PJ-(\d+)(?:/|$)',re.I)
    pj_indices=[]; pj_match_stats={a:Counter() for a in ('G2','G2-K')}
    pj_token_preserved={'G2':0,'G2-K':0}; pj_multiple=0; pj_total=0
    same_docs=0
    for i,(q,r,g,j,p) in enumerate(zip(gold,rr,gen,judged,prev)):
        assert q['id']==r['id']==g['id']==j['id']==p['id'] and q['type']==r['type']==g['type']==j['type']==p['type']
        assert not r['err'] and not g['err'] and not j['judge_err']
        question=q['question']; indexes=rank(question)
        assert indexes==[c['id'] for c in r['chunks']]==[c['id'] for c in g['chunks']]
        assert [c['id'] for c in baseline_ranker.retrieve(question)]==[c['id'] for c in p['chunks']]
        selected=[chunks[k] for k in indexes]
        gold_set={ev['file'].lstrip('/') for ev in q['evidence']}
        docs=list(dict.fromkeys(c['doc'] for c in selected))
        assert docs==r['docs']==g['docs'] and set(r['gold'])==set(g['gold'])==gold_set
        assert r['need']==g['need']==len(gold_set) and r['hit']==g['hit']==len(gold_set & set(docs))
        assert g['ms']>=g['retrieval_ms']>=r['ms']>=0
        assert all(j[k]==v for k,v in g.items())
        answer,usage=chat_cache('G2-K',GEN_MODEL,'GEN-v1',gen_messages(question,selected))
        assert answer==g['answer'] and usage==g['usage']
        verdict,usage=chat_cache('G2-K',JUDGE_MODEL,'JUDGE-v1',judge_messages(q,answer))
        verdict=parse_verdict(verdict)
        assert verdict['verdict']==j['verdict'] and verdict['reason']==j['reason'] and usage==j['judge_usage']
        numbers=set(pj_rx.findall(question))
        if numbers:
            pj_indices.append(i); pj_total+=len(numbers); pj_multiple+=len(numbers)>1
            for arm,tokens,row in [('G2',bigram_tokenize(question),p),('G2-K',tokenizer(question),j)]:
                pj_token_preserved[arm]+=int('pj' in tokens and numbers<=set(tokens))
                retrieved_numbers={m.group(1) for doc in row['docs'] if (m:=doc_rx.match(doc))}
                pj_match_stats[arm]['any_requested_pj_folder']+=bool(numbers & retrieved_numbers)
                pj_match_stats[arm]['all_requested_pj_folders']+=numbers<=retrieved_numbers
                pj_match_stats[arm]['requested_pj_folder_hits']+=len(numbers & retrieved_numbers)
        same_docs+=p['docs']==j['docs']
    stats=classify(judged); baseline_stats=classify(prev)
    summary=load_json(folder/'f100.summary.json'); retrieval=load_json(folder/'f100.retrieval.summary.json'); judge=load_json(folder/'f100.judge.summary.json')
    assert summary['questions']==retrieval['questions']==judge['n']==stats['n']
    assert summary['with_evidence']==retrieval['with_evidence']==stats['evidence_n']
    assert summary['all_found']==retrieval['all_found']==stats['hit_all']
    assert summary['any_found']==retrieval['any_found']==stats['hit_any']
    assert all(judge[k]==stats[k] for k in ('correct','partial','wrong'))
    assert not summary['errors'] and not retrieval['errors'] and not judge['errors']
    assert summary['ms_median']==statistics.median(r['ms'] for r in gen)
    assert retrieval['ms_median']==statistics.median(r['ms'] for r in rr)
    pj_prev=[prev[i] for i in pj_indices]; pj_new=[judged[i] for i in pj_indices]
    no_pj_prev=[r for i,r in enumerate(prev) if i not in pj_indices]; no_pj_new=[r for i,r in enumerate(judged) if i not in pj_indices]
    ev_prev=[r for r in prev if r['need']]; ev_new=[r for r in judged if r['need']]
    analysis={'n':100,'baseline_G2':baseline_stats,'G2_K':stats,'same_document_order':same_docs,
              'paired_changes':{'hit_all':paired_delta(ev_prev,ev_new,lambda r:r['hit']==r['need']),
                                'hit_any':paired_delta(ev_prev,ev_new,lambda r:r['hit']>0),
                                'correct':paired_delta(prev,judged,lambda r:r['verdict']=='correct')},
              'pj_questions':{'n':len(pj_indices),'regex':pj_rx.pattern,'multi_project_questions':pj_multiple,
                              'distinct_requested_pj_occurrences_by_question':pj_total,
                              'G2':classify(pj_prev),'G2-K':classify(pj_new),
                              'query_tokens_contain_pj_and_all_numeric_ids':pj_token_preserved,
                              'topk_project_folder_match':pj_match_stats},
              'non_pj_questions':{'n':100-len(pj_indices),'G2':classify(no_pj_prev),'G2-K':classify(no_pj_new)},
              'note':'Project-folder match is a separate proxy, not gold-evidence hit. If all questions contain PJ, no non-PJ control exists.'}
    atomic_json(folder/'pj_analysis.json',analysis)
    result={'valid':True,'n':100,'chunks':len(chunks),'chunk_parity_G2':True,'kiwi_version':tokenizer.version,
            'bm25_ranking_verified':100,'G2_rank_unchanged':100,'retrieval_generation_alignment':100,
            'generation_cache_verified':100,'judge_cache_verified':100,
            'documents_per_top5_chunks':dict(sorted(Counter(len(r['docs']) for r in rr).items())),
            'generation_cache_hits':sum(bool(r['cache_hit']) for r in gen),
            'judging_cache_hits':sum(bool(r['judge_cache_hit']) for r in judged),'ledger':ledger(folder)}
    atomic_json(folder/'validation.json',result)
    print(json.dumps({'validation':result,'pj_analysis':analysis},ensure_ascii=False,indent=2))


if __name__=='__main__': main()
