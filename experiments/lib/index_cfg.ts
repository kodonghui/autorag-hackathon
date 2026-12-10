// Fresh local MinSync index with configurable sparse/BM25 settings, based on qwen-prep/scripts/index.ts.
// node index_cfg.ts <documents> <workspace> <result.json> <sparse-id> <bm25-language>
import { pathToFileURL } from 'node:url';
import { resolve, join } from 'node:path';
import { mkdirSync, writeFileSync, existsSync } from 'node:fs';
const [src, root, out, sparse, language] = process.argv.slice(2);
if (!src || !root || !out || !sparse || !language) throw new Error('missing index arguments');
const ws=resolve(root);
if (existsSync(join(ws,'.autorag'))) throw new Error('fresh workspace required');
const {createAutoRAGLite}=await import(pathToFileURL(resolve(process.env.AUTORAG_LITE_MODULE!)).href);
mkdirSync(ws,{recursive:true});
const config={searchPaths:[resolve(src)],workspacePath:ws,memoryPath:join(ws,'memory.json'),languages:['ko','en'],
    minSync:{enabled:true,autoInstall:false,binaryPath:process.env.MINSYNC_BINARY,maxChunkSize:4096,
        embedder:{id:'none'},sparse:{id:sparse},bm25:{enabled:true,language}},
    dupey:{enabled:false},excludeExactDuplicates:false};
const path=join(ws,'config.json');
writeFileSync(path,JSON.stringify(config,null,2));
const lite=createAutoRAGLite({env:{...process.env,AUTORAG_CONFIG:path}});
const t=Date.now(); let result:any, error:any=null;
try {result=await lite.refresh(false,{methods:['minsync']});} catch(e:any){error=e?.name??'Error';}
writeFileSync(out,JSON.stringify({source:src,workspace:ws,index_ms:Date.now()-t,error,result},null,2));
console.log(JSON.stringify({index_ms:Date.now()-t,ok:result?.minsync?.ok,error}));
process.exit(error||!result?.minsync?.ok?1:0);
