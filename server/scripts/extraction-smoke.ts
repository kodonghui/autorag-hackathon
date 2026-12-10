import {Store,uid} from '../src/db.ts';
import {AIRuntime} from '../src/ai.ts';
import {settings} from '../src/settings.ts';
import {parseMasked} from '../src/files.ts';
import {extractKnowledge,rowsFor,candidates} from '../src/knowledge.ts';
import {join} from 'node:path';
import {readFile} from 'node:fs/promises';
const cfg=settings(), db=new Store(cfg.data), ai=new AIRuntime(cfg,db);
const trace=uid();
const sources=['PJ-018_총판견적_v1.xlsx','PJ-018_변경협의_v2.eml','PJ-018_변경회의록_최종.docx','PJ-018_발주서_최종.xlsx'];
await Promise.all(sources.map(async name=>{
 try{
 const text=await parseMasked(join(cfg.corpus,'documents','PJ-018',name),name.split('.').at(-1)!);
 await extractKnowledge(db,ai,{id:uid(),name},text,trace);
 console.log(JSON.stringify({file:name,ok:true}));
 }catch {console.log(JSON.stringify({file:name,ok:false}));process.exitCode=1;}
}));
const q=candidates(rowsFor(db,0,'quantity')),cost=candidates(rowsFor(db,0,'unit_cost'));
const fixed=(await readFile(process.env.KNOWLEDGE_TABLE??'/home/orca/work/qwen-prep/kt-bootcamp-v2/rows.pj018.jsonl','utf8')).trim().split('\n').map(l=>JSON.parse(l));
const reference=fixed.find(r=>r.item==='장비 수량'&&r.previous_value==='5'&&r.status==='확정');
console.log(JSON.stringify({trace,quantity:q.latest&&{value:q.latest.value,previous:q.latest.previous_value,date:q.latest.decided_date,source:q.latest.source_file},quantityConflict:q.conflict,unitCost:cost.latest&&{value:cost.latest.value,source:cost.latest.source_file},quantityMatches:q.latest?.value===reference.value&&q.latest?.previous_value===reference.previous_value}));
await ai.flush();db.db.close();
