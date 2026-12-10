"""Read-only retrieval hit@5 metrics for frozen experiment cells."""
import json
from pathlib import Path
import all300_aggregate as a
from judge_v2 import OUT, metric, atomic_json, read_jsonl, GOLD, gold_files, load_arm, ARMS, IN

def score(rows,split):
    flags=[]
    for qid,row in rows.items():
        gold=set(gold_files(GOLD[split][qid]))
        if not gold: continue
        docs=set(row.get('docs',[])[:5])
        flags.append((not row.get('err') and bool(gold & docs),not row.get('err') and gold.issubset(docs)))
    return {h:metric(sum(bool(z[i]) for z in flags),len(flags)) for i,h in enumerate(('any','all'))}

def main():
    result={}
    for cell in a.CELLS:
        label=cell[0]
        x={}
        for split in ('dev','test'):
            r,_=a.data(cell,split)
            x[split]={'judged_or_retrieved_n':len(r),**score(r,split)}
        x['all']={'judged_or_retrieved_n':sum(x[s]['judged_or_retrieved_n'] for s in ('dev','test')),
                  **{h:metric(sum(x[s][h]['k'] for s in ('dev','test')),
                             sum(x[s][h]['n'] for s in ('dev','test'))) for h in ('any','all')}}
        result[label]={'components':a.COMPONENTS[label],**x}
    snapshot=json.loads((IN/'aggregate.json').read_text())
    primary={}
    for arm in ('R3','G2','R4-X','R5'):
        _,sources,flags=load_arm(arm,snapshot)
        primary[arm]={'sources':sources,'components':snapshot['results'][ARMS[arm][0]]['components']}
        for s in ('dev','test','all'):
            z=[v for qid,v in flags.items() if s=='all' or qid in GOLD[s]]
            primary[arm][s]={h:metric(sum(r[h] for r in z),len(z)) for h in ('any','all')}
    atomic_json(OUT/'search_hits.json',{'denominators':{'dev':85,'test':170,'all':255},
        'definition':'top 5 unique source document paths, gold evidence nonempty, retrieval errors fail',
        'primary':primary,'all_cells':result,'validation_problems':a.problems})
    print({a:{h:x['all'][h]['k'] for h in ('any','all')} for a,x in primary.items()})
if __name__=='__main__':main()
