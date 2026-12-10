import {mkdtempSync,rmSync,mkdirSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {makeApplication} from '../src/app.ts';
import {settings} from '../src/settings.ts';
import assert from 'node:assert/strict';
const dir=mkdtempSync(join(tmpdir(),'handoff-graph-export-'));
const app=makeApplication({...settings({}),data:dir});
const out=resolve(process.argv[2]??fileURLToPath(new URL('../../docs/10-wbs/graphs',import.meta.url)));
const expected={
 alpha:['read_knowledge','compare_candidates','write_draft','search_materials','make_question','apply_reply'],
 beta:['classify_scope','search_approved','read_knowledge','decide_unknown','compose_answer','compose_inquiry'],
};
try{
 mkdirSync(out,{recursive:true});
 for(const name of ['alpha','beta'] as const){
  const graph=await app[name].graph.getGraphAsync();
  const actual=Object.keys(graph.nodes).filter(x=>x!=='__start__'&&x!=='__end__');
  assert.deepEqual([...actual].sort(),[...expected[name]].sort());
  const mermaid=graph.drawMermaid();
  for(const node of actual)assert(mermaid.includes(node));
  writeFileSync(join(out,name+'.mmd'),mermaid+'\n');
  console.log(JSON.stringify({graph:name,nodes:actual.length,edges:graph.edges.length,path:join(out,name+'.mmd')}));
 }
}finally{app.db.db.close();rmSync(dir,{recursive:true,force:true});}
