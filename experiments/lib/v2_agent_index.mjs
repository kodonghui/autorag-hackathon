// Fresh workspace only; source chunks have already been parsed in v1.
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { resolve, join } from 'node:path';
import { pathToFileURL } from 'node:url';
const base='/home/orca/work/qwen-exp/results/V2';
const name=process.argv[2];
if (!['bm25','kure','bm25-kure','embedding','bm25-embedding','bm25-kiwi'].includes(name)) throw new Error('unknown index');
const src=join(base,name.endsWith('kiwi')?'agent-chunks-kiwi-singleline':'agent-chunks-singleline','documents');
const ws=join(base,'agent-indexes-singleline',name);
if (existsSync(join(ws,'.autorag'))) throw new Error('fresh workspace required');
const dense=name.includes('embedding'), sparse=name.includes('kure');
mkdirSync(ws,{recursive:true});
const minSync={enabled:true,autoInstall:false,binaryPath:process.env.MINSYNC_BINARY,maxChunkSize:4096,
  embedder:dense?{id:'openai:text-embedding-v4',baseUrl:process.env.V2_EMBED_BASE,apiKeyEnv:'QWEN_API_KEY',dimension:1024,batchSize:10,maxConcurrent:1,maxRetries:1}:{id:'none'},
  sparse:{id:sparse?'native:nlpai-lab/KURE-Sparse-nano':'none'},
  bm25:{enabled:name.includes('bm25'),language:'multilingual'}};
const config={searchPaths:[src],workspacePath:ws,memoryPath:join(ws,'memory.json'),languages:['ko','en'],minSync,
  dupey:{enabled:false},excludeExactDuplicates:false,visualParse:false};
const path=join(ws,'config.json');
writeFileSync(path,JSON.stringify(config,null,2));
const ms=join(ws,'.autorag','minsync');
mkdirSync(ms,{recursive:true});
execFileSync(minSync.binaryPath,['init','--embedder',minSync.embedder.id,'--sparse',minSync.sparse.id,
  ...(minSync.bm25.enabled?[]:['--no-bm25'])],{cwd:ms,stdio:'ignore'});
const mConfig=join(ms,'.minsync','config.toml');
const raw=readFileSync(mConfig,'utf8').replace(/delimiters = """[\s\S]*?"""/,'delimiters = ""')
  .replace('heading_context = true','heading_context = false').replace(/max_chunk_size = \d+/,'max_chunk_size = 4096');
writeFileSync(mConfig,raw);
const {createAutoRAGLite}=await import(pathToFileURL(resolve(process.env.AUTORAG_LITE_MODULE)).href);
const lite=createAutoRAGLite({env:{...process.env,AUTORAG_CONFIG:path}});
const start=Date.now();
const result=await lite.refresh(false,{methods:['minsync']});
const safe=JSON.stringify({index_ms:Date.now()-start,result},null,2).split(process.env.QWEN_API_KEY||'__NO_KEY__').join('[SECRET]');
writeFileSync(join(ws,'index-result.json'),safe);
if(!result?.minsync?.ok) process.exit(1);
