"""V2 frozen corpus and standard-RAG indexes; no original files modified."""
import argparse
from array import array
from collections import Counter
from pathlib import Path
import hashlib
import json
import math
import os
import time
import subprocess
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta

from g_rag_common import (atomic_json, write_jsonl, read_jsonl, sha256_file,
                          STAGING, Qwen, now, kst)
from g2_bm25 import BM25, tokenize

ROOT = Path('/home/orca/work/qwen-exp/results/V2')
READY = ROOT / '_ready'
INDEX = ROOT / 'indexes'
CHUNKS = ROOT / 'chunks.jsonl'


def signal(name, meta):
    atomic_json(READY / (name + '.done'), meta)


def corpus():
    start = now()
    entries = json.loads(STAGING.read_text())['entries']
    chunks, docs, by_ext, skipped = [], {}, Counter(), []
    for name, entry in sorted(entries.items()):
        text = (STAGING.parent / entry['outputPath']).read_text()
        doc = name.lstrip('/')
        if not text:
            skipped.append(doc)
            continue
        docs[doc] = hashlib.sha256(text.encode()).hexdigest()
        for pos in range(0, len(text), 850):
            chunk = dict(id=len(chunks), doc=doc, start=pos, text=text[pos:pos+1000])
            chunks.append(chunk)
            by_ext[Path(doc).suffix] += 1
            if pos + 1000 >= len(text):
                break
    assert len(docs) == 976 and len(skipped) == 10
    assert len({(c['doc'], c['start']) for c in chunks}) == len(chunks)
    assert max(map(lambda c:len(c['text']), chunks)) <= 1000
    for a,b in zip(chunks,chunks[1:]):
        if a['doc']==b['doc']:
            assert b['start']-a['start']==850 and a['text'][-150:]==b['text'][:150]
    write_jsonl(CHUNKS, chunks)
    meta = dict(parsed_documents=len(entries), nonempty_documents=len(docs),
                excluded_empty=skipped, documents_by_extension=dict(Counter(Path(d).suffix for d in docs)),
                chunks=len(chunks), average_chars=sum(len(c['text']) for c in chunks)/len(chunks),
                chunks_by_extension=dict(by_ext), maximum_chars=max(len(c['text']) for c in chunks),
                maximum_utf8_bytes=max(len(c['text'].encode()) for c in chunks),
                chunk_size=1000, overlap=150, stride=850, chunks_path=str(CHUNKS),
                chunks_sha256=sha256_file(CHUNKS), staging_path=str(STAGING),
                staging_sha256=sha256_file(STAGING), start_kst=kst(start), end_kst=kst(now()))
    atomic_json(READY/'chunks.stats.json',meta)
    atomic_json(READY/'parsed.sha256.json',docs)
    signal('chunks',meta)
    print('chunks', len(chunks), 'documents',len(docs),flush=True)


def bm25(name):
    start=now()
    chunks=read_jsonl(CHUNKS)
    if name=='bm25-kiwi':
        from g2k_bm25 import KiwiTokenizer
        tokenizer=KiwiTokenizer()
    else:
        tokenizer=tokenize
    bm=BM25(chunks,tokenizer)
    path=INDEX/(name+'.json')
    atomic_json(path,dict(postings=bm.postings,n=bm.n,avgdl=bm.avgdl,norm=bm.norm,idf=bm.idf))
    saved=json.loads(path.read_text())
    assert len(saved['norm'])==len(chunks) and saved['postings']=={k:[list(v) for v in vs] for k,vs in bm.postings.items()}
    meta=dict(path=str(path),sha256=sha256_file(path),chunks_sha256=sha256_file(CHUNKS),
              chunks=len(chunks),tokenizer=name,kiwi_version=getattr(tokenizer,'version',None),
              k1=1.5,b=.75,vocabulary=len(bm.postings),avgdl=bm.avgdl,start_kst=kst(start),end_kst=kst(now()))
    signal('index-'+name,meta)
    print(name, len(chunks),flush=True)

