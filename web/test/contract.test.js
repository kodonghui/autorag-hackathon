import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import fixture from '../fixtures.js';
import {mockRequest,resetMock} from '../mock.js';

test('Every named JSON example matches the OpenAPI source',()=>{
  const spec=JSON.parse(readFileSync(new URL('../../docs/06-api/openapi.json',import.meta.url)));
  for(const ops of Object.values(spec.paths))for(const op of Object.values(ops)){
    if(!op.operationId)continue;
    for(const [code,response] of Object.entries(op.responses))for(const [name,ex] of Object.entries(response.content?.['application/json']?.examples||{}))assert.deepEqual(fixture[op.operationId][code][name],ex.value);
  }
});
test('case begins collecting with null approved and searchable versions',async()=>{
  resetMock();
  const c=await mockRequest('A','/api/cases/case-1');
  assert.equal(c.status,'collecting');assert.equal(c.latestVersion,null);assert.equal(c.searchableVersion,null);
  await assert.rejects(mockRequest('X','/api/cases/case-1'),{status:400});
  assert.deepEqual(await mockRequest('B','/api/health'),fixture.api01['200'].normal);
});
test('upload accepted and rejected, close and poll, failed file retry in place',async()=>{
  resetMock();
  const base='/api/cases/case-1';
  const form=new FormData();
  form.append('files[]',new File(['x'],'발주서.docx'));
  form.append('files[]',new File(['x'],'실패.pdf'));
  form.append('files[]',new File(['x'],'image.jpg'));
  const up=await mockRequest('A',base+'/files',{method:'POST',form});
  assert.equal(up.accepted.length,2);assert.equal(up.rejected[0].reason,'unsupported_type');
  const close=await mockRequest('A',base+'/collect/close',{method:'POST'});
  assert.equal(close.status,'processing');assert.ok(!('draft' in close));
  await assert.rejects(mockRequest('A',base+'/files',{method:'POST',form}),{status:409});
  await assert.rejects(mockRequest('B',base+'/files'),{status:403});
  await new Promise(r=>setTimeout(r,2100));
  const files=await mockRequest('A',base+'/files');
  const failed=files.find(f=>f.status==='failed');
  assert.ok(failed);
  await mockRequest('A',base+'/files/'+failed.id+'/retry',{method:'POST'});
  await new Promise(r=>setTimeout(r,2100));
  const final=await mockRequest('A',base+'/files');
  assert.equal(final.length,2);assert.ok(final.every(f=>f.status==='done'));
});
test('A draft: required 422, candidate source, A override, optional unknown, submit lock and running rebuild',async()=>{
  resetMock();
  const base='/api/cases/case-1';
  const form=new FormData();form.append('files[]',new File(['x'],'발주서.docx'));
  await mockRequest('A',base+'/files',{method:'POST',form});
  await mockRequest('A',base+'/collect/close',{method:'POST'});
  await new Promise(r=>setTimeout(r,2200));
  const d=await mockRequest('A',base+'/draft');
  assert.equal(d.items.length,8);assert.equal(d.botStatus,'ok');
  const rebuild=await mockRequest('A',base+'/draft',{method:'POST'});
  assert.equal(rebuild.botStatus,'running');
  await new Promise(r=>setTimeout(r,1300));
  await assert.rejects(mockRequest('A',base+'/submit',{method:'POST'}),e=>e.status===422&&e.items.includes('open_issues'));
  const quantity=d.items.find(i=>i.key==='quantity');
  const confirmed=await mockRequest('A',base+'/draft/items/quantity',{method:'PATCH',json:{candidateId:quantity.candidates[0].id}});
  assert.equal(confirmed.items.find(i=>i.key==='quantity').source.kind,'file');
  const edited=await mockRequest('A',base+'/draft/items/quantity',{method:'PATCH',json:{value:'6식'}});
  assert.equal(edited.items.find(i=>i.key==='quantity').source.kind,'A');
  assert.equal(edited.items.find(i=>i.key==='quantity').fileValue,'6');
  const inspection=d.questions.find(q=>q.itemKey==='extra_next_inspection');
  const maintenance=d.questions.find(q=>q.itemKey==='extra_maintenance_contract');
  await mockRequest('A',base+'/questions/'+inspection.id+'/answer',{method:'POST',json:{answer:'2027-01-15 정기 점검, 담당 C'}});
  await mockRequest('A',base+'/questions/'+maintenance.id+'/answer',{method:'POST',json:{unknown:true}});
  await mockRequest('A',base+'/draft/items/open_issues',{method:'PATCH',json:{value:'없음'}});
  const pending=await mockRequest('A',base+'/submit',{method:'POST'});
  assert.equal(pending.status,'pending');assert.equal(pending.items.find(i=>i.key==='extra_maintenance_contract').state,'unknown');
  await assert.rejects(mockRequest('A',base+'/draft/items/quantity',{method:'PATCH',json:{value:'1'}}),{status:409});
  await assert.rejects(mockRequest('B',base+'/knowledge?version=work'),{status:403});
});
