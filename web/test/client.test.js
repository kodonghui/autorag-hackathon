import test from 'node:test';
import assert from 'node:assert/strict';
import {api,ApiError,mockMode} from '../api.js';
import fixtures from '../fixtures.js';
const base='/api/cases/case-1';
const cases=[
 ['api01','A','GET','/api/health',()=>api.health('A')],
 ['api02','B','GET',base,()=>api.case('B')],
 ['api03','A','POST',base+'/files',()=>api.upload('A',[new File(['x'],'PJ-018.xlsx')]),'form'],
 ['api04','A','GET',base+'/files',()=>api.files('A')],
 ['api05','A','POST',base+'/collect/close',()=>api.closeCollection('A')],
 ['api06','C','GET',base+'/knowledge?version=work',()=>api.knowledge('C','work')],
 ['api07','A','POST',base+'/draft',()=>api.rebuildDraft('A')],
 ['api08','C','GET',base+'/draft',()=>api.draft('C')],
 ['api09','A','PATCH',base+'/draft/items/quantity',()=>api.editItem('A','quantity','6'),{value:'6'}],
 ['api10','A','POST',base+'/questions/q-1/answer',()=>api.answerQuestion('A','q-1',{unknown:true}),{unknown:true}],
 ['api11','A','POST',base+'/submit',()=>api.submit('A')],
 ['api12','C','POST',base+'/approve',()=>api.approve('C','review-1'),{reviewId:'review-1'}],
 ['api13','C','POST',base+'/reject',()=>api.reject('C','review-1','재확인'),{reviewId:'review-1',reason:'재확인'}],
 ['api14','B','GET',base+'/versions/latest',()=>api.latest('B')],
 ['api15','C','GET',base+'/versions',()=>api.versions('C')],
 ['api16','B','POST',base+'/ask',()=>api.ask('B','발주 번호'),{question:'발주 번호'}],
 ['api17','B','POST',base+'/inquiries',()=>api.inquire('B','answer-2'),{answerId:'answer-2'}],
 ['api18','C','GET',base+'/inquiries?status=open',()=>api.inquiries('C','open')],
 ['api19','C','POST',base+'/inquiries/inquiry-1/answer',()=>api.answerInquiry('C','inquiry-1','체결됨','extra_maintenance_contract','확인'),{answer:'체결됨',itemKey:'extra_maintenance_contract',reason:'확인'}],
 ['api20','B','GET',base+'/package?version=2',()=>api.downloadPackage('B',2)],
 ['api21','B','GET',base+'/notifications',()=>api.notifications('B')],
 ['api22','B','POST',base+'/notifications/notice-1/read',()=>api.readNotification('B','notice-1')],
 ['api23','B','GET',base+'/handover.md?version=1',()=>api.downloadHandover('B',1)],
 ['api24','C','GET',base+'/audit',()=>api.audit('C')],
 ['api25','C','POST',base+'/versions/2/package/retry',()=>api.retryPackage('C',2)],
 ['api26','A','POST',base+'/files/file-1/retry',()=>api.retryFile('A','file-1')],
 ['api27','C','POST',base+'/versions/2/index/retry',()=>api.retryIndex('C',2)]
];
test('real client: all 27 API requests and every named success/error response',async()=>{
  assert.equal(mockMode,false);
  const original=globalThis.fetch;
  let count=0;
  try{
    for(const [id,role,method,path,call,body] of cases){
      const expectRequest=(url,opts)=>{
        assert.equal(url,path,id);assert.equal(opts.method,method,id);
        assert.equal(opts.headers.get('X-Role'),role,id);
        assert.equal(opts.credentials,'same-origin',id);
        if(body==='form'){
          assert.ok(opts.body instanceof FormData,id);assert.equal(opts.body.getAll('files[]')[0].name,'PJ-018.xlsx',id);
          assert.equal(opts.headers.has('Content-Type'),false,id);
        }else if(body){
          assert.deepEqual(JSON.parse(opts.body),body,id);assert.equal(opts.headers.get('Content-Type'),'application/json',id);
        }else assert.equal(opts.body,undefined,id);
      };
      for(const [status,examples] of Object.entries(fixtures[id])){
        for(const [name,value] of Object.entries(examples)){
          globalThis.fetch=async(url,opts)=>{expectRequest(url,opts);return new Response(JSON.stringify(value),{status:status==='default'?500:Number(status),headers:{'Content-Type':'application/json'}});};
          if(status==='200')assert.deepEqual(await call(),value,id+' '+name);
          else await assert.rejects(call(),e=>e instanceof ApiError&&e.status===(status==='default'?500:Number(status))&&e.code===value.error.code&&e.message===value.error.message&&JSON.stringify(e.items)===JSON.stringify(value.items||value.error.items||[]),id+' '+status+' '+name);
          count++;
        }
      }
      if(id==='api20'||id==='api23'){
        globalThis.fetch=async(url,opts)=>{expectRequest(url,opts);return new Response(new Blob(['contents'],{type:id==='api20'?'application/zip':'text/markdown'}));};
        assert.equal(await (await call()).text(),'contents');count++;
      }
    }
    assert.ok(count>=150);
    console.log('Validated',cases.length,'operations and',count,'named/binary response cases.');
  }finally{globalThis.fetch=original;}
});
test('client does not silently fallback to mock on a real network or abort error',async()=>{
  const before=globalThis.fetch;
  try{
    globalThis.fetch=async()=>{throw new TypeError('offline');};
    await assert.rejects(api.case('A'),{name:'ApiError',status:0,code:'NETWORK_ERROR'});
    globalThis.fetch=async()=>{throw new DOMException('Aborted','AbortError');};
    await assert.rejects(api.case('A'),{name:'AbortError'});
    globalThis.fetch=async()=>new Response('not JSON');
    await assert.rejects(api.case('A'),{code:'BAD_RESPONSE'});
  }finally{globalThis.fetch=before;}
});
