"""Create fresh index using verified staged mirrors, not another parser pass."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from v2_prep import ROOT, atomic_json, agent_verify

name=sys.argv[1]
assert name in ('kure','bm25-kure','embedding','bm25-embedding')
src=ROOT/'agent-indexes-singleline'/'bm25'
base=ROOT/'agent-indexes-singleline'/name
ms=base/'.autorag'/'minsync'
assert not (base/'.autorag').exists()
start=time.monotonic()
shutil.copytree(src/'.autorag'/'parsed',base/'.autorag'/'parsed')
shutil.copytree(src/'.autorag'/'minsync'/'files',ms/'files')
stage=json.loads((src/'.autorag'/'.minsync-autorag-staging.json').read_text())
for entry in stage['entries'].values():
    entry['outputPath']=entry['outputPath'].replace(str(src),str(base),1)
atomic_json(base/'.autorag'/'.minsync-autorag-staging.json',stage)
cfg=json.loads((src/'config.json').read_text())
cfg['workspacePath']=str(base)
cfg['memoryPath']=str(base/'memory.json')
minsync=cfg['minSync']
dense='embedding' in name
sparse='kure' in name
bm25='bm25' in name
minsync['embedder']={'id':'openai:text-embedding-v4','baseUrl':os.environ.get('V2_EMBED_BASE',''),
                     'dimension':1024,'apiKeyEnv':'QWEN_API_KEY','batchSize':10,'maxConcurrent':1,
                     'maxRetries':1} if dense else {'id':'none'}
native_sparse_url='http://127.0.0.1:'+(ROOT/'kure-server'/'port').read_text().strip() if sparse else ''
minsync['sparse']={'id':'tei:nlpai-lab/KURE-Sparse-nano',
    'baseUrl':os.environ.get('V2_SPARSE_CACHE_BASE',native_sparse_url)} if sparse else {'id':'none'}
minsync['bm25']={'enabled':bm25,'language':'multilingual'}
atomic_json(base/'config.json',cfg)
binary=minsync['binaryPath']
subprocess.run([binary,'init','--embedder',minsync['embedder']['id'],
                '--sparse',minsync['sparse']['id']]+([] if bm25 else ['--no-bm25']),
               cwd=ms,check=True,stdout=subprocess.DEVNULL)
config=ms/'.minsync'/'config.toml'
raw=config.read_text()
import re
raw=re.sub(r'max_chunk_size = \d+', 'max_chunk_size = 4096',raw)
raw=re.sub(r'delimiters = """.*?"""','delimiters = ""',raw,flags=re.S)
raw=raw.replace('heading_context = true','heading_context = false')
if sparse:
    raw=raw.replace('[sparse]\n','[sparse]\nbase_url = "'+minsync['sparse']['baseUrl']+'"\n')
    # Sparse server is shared by both preparations, so allow queued batches.
    raw=raw.replace('timeout_seconds = 60','timeout_seconds = 600')
if dense:
    raw=raw.replace('[embedder]\n','[embedder]\nbase_url = "'+minsync['embedder']['baseUrl']+'"\n')
    raw=raw.replace('dimension = 1\n','dimension = 1024\n')
    raw=raw.replace('batch_size = 64','batch_size = 10',1)
    raw=raw.replace('max_retries = 3','max_retries = 1',1)
    raw=raw.replace('timeout_seconds = 60','timeout_seconds = 600',1)
config.write_text(raw)
with (base/'sync.log').open('w') as log:
    subprocess.run([binary,'sync','--format','json','--progress-file',str(base/'sync.progress.jsonl')],
                   cwd=ms,check=True,stdout=log,stderr=log)
manifest=json.loads((ms/'.minsync'/'manifest.json').read_text())
assert len(manifest['files'])==1428
atomic_json(base/'index-result.json',{'index_ms':round((time.monotonic()-start)*1000),
    'result':{'minsync':{'ok':True,'synced':len(manifest['files'])}}})
if dense:
    # Index relay was only for preparation; queries must be attributed to v2-agent.
    agent_url='http://127.0.0.1:18765/exp:v2-agent/compatible-mode/v1'
    config.write_text(config.read_text().replace(minsync['embedder']['baseUrl'],agent_url))
    minsync['embedder']['baseUrl']=agent_url
    atomic_json(base/'config.json',cfg)
if sparse and minsync['sparse']['baseUrl']!=native_sparse_url:
    config.write_text(config.read_text().replace(minsync['sparse']['baseUrl'],native_sparse_url))
    minsync['sparse']['baseUrl']=native_sparse_url
    atomic_json(base/'config.json',cfg)
shutil.copy2(src/'.autorag'/'refresh-complete.json',base/'.autorag'/'refresh-complete.json')
agent_verify(name)
