"""Validate every completed lightweight judgment against frozen source answer and gold."""
import argparse,json
from judge_v2 import *

def main():
    p=argparse.ArgumentParser()
    p.add_argument('arms',nargs='+')
    args=p.parse_args()
    snap=json.loads((IN/'aggregate.json').read_text())
    results={}
    for arm in args.arms:
        orig,sources,hits=load_arm(arm,snap)
        rows=read_jsonl(OUT/arm/'judged.jsonl')
        su=json.loads((OUT/arm/'summary.json').read_text())
        expected={r['id']:r for r in orig}
        assert len(rows)==300 and len({r['id'] for r in rows})==300 and {r['id'] for r in rows}==set(expected)
        assert su['prompt_version']==VERSION
        for r in rows:
            q=GOLD[r['split']][r['id']]
            v=expected[r['id']]
            assert r['answer']==v['answer'] and r['verdict_v1']==v['verdict']
            assert r['answer_sha256']==hashlib.sha256(v['answer'].encode()).hexdigest()
            assert r['prompt_version']==VERSION
            assert r['cache_key']==cache_key(r['id'],r['answer'],VERSION)[0]
            if not r['judge_err']: parse(canonical(r),q)
            if r.get('source_err'): assert r['verdict_v2']=='wrong'
        for s in SPLITS:
            assert sha256_file(sources[s]['judged'])==su['sources'][s]['sha256']
            assert sha256_file(sources[s]['retrieval'])==su['sources'][s]['retrieval_sha256']
        for s in (*SPLITS,'all'):
            rr=[r for r in rows if s=='all' or r['split']==s]
            cc=counts(rr)
            for k,v in cc.items(): assert su['splits'][s][k]==v,(arm,s,k)
        flips=[r['id'] for r in rows if r['verdict_v1']=='wrong' and r['verdict_v2']=='correct']
        assert flips==su['splits']['all']['wrong_to_correct_ids']
        results[arm]={'rows':300,'original_answer_match':True,'source_hash_match':True,'schema_valid':True,
                      'judge_errors':su['splits']['all']['judge_errors'],'wrong_to_correct_ids':flips,
                      'gold_hashes':{s:sha256_file(DATASET/f'golden-{s}.jsonl') for s in SPLITS}}
    atomic_json(OUT/'validation.json',results)
    print(results)
if __name__=='__main__':main()
