import { createServer, type IncomingMessage, type ServerResponse } from 'node:http';
import { createReadStream, statSync } from 'node:fs';
import { resolve, extname, sep } from 'node:path';
import { ServiceError } from './errors.ts';
import { Store, CASE, uid } from './db.ts';
import { settings, type Settings } from './settings.ts';
export type Context = { req:IncomingMessage; res:ServerResponse; role:string; params:Record<string,string>; url:URL; traceId:string; db:Store; config:Settings };
export type Route = { method:string; path:string; roles:string; handle:(ctx:Context)=>unknown|Promise<unknown> };
export const fail = (status:number,code:string,message='요청을 처리할 수 없습니다',items?:string[]):never => {throw new ServiceError(status,code,message,items)};
export const missing = ():never => fail(404,'NOT_FOUND');
export const bad = ():never => fail(400,'BAD_REQUEST');
export const locked = ():never => fail(409,'LOCKED','승인 대기 또는 승인 완료 상태입니다.');
export const json = async (req:IncomingMessage):Promise<Record<string,any>> => {
  const chunks:Buffer[]=[]; let length=0;
  for await(const chunk of req){ length+=chunk.length; if(length>1024*1024) bad(); chunks.push(chunk); }
  try {const result=JSON.parse(Buffer.concat(chunks).toString()); if(!result||Array.isArray(result)||typeof result!=='object') bad(); return result;} catch {return bad();}
};
export function makeServer(config=settings(), additional:Route[]|((db:Store)=>Route[])=[], health=()=>({ok:true,qwen:'failed',autorag:'failed'})) {
  const db=new Store(config.data);
  const routes:Route[]=[{method:'GET',path:'/api/health',roles:'ABC',handle:health},{method:'GET',path:'/api/cases/:caseId',roles:'ABC',handle:()=>db.case()},...(typeof additional==='function'?additional(db):additional)]; 
  const server=createServer(async(req,res)=>{
    const traceId=uid(); res.setHeader('X-Trace-Id',traceId);
    try {
      const url=new URL(req.url??'/', 'http://localhost');
      if (!url.pathname.startsWith('/api/')) {
        if(req.method!=='GET') missing();
        const file=resolve(config.web,'.'+decodeURIComponent(url.pathname));
        const candidate=file.startsWith(config.web+sep)&&extname(file)?file:resolve(config.web,'index.html');
        if(!candidate.startsWith(config.web+sep)||!statSync(candidate).isFile()) missing();
        const mime:Record<string,string>={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json','.svg':'image/svg+xml','.png':'image/png'};
        res.setHeader('Content-Type',mime[extname(candidate)]??'application/octet-stream'); createReadStream(candidate).pipe(res); return;
      }
      const role=req.headers['x-role']; if(!role) bad(); if(typeof role!=='string'||!['A','B','C'].includes(role)) fail(403,'FORBIDDEN_ROLE');
      const segments=url.pathname.split('/').map(decodeURIComponent);
      if(segments[2]==='cases'&&segments[3]!==CASE) missing();
      for(const r of routes){
        const pattern=r.path.split('/'); if(req.method!==r.method||segments.length!==pattern.length) continue;
        const params:Record<string,string>={};
        if(!pattern.every((p,i)=>p.startsWith(':')?(params[p.slice(1)]=segments[i],true):p===segments[i])) continue;
        if(!r.roles.includes(role as string)) fail(403,'FORBIDDEN_ROLE');
        const result=await r.handle({req,res,role:role as string,params,url,traceId,db,config});
        if(!res.writableEnded){res.setHeader('Content-Type','application/json; charset=utf-8');res.end(JSON.stringify(result));} return;
      }
      missing();
    }catch(e){
      const err=e instanceof ServiceError?e:new ServiceError(500,'INTERNAL_ERROR','서버 처리 오류');
      console.error(JSON.stringify({traceId,status:err.status,code:err.code}));
      if(!res.headersSent){res.statusCode=err.status;res.setHeader('Content-Type','application/json; charset=utf-8');res.end(JSON.stringify({error:{code:err.code,message:err.message},...(err.items?{items:err.items}:{})}));}else res.destroy();
    }
  });
  server.on('close',()=>db.db.close());
  return {server,db};
}
