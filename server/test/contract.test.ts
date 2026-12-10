import test from 'node:test';import assert from 'node:assert/strict';
import {contract,validate} from './contract.ts';
test('all API-01–27 named response examples validate against their declared schemas',()=>{
 let operations=0,examples=0;const problems:string[]=[];
 for(const ops of Object.values(contract.paths) as Record<string,any>[]){
  for(const op of Object.values(ops)){
   operations++;
   for(const [status,response] of Object.entries(op.responses) as [string,any][]){
    for(const [mime,content] of Object.entries(response.content??{}) as [string,any][]){
     for(const [name,example] of Object.entries(content.examples??{}) as [string,any][]){
      if(!Object.hasOwn(example,'value'))continue;
      examples++;
      const errors=validate(content.schema,example.value);
      if(errors.length)problems.push(op.operationId+' '+status+' '+mime+' '+name+': '+errors.join('; '));
     }
    }
   }
  }
 }
 assert.equal(operations,27);
 assert(examples>100);
 assert.deepEqual(problems,[]);
 console.log(JSON.stringify({operations,namedExamples:examples}));
});
