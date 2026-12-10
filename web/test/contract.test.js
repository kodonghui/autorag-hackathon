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
