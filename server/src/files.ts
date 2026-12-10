import Busboy from 'busboy';
import {type IncomingMessage} from 'node:http';
import {basename,extname,join} from 'node:path';
import {mkdir,readFile,writeFile,unlink} from 'node:fs/promises';
import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {fileURLToPath} from 'node:url';
import {type Settings} from './settings.ts';
import {CASE,now,uid,type Row,Store} from './db.ts';
import {SUPPORTED_EXTENSIONS,Librarian,type CorpusDocument,type Scope} from './autorag.ts';
import {redact} from './privacy.ts';
import {bad,fail,missing,locked,type Route} from './http.ts';
export const fileDTO=(r:Row)=>({id:r.id,name:r.name,type:r.type,stage:r.stage,status:r.status,...(r.error?{error:r.error}:{})});
const exec=promisify(execFile);
const maxFileSize=30*1024*1024;
export async function parseMasked(path:string,type:string):Promise<string>{
  const {stdout}=await exec('python3',[fileURLToPath(new URL('../scripts/parse-file.py',import.meta.url)),path,type],{timeout:30_000,maxBuffer:8*1024*1024});
  const text=redact(stdout.trim());
  if(!text)throw new Error('empty file');
  return text;
}
type Upload={name:string;content:Buffer};
async function multipart(req:IncomingMessage):Promise<Upload[]>{
  return new Promise((resolve,reject)=>{
    const files:Upload[]=[];let invalid=false;
    let bb:ReturnType<typeof Busboy>;
    try{bb=Busboy({headers:req.headers,defParamCharset:'utf8',limits:{files:50,fileSize:maxFileSize,fields:10,parts:60}});}catch{try{bad()}catch(e){reject(e)}return;}
    bb.on('file',(field,stream,info)=>{
      if(!['files','files[]'].includes(field)){invalid=true;stream.resume();return;}
      const name=redact(basename((info.filename??'').replace(/\\/g,'/'))).slice(0,250);
      const chunks:Buffer[]=[];
      stream.on('data',c=>chunks.push(c));stream.on('limit',()=>invalid=true);
      stream.on('error',()=>invalid=true);
      stream.on('end',()=>{if(name)files.push({name,content:Buffer.concat(chunks)});});
    });
    bb.on('filesLimit',()=>invalid=true);bb.on('partsLimit',()=>invalid=true);
    bb.on('error',()=>{try{bad()}catch(e){reject(e)}});
    bb.on('close',()=>{if(invalid||!files.length){try{bad()}catch(e){reject(e)}}else resolve(files);});
    req.pipe(bb);
  });
}
export type ExtractFile=(row:Row,text:string,traceId:string)=>Promise<void>;
export class FileService {
  readonly db:Store;readonly config:Settings;readonly lib:Librarian;readonly extract:ExtractFile;readonly finishDraft:(traceId:string)=>Promise<unknown>;
  running:Promise<void>|null=null;
  constructor(db:Store,config:Settings,lib:Librarian,extract:ExtractFile,finishDraft:(traceId:string)=>Promise<unknown>){this.db=db;this.config=config;this.lib=lib;this.extract=extract;this.finishDraft=finishDraft;}
  raw(id:string){return join(this.config.data,'raw',id);}
  masked(id:string){return join(this.config.data,'masked',id+'.md');}
  rows(){return this.db.all('SELECT * FROM files WHERE case_id=? ORDER BY uploaded_at,id',CASE);}
  list(){return this.rows().map(fileDTO);}
  async upload(req:IncomingMessage){
    const check=()=>{const c=this.db.case();if(c.collectionClosed)fail(409,'COLLECTION_CLOSED');if(c.status!=='collecting')locked();};
    check();
    const inputs=await multipart(req);
    check();
    await mkdir(join(this.config.data,'raw'),{recursive:true,mode:0o700});
    const accepted:Row[]=[],rejected:{name:string;reason:string}[]=[];
    const staged:{id:string;name:string;type:string}[]=[];
    try{
      for(const f of inputs){
        const ext=extname(f.name).toLowerCase();
        if(!SUPPORTED_EXTENSIONS.has(ext)){rejected.push({name:f.name,reason:'unsupported_type'});continue;}
        const id=uid();await writeFile(this.raw(id),f.content,{mode:0o600});staged.push({id,name:f.name,type:ext.slice(1)});
      }
      check();
      this.db.tx(()=>{for(const {id,name,type} of staged){
        this.db.run('INSERT INTO files(id,case_id,name,type,uploaded_at) VALUES(?,?,?,?,?)',id,CASE,name,type,now());
        accepted.push(fileDTO(this.db.get('SELECT * FROM files WHERE id=?',id)!));
      }});
    }catch(e){await Promise.all(staged.map(f=>unlink(this.raw(f.id)).catch(()=>{})));throw e;}
    return {accepted,rejected};
  }
  async documents():Promise<CorpusDocument[]>{
    const docs:CorpusDocument[]=[];
    for(const f of this.rows()){
      if(f.masked_text_path)docs.push({id:f.id,file:f.name,text:await readFile(f.masked_text_path,'utf8')});
    }
    return docs;
  }
  async workScope():Promise<Scope>{
    const row=this.db.get("SELECT * FROM rag_indexes WHERE case_id=? AND scope='work' AND version=0",CASE);
    if(row?.status!=='ready')fail(503,'AI_UNAVAILABLE','작업본 색인이 준비되지 않았습니다.');
    return this.lib.resume(row!.agent_index_ref,await this.documents());
  }
  close(traceId:string){
    if(this.db.case().collectionClosed)fail(409,'COLLECTION_CLOSED');
    if(!this.rows().length)bad();
    if(!this.config.qwenKey)fail(503,'AI_UNAVAILABLE','Qwen 설정이 없습니다.');
    this.db.run("UPDATE cases SET collection_closed=1,status='processing' WHERE id=?",CASE);
    this.launch(this.rows().map(r=>r.id),traceId);
    return {status:'processing',files:this.list()};
  }
  retry(id:string,traceId:string){
    const row=this.db.get('SELECT * FROM files WHERE case_id=? AND id=?',CASE,id);
    if(!row)return missing();
    if(this.running||row.status!=='failed'||!this.db.case().collectionClosed)fail(409,'INVALID_STATE');
    if(!this.config.qwenKey)fail(503,'AI_UNAVAILABLE','Qwen 설정이 없습니다.');
    const c=this.db.case();if(c.status==='pending'||c.status==='approved')locked();
    this.db.run("UPDATE cases SET status='processing' WHERE id=?",CASE);
    this.db.run("UPDATE files SET status='processing',error=NULL WHERE id=?",id);
    this.launch([id],traceId);
    return fileDTO(this.db.get('SELECT * FROM files WHERE id=?',id)!);
  }
  private launch(ids:string[],traceId:string){
    this.running=this.process(ids,traceId).catch(()=>{
      for(const id of ids)this.db.run("UPDATE files SET status='failed',error='처리 오류' WHERE id=? AND status='processing'",id);
      console.error(JSON.stringify({traceId,code:'FILE_PROCESS_FAILED'}));
    }).finally(()=>{this.running=null});
  }
  private async process(ids:string[],traceId:string){
    const targets=this.rows().filter(r=>ids.includes(r.id));
    await mkdir(join(this.config.data,'masked'),{recursive:true,mode:0o700});
    await Promise.all(targets.map(async r=>{
      this.db.run("UPDATE files SET status='processing',error=NULL WHERE id=?",r.id);
      try{
        // DEC-027: every retry passes through masking again. If the original
        // was already safely deleted after indexing, re-mask the retained text.
        let text:string;
        try{await readFile(this.raw(r.id));text=await parseMasked(this.raw(r.id),r.type);}
        catch(e){
         if((e as NodeJS.ErrnoException).code!=='ENOENT'||!r.masked_text_path)throw e;
         text=redact(await readFile(r.masked_text_path,'utf8'));
        }
        await writeFile(this.masked(r.id),text,{mode:0o600});
        this.db.run("UPDATE files SET stage='masked',masked_text_path=? WHERE id=?",this.masked(r.id),r.id);
      }catch{this.db.run("UPDATE files SET status='failed',error='파일 파싱 또는 마스킹 실패' WHERE id=?",r.id);}
    }));
    const candidates=this.rows().filter(r=>ids.includes(r.id)&&r.status==='processing');
    const docs=await this.documents();
    if(docs.length&&!candidates.every(r=>r.stage==='indexed'||r.stage==='extracted')){
      const indexId=CASE+':work';const start=Date.now();
      this.db.run("INSERT INTO rag_indexes(id,case_id,scope,version,status,agent_index_ref,created_at) VALUES(?,?,'work',0,'building','pending',?) ON CONFLICT(id) DO UPDATE SET status='building',attempt=attempt+1,error=NULL",indexId,CASE,now());
      try{
        const scope=await this.lib.scope('case-1-work',docs);
        this.db.tx(()=>{
          this.db.run("UPDATE rag_indexes SET status='ready',agent_index_ref=?,doc_count=?,build_ms=?,ready_at=? WHERE id=?",scope.root,docs.length,Date.now()-start,now(),indexId);
          this.db.run('UPDATE cases SET work_index_id=? WHERE id=?',indexId,CASE);
          for(const r of candidates)if(r.stage==='masked')this.db.run("UPDATE files SET stage='indexed' WHERE id=?",r.id);
        });
        // Raw is removed only after the masked index successfully becomes ready.
        await Promise.all(candidates.map(r=>unlink(this.raw(r.id)).catch(e=>{if(e.code!=='ENOENT')throw e;})));
      }catch{
        this.db.run("UPDATE rag_indexes SET status='failed',error='색인 생성 실패',build_ms=? WHERE id=?",Date.now()-start,indexId);
        for(const r of candidates)this.db.run("UPDATE files SET status='failed',error='색인 생성 실패' WHERE id=?",r.id);
        return;
      }
    }
    // Extract in bounded batches; failed attempts preserve the same file row.
    const indexed=this.rows().filter(r=>ids.includes(r.id)&&r.status==='processing'&&r.stage==='indexed');
    for(let i=0;i<indexed.length;i+=4)await Promise.all(indexed.slice(i,i+4).map(async r=>{
      try{await this.extract(r,await readFile(r.masked_text_path,'utf8'),traceId);
        this.db.run("UPDATE files SET stage='extracted',status='done',error=NULL WHERE id=?",r.id);}
      catch{this.db.run("UPDATE files SET status='failed',error='지식 추출 실패' WHERE id=?",r.id);}
    }));
    if(this.rows().every(r=>r.status==='done')){
      try{await this.finishDraft(traceId);}
      finally{this.db.run("UPDATE cases SET status='draft' WHERE id=? AND status='processing'",CASE);}
    }
  }
  routes():Route[]{
    const base='/api/cases/:caseId';
    return [
      {method:'POST',path:base+'/files',roles:'A',handle:c=>this.upload(c.req)},
      {method:'GET',path:base+'/files',roles:'AC',handle:()=>this.list()},
      {method:'POST',path:base+'/collect/close',roles:'A',handle:c=>this.close(c.traceId)},
      {method:'POST',path:base+'/files/:fileId/retry',roles:'A',handle:c=>this.retry(c.params.fileId,c.traceId)},
    ];
  }
}
