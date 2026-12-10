import {settings,type Settings} from './settings.ts';
import {makeServer} from './http.ts';
import {AIRuntime} from './ai.ts';
import {FileService} from './files.ts';
import {extractKnowledge,knowledgeRoutes} from './knowledge.ts';
import {AlphaService} from './alpha.ts';
import {VersionService} from './versions.ts';
import {BetaService} from './beta.ts';
import {InquiryService} from './inquiries.ts';
import {PackageService} from './packages.ts';
import {type Store} from './db.ts';

export function makeApplication(config=settings(),runtimeFactory=(cfg:Settings,db:Store)=>new AIRuntime(cfg,db)){
 let ai!:AIRuntime, files!:FileService,alpha!:AlphaService,versions!:VersionService,beta!:BetaService,inquiries!:InquiryService,packages!:PackageService;
 const base=makeServer(config,db=>{
  ai=runtimeFactory(config,db);
  files=new FileService(db,config,ai.librarian,(row,text,traceId)=>extractKnowledge(db,ai,row,text,traceId),traceId=>alpha.generate(traceId));
  alpha=new AlphaService(db,ai,files);
  versions=new VersionService(db,ai);
  beta=new BetaService(db,ai,versions);
  inquiries=new InquiryService(db,beta,versions);
  packages=new PackageService(db,config,versions);versions.packageLaunch=v=>packages.launch(v);
  return [...files.routes(),...knowledgeRoutes(db),...alpha.routes(),...versions.routes(),...beta.routes(),...inquiries.routes(),...packages.routes()];
 },()=>({ok:true,...ai.status}));
 return {...base,ai,files,alpha,versions,beta,inquiries,packages};
}
