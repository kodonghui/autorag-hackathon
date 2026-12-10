"""Freeze a 20-question dev-only diagnostic and compare source-specific rows.

Extraction prompts and ranking are frozen before reading the sample values.
This is extraction recall, not answer accuracy and never a tuning signal.
"""
from collections import Counter
import argparse
import json
from pathlib import Path
import random
import re

from v2_kg import OUT, read_rows, dump, dump_rows, relation, normalize

GOLD = Path('/home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl')
SAMPLE = OUT/'sample20.txt'

def freeze():
    questions = read_rows(GOLD)
    rng = random.Random(0)
    sample = [q for kind in ('relation','summary')
              for q in rng.sample(sorted((q for q in questions if q['type']==kind),
                                         key=lambda q:q['id']),10)]
    ids = '\n'.join(q['id'] for q in sample)+'\n'
    if SAMPLE.exists() and SAMPLE.read_text()!=ids:
        raise RuntimeError('frozen sample mismatch')
    SAMPLE.write_text(ids)
    return sample

def value(v):
    s = normalize(v)
    # Only numerical currency/count/unit suffixes can be omitted by extraction.
    return re.sub(r'(?<=\d)(원|대|개|w|kw|v|a)$','',s)

def quality(sample, mode):
    rows = read_rows(OUT/mode/'rows.jsonl')
    by_src = {}
    for row in rows:
        by_src.setdefault(row['source'],[]).append(row)
    details=[]
    totals=Counter()
    for q in sample:
        for e in q['evidence']:
            label = relation(e['field'])
            row_label = 'item' if mode=='table' else 'relation'
            candidates = [r for r in by_src.get(e['file'],[])
                          if relation(r.get(row_label))==label]
            exact = [r for r in candidates if value(r['value'])==value(e['value'])]
            # Service tags may be split by chunk/row; compare complete sets.
            if not exact and label=='서비스태그' and candidates:
                tag_re=r'(?i)[A-Z]+\d+-\d+'
                expected=set(x.casefold() for x in re.findall(tag_re,str(e['value'])))
                observed=set(x.casefold() for r in candidates for x in re.findall(tag_re,str(r['value'])))
                if expected and expected <= observed:
                    exact=candidates
            outcome='correct' if exact else 'wrong' if candidates else 'missing'
            totals[outcome]+=1
            details.append({'mode':mode,'id':q['id'],'type':q['type'],'source':e['file'],
                            'field':e['field'],'expected':e['value'],'outcome':outcome,
                            'matching_chunk_ids':sorted({r['chunk_id'] for r in exact}),
                            'extracted_values':list(dict.fromkeys(str(r['value']) for r in candidates))})
    n=len(details)
    summary={'mode':mode,'sample_questions':len(sample),'evidence_fields':n,
             **{k:totals[k] for k in ('correct','wrong','missing')},
             'field_recall':totals['correct']/n if n else None}
    dump_rows(OUT/mode/'quality.jsonl',details)
    dump(OUT/mode/'quality.json',summary)
    return summary

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--freeze-only',action='store_true')
    args=p.parse_args()
    s=freeze()
    if not args.freeze_only:
        for mode in ('table','graph'):
            print(json.dumps(quality(s,mode),ensure_ascii=False))
