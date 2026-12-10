"""Prepare fixed Kiwi question input for R0-K Agent without changing gold."""
import json
from all300_eval import O,rows,save_line
import kiwipiepy
assert kiwipiepy.__version__=='0.25.1'
kiwi=kiwipiepy.Kiwi(model_type='cong')
for split in ('dev','test'):
    dst=O/'R0-K'/(split+'.questions.k.jsonl')
    assert not dst.exists()
    with dst.open('x') as f:
        for q in rows(split):
            q['question_k']='\n'.join(' '.join(t.form for t in kiwi.tokenize(line) if t.form.strip()) for line in q['question'].splitlines())
            save_line(f,q)
