import {settings,type Settings} from './settings.ts';
import {makeServer} from './http.ts';
import {AIRuntime} from './ai.ts';
import {FileService} from './files.ts';
import {extractKnowledge,knowledgeRoutes} from './knowledge.ts';
import {AlphaService} from './alpha.ts';
import {type Store} from './db.ts';

export function makeApplication(config=settings(),runtimeFactory=(cfg:Settings,db:Store)=>new AIRuntime(cfg,db)){
 let ai!:AIRuntime, files!:FileService,alpha!:AlphaService;
 const base=makeServer(config,db=>{
  ai=runtimeFactory(config,db);
  files=new FileService(db,config,ai.librarian,(row,text,traceId)=>extractKnowledge(db,ai,row,text,traceId),traceId=>alpha.generate(traceId));
  alpha=new AlphaService(db,ai,files);
  return [...files.routes(),...knowledgeRoutes(db),...alpha.routes()];
 },()=>({ok:true,...ai.status}));
 return {...base,ai,files,alpha};
}