@contextmanager
def lease():
    directory=Path('/home/orca/work/qwen-exp/agent-demo-slots')
    end=datetime(2026,12,10,17,10,tzinfo=timezone(timedelta(hours=9))).timestamp()
    path=None
    log=ROOT/'agent-demo-slot-events.jsonl'
    def event(kind,path):
        data=json.dumps(dict(event=kind,slot=int(path.name),pid=os.getpid(),caller='v2-prep',at=kst(now())))+'\n'
        fd=os.open(log,os.O_CREAT|os.O_APPEND|os.O_WRONLY,0o600)
        try:os.write(fd,data.encode())
        finally:os.close(fd)
    ctrl=READY/'lease-control.json'
    while ctrl.exists() or time.time()<end:
        config=json.loads(ctrl.read_text()) if ctrl.exists() else {'total':100,'recording_reserved':2,'worker_max':60}
        limit=max(1,int(config['total'])-int(config.get('recording_reserved',2)))
        for i in range(limit):
            candidate=directory/str(i)
            try:
                fd=os.open(candidate,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
            except FileExistsError:
                continue
            with os.fdopen(fd,'w') as f:
                json.dump(dict(pid=os.getpid(),caller='v2-prep',at=kst(now())),f)
            path=candidate
            event('acquire',path)
            break
        if path: break
        time.sleep(.5)
    try:
        yield
    finally:
        if path:
            event('release',path)
            path.unlink()

def report_cost():
    result=json.loads(subprocess.check_output(['python3','/home/orca/work/qwen-usage/report.py','--live-only','--json']))
    return result['by_caller'].get('exp:v2-prep',{}).get('estimated_usd','0')

class PrepQwen(Qwen):
    def _request(self,*args,**kwargs):
        if float(report_cost())>=3:
            raise RuntimeError('V2 PREP budget stop')
        with lease():
            return super()._request(*args,**kwargs)

def dense():
    start=now()
    chunks=read_jsonl(CHUNKS)
    client=PrepQwen('v2-prep',ROOT/'PREP')
    client.emb_cache=ROOT/'cache'/'emb-v2'
    path=INDEX/'vectors.f32'
    try:
        tmp=path.with_suffix('.tmp')
        with tmp.open('wb') as f:
            for i in range(0,len(chunks),10):
                batch=chunks[i:i+10]
                vectors=client.embed([c['text'] for c in batch])
                for c,v in zip(batch,vectors):
                    assert len(v)==1024 and all(math.isfinite(x) for x in v) and any(v)
                    array('f',v).tofile(f)
                if i%100==0:print('embedding',i+len(batch),'/',len(chunks),flush=True)
        assert tmp.stat().st_size==len(chunks)*1024*4
        os.replace(tmp,path)
        meta=dict(path=str(path),sha256=sha256_file(path),chunks_sha256=sha256_file(CHUNKS),
                  chunks=len(chunks),model='text-embedding-v4',dimensions=1024,
                  vector_format='native float32, JSONL row order',estimated_usd=report_cost(),
                  start_kst=kst(start),end_kst=kst(now()))
        signal('index-embedding',meta)
    finally:
        client.finish('embedding-index',start)

def agent_verify(name):
    import tomllib
    ws=ROOT/'agent-indexes-singleline'/name
    kiwi=name=='bm25-kiwi'
    src=ROOT/('agent-chunks-kiwi-singleline' if kiwi else 'agent-chunks-singleline')
    ms=ws/'.autorag'/'minsync'
    stage=json.loads((ws/'.autorag'/' .minsync-autorag-staging.json'.strip()).read_text())['entries']
    config_file=ms/'.minsync'/'config.toml'
    config=tomllib.loads(config_file.read_text())
    result=json.loads((ws/'index-result.json').read_text())
    chunk_rows=read_jsonl(CHUNKS)
    assert len(stage)==len(chunk_rows)==result['result']['minsync']['synced']
    assert all((src/k.lstrip('/')).read_bytes()==Path(v['outputPath']).read_bytes() for k,v in stage.items())
    if not kiwi:
        assert all((src/c['doc']/f"chunk-{c['id']:06d}.md").read_text()==singleline(c['text']) for c in chunk_rows)
    max_bytes=max((src/c['doc']/f"chunk-{c['id']:06d}.md").stat().st_size for c in chunk_rows)
    assert max_bytes<config['chunker']['options']['max_chunk_size']
    binary='/home/orca/work/qwen-prep/tools/bin/minsync'
    verify=json.loads(subprocess.check_output([binary,'verify','--format','json','--all'],cwd=ms))
    assert verify['all_passed']
    manifest=json.loads((ms/'.minsync'/'manifest.json').read_text())
    assert len(manifest['files'])==len(chunk_rows)
    table=ms/'.minsync'/'store'/'documents.lance'
    counts=json.loads(subprocess.check_output(['/home/orca/work/qwen-kiwi-exp/.venv/bin/python','-B','-c',
       'import lance,json,sys; x=lance.dataset(sys.argv[1]).to_table(columns=["id","path"]).to_pylist(); print(json.dumps({"rows":len(x),"unique_doc_ids":len({r["id"] for r in x}),"unique_paths":len({r["path"] for r in x})}))',str(table)]))
    assert all(n==len(chunk_rows) for n in counts.values()), counts
    assert config['chunker']['options']['heading_context']==False and config['chunker']['options']['delimiters']==''
    meta=dict(workspace=str(ws),ws=str(ws),path=str(ms),config=str(ws/'config.json'),
              source=str(src/'documents'),chunks_map=str(ROOT/('agent-chunks-kiwi-singleline-map.json' if kiwi else 'agent-chunks-singleline-map.json')),
              chunks_sha256=sha256_file(CHUNKS),chunks=len(chunk_rows),source_documents=976,
              mirror_exact=True,kiwi_tokens=kiwi,max_utf8_bytes=max_bytes,agent_max_chunk_size=config['chunker']['options']['max_chunk_size'],
              normalization='CR/LF each replaced by one space; original ID/offset retained',lance_count=counts,
              verify=verify,retrievers=dict(embedder=config['embedder']['id'],sparse=config['sparse']['id'],
                                             bm25=config['bm25']['enabled']),
              index_ms=result['index_ms'],completed_kst=kst(now()))
    signal('index-agent-'+name,meta)
    print('agent verified',name,flush=True)

def singleline(text):
    return text.replace('\r',' ').replace('\n',' ')

def agent_materialize():
    src=ROOT/'agent-chunks'
    mapping={}
    for c in read_jsonl(CHUNKS):
        path=src/c['doc']/f"chunk-{c['id']:06d}.md"
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(c['text'].encode())
        mapping[str(path)]={k:c[k] for k in ('id','doc','start')}
    atomic_json(ROOT/'agent-chunks-map.json',mapping)

def agent_singleline():
    for name in ['agent-chunks','agent-chunks-kiwi']:
        old=ROOT/name
        new=ROOT/(name+'-singleline')
        mapping={}
        for c in read_jsonl(CHUNKS):
            src=old/c['doc']/f"chunk-{c['id']:06d}.md"
            dst=new/c['doc']/src.name
            dst.parent.mkdir(parents=True,exist_ok=True)
            raw=src.read_bytes().decode('utf-8')
            dst.write_bytes(singleline(raw).encode())
            mapping[str(dst)]={k:c[k] for k in ('id','doc','start')}
        atomic_json(ROOT/(name+'-singleline-map.json'),mapping)
    atomic_json(READY/'agent-singleline.notes.json',dict(
        approved_kst='2026-12-10 16:54 KST',normalization='Agent 입력만 CR/LF 각각 한 글자 공백으로 치환, 원문 청크 ID/시작 위치 유지. 일반 RAG는 원문 줄바꿈 그대로.',
        chunker={'id':'line-cdc','delimiters':'','heading_context':False,'max_chunk_size':4096},
        prior_rows=2141,expected_rows=1428,
        evidence=['agent-singleline-probe-sync.json','agent-singleline-probe-count.json'],
        note='Kiwi 사본은 줄별 형태소 토큰화 후 CR/LF 치환, 첫 질의만 Kiwi 적용; 하위 질의 미적용.'))

def agent_alias(name):
    assert name in ('kure','embedding')
    parent='bm25-'+name
    meta=json.loads((READY/('index-agent-'+parent+'.done')).read_text())
    assert meta['lance_count']=={'rows':1428,'unique_doc_ids':1428,'unique_paths':1428}
    cfg=json.loads(Path(meta['config']).read_text())
    cfg['minSync']['bm25']['enabled']=False
    path=Path(meta['workspace'])/('config-'+name+'.json')
    atomic_json(path,cfg)
    meta.update(config=str(path),logical_retriever=name,physical_index=parent,
                completed_kst=kst(now()),retrievers=dict(meta['retrievers'],bm25=False),
                shared_store_note='BM25 remains physically indexed but is disabled in the Agent config; native query mode sparse/vector selects only the intended retriever.')
    signal('index-agent-'+name,meta)
    print('shared Agent index',name,'->',parent,flush=True)

def agent_kiwi():
    import kiwipiepy
    assert kiwipiepy.__version__=='0.25.1'
    kiwi=kiwipiepy.Kiwi(model_type='cong',num_workers=2)
    src=ROOT/'agent-chunks-kiwi'
    mapping={}
    for c in read_jsonl(CHUNKS):
        text=c['text']
        segmented=''.join(' '.join(x.form for x in kiwi.tokenize(line.removesuffix('\n').removesuffix('\r')) if x.form.strip())+
                          ('\n' if line.endswith('\n') else '') for line in text.splitlines(keepends=True))
        p=src/c['doc']/f"chunk-{c['id']:06d}.md"
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(segmented.encode())
        mapping[str(p)]={k:c[k] for k in ('id','doc','start')}
    atomic_json(ROOT/'agent-chunks-kiwi-map.json',mapping)
    (READY/'index-agent-bm25-kiwi.unsupported').unlink(missing_ok=True)
    atomic_json(READY/'agent-bm25-kiwi.notes.json',dict(
        decision='2026-12-10 coordinator: use R4-K Kiwi token copy of shared chunks',
        tokenizer='Kiwi 0.25.1 cong per line, same token forms as kiwi_prep.py',
        limitations='Agent-generated subqueries are not tokenized by Kiwi; native MinSync multilingual BM25 on Kiwi token copies, not native Kiwi tokenizer.',
        original_chunks_sha256=sha256_file(CHUNKS)))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('phase',choices=['chunks','bm25','bm25-kiwi','embedding','agent-verify','agent-kiwi','agent-singleline','agent-alias','agent-materialize'])
    p.add_argument('name',nargs='?')
    a=p.parse_args()
    READY.mkdir(parents=True,exist_ok=True)
    INDEX.mkdir(parents=True,exist_ok=True)
    if a.phase=='chunks':
        corpus()
    elif a.phase=='embedding':
        dense()
    elif a.phase=='agent-verify':
        agent_verify(a.name)
    elif a.phase=='agent-kiwi':
        agent_kiwi()
    elif a.phase=='agent-singleline':
        agent_singleline()
    elif a.phase=='agent-alias':
        agent_alias(a.name)
    elif a.phase=='agent-materialize':
        agent_materialize()
    else:
        bm25(a.phase)
