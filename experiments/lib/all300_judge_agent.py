"""JUDGE-v1 for expanded Agent responses, no re-generation."""
import sys,time
from concurrent.futures import ThreadPoolExecutor,as_completed
from all300_eval import O,rows,save_line
from g_rag_common import Qwen,JUDGE_MODEL,judge_messages,read_jsonl,now
from judge import parse_verdict
arm,split=sys.argv[1:3];out=O/arm
gold={q['id']:q for q in rows(split)}
client=Qwen(arm,out); started=now()
def one(row):
    try:
        if not row.get('answer'):raise ValueError('no answer')
        v,usage,cached=client.chat(JUDGE_MODEL,'JUDGE-v1',judge_messages(gold[row['id']],row['answer']))
        return {**row,**parse_verdict(v),'judge_err':None,'judge_usage':usage,'judge_cache_hit':cached}
    except Exception as e:return {**row,'verdict':None,'judge_err':type(e).__name__}
try:
    with (out/f'{split}.agent.judged.jsonl').open('x') as f,ThreadPoolExecutor(max_workers=8) as pool:
        futures=[pool.submit(one,r) for r in read_jsonl(out/f'{split}.agent.jsonl')]
        for i,r in enumerate(as_completed(futures),1):
            save_line(f,r.result())
            if i%10==0:print(arm,split,i,len(futures),flush=True)
finally:client.finish(split+'.agent.judge',started)
