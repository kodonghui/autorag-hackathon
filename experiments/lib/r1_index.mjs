// R1: fresh AutoRAG Lite->MinSync index, identical inputs and chunk/sparse/BM25
// options to bootcamp1062's index.ts plus the configured Qwen dense embedder.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { pathToFileURL } from 'node:url';

const [root, outDir] = process.argv.slice(2).map(p => resolve(p));
const source = '/home/orca/data/bootcamp-dummynator-scale/documents';
const relay = JSON.parse(readFileSync(join(outDir, 'embedding-relay.json'), 'utf8'));
const config = {
  searchPaths: [source], workspacePath: root, memoryPath: join(root, 'memory.json'),
  languages: ['ko', 'en'],
  minSync: { enabled: true, autoInstall: false, maxChunkSize: 4096,
    binaryPath: process.env.MINSYNC_BINARY,
    embedder: {id:'openai:text-embedding-v4', baseUrl: relay.baseUrl, apiKeyEnv:'QWEN_API_KEY', dimension:1024},
    sparse: {id:'native:nlpai-lab/KURE-Sparse-nano'}, bm25: {enabled:true, language:'multilingual'} },
  dupey: {enabled:false}, excludeExactDuplicates:false,
};
mkdirSync(root, {recursive:true});
writeFileSync(join(root, 'config.json'), JSON.stringify(config,null,2));
const {createAutoRAGLite} = await import(pathToFileURL(resolve(process.env.AUTORAG_LITE_MODULE)).href);
const lite = createAutoRAGLite({env: {...process.env, AUTORAG_CONFIG:join(root,'config.json')}});
const t0 = Date.now();
let result, error = null;
try { result = await lite.refresh(false,{methods:['minsync']}); }
catch(e) { error = String(e?.name ?? 'Error'); }
const scrub = x => typeof x === 'string' ? x.replaceAll(process.env.QWEN_API_KEY ?? '\u0000','[SECRET]') : Array.isArray(x) ? x.map(scrub) : x && typeof x==='object' ? Object.fromEntries(Object.entries(x).map(([k,v])=>[k,scrub(v)])) : x;
const output = {source, workspace:root, started:new Date(t0).toISOString(), ended:new Date().toISOString(), index_ms:Date.now()-t0,error,result:scrub(result)};
writeFileSync(join(outDir,'index-result.json'),JSON.stringify(output,null,2));
console.log(JSON.stringify({index_ms:output.index_ms,ok:result?.minsync?.ok,error}));
process.exit(error || !result?.minsync?.ok ? 1:0);
