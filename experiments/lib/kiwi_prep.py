"""Shared K-prep per R4-K spec; publish prep.json only after both mirrors are complete."""
import json
from pathlib import Path
import shutil
import time
import hashlib
import kiwipiepy
from kiwipiepy import Kiwi

P = Path('/home/orca/work/qwen-exp/kiwi')
SRC = Path('/home/orca/work/qwen-kiwi-exp/extracted/documents')
GOLD = Path('/home/orca/data/bootcamp-dummynator-scale/golden-dev.jsonl')
if (P/'prep.json').exists():
    raise SystemExit('K-prep already complete')
assert kiwipiepy.__version__ == '0.25.1'
files = sorted(SRC.rglob('*.md'))
assert len(files) == 976
assert not (P/'X').exists() and not (P/'K').exists()
t = time.perf_counter()
kiwi = Kiwi(model_type='cong', num_workers=2)
def segment(line):
    return ' '.join(x.form for x in kiwi.tokenize(line) if x.form.strip())
counts = {'X_bytes':0,'K_bytes':0,'lines':0}
for i, f in enumerate(files, 1):
    rel = f.relative_to(SRC)
    raw = f.read_bytes()
    text = raw.decode('utf-8')
    segmented = ''.join(segment(line.removesuffix('\n').removesuffix('\r')) + ('\n' if line.endswith('\n') else '') for line in text.splitlines(keepends=True))
    assert len(segmented.splitlines()) == len(text.splitlines()), str(rel)
    for name, data in [('X',raw),('K',segmented.encode('utf-8'))]:
        dst = P/name/'documents'/rel
        dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes(data)
        counts[name+'_bytes'] += len(data)
    counts['lines'] += len(text.splitlines())
    if i % 100 == 0: print(i, '/', len(files), flush=True)
qs = [json.loads(l) for l in GOLD.read_text().splitlines() if l.strip()]
assert len(qs) == 100
qout = P/'questions.k.jsonl'
qout.write_text(''.join(json.dumps({**q,'question_k':segment(q['question'])},ensure_ascii=False)+'\n' for q in qs))
meta = {'files':len(files),'source_documents':1062,'questions':len(qs),**counts,'seconds':time.perf_counter()-t,
        'kiwipiepy':kiwipiepy.__version__,'model_type':'cong','golden_sha256':hashlib.sha256(GOLD.read_bytes()).hexdigest(),
        'questions_sha256':hashlib.sha256(qout.read_bytes()).hexdigest(),'line_counts_match':True}
tmp=P/'prep.json.tmp'; tmp.write_text(json.dumps(meta,indent=2)+'\n'); tmp.rename(P/'prep.json')
print(json.dumps(meta),flush=True)
