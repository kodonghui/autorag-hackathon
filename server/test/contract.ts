import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
export const contract=JSON.parse(readFileSync(new URL('../../docs/06-api/openapi.json',import.meta.url),'utf8'));
type Schema=Record<string,any>;
export function validate(schema:Schema,value:unknown,path='$'):string[]{
 const errors:string[]=[];
 if(schema.oneOf){
  const acceptable=schema.oneOf.filter((s:Schema)=>validate(s,value,path).length===0);
  if(acceptable.length!==1)errors.push(path+' oneOf expected exactly one branch, got '+acceptable.length);
  return errors;
 }
 if(schema.enum&&!schema.enum.some((x:unknown)=>Object.is(value,x)))errors.push(path+' invalid enum');
 const types=Array.isArray(schema.type)?schema.type:[schema.type];
 const typeOf=(t:string)=>t===undefined||t==='null'&&value===null||t==='integer'&&Number.isInteger(value)||
  t==='number'&&typeof value==='number'&&Number.isFinite(value)||t==='string'&&typeof value==='string'||
  t==='boolean'&&typeof value==='boolean'||t==='array'&&Array.isArray(value)||t==='object'&&value!==null&&typeof value==='object'&&!Array.isArray(value);
 if(!types.some(typeOf)){errors.push(path+' expected '+types.join('|')+' but got '+(value===null?'null':typeof value));return errors;}
 if(typeof value==='number'&&schema.minimum!==undefined&&value<schema.minimum)errors.push(path+' less than minimum');
 if(typeof value==='string'&&schema.minLength!==undefined&&value.length<schema.minLength)errors.push(path+' too short');
 if(Array.isArray(value)&&schema.items)value.forEach((v,i)=>errors.push(...validate(schema.items,v,path+'['+i+']')));
 if(value!==null&&typeof value==='object'&&!Array.isArray(value)){
  const obj=value as Record<string,unknown>;
  for(const key of schema.required??[])if(!Object.hasOwn(obj,key))errors.push(path+'.'+key+' missing required');
  for(const [key,sub] of Object.entries(schema.properties??{}))if(Object.hasOwn(obj,key))errors.push(...validate(sub as Schema,obj[key],path+'.'+key));
  if(schema.additionalProperties===false)for(const key of Object.keys(obj))if(!Object.hasOwn(schema.properties??{},key))errors.push(path+'.'+key+' additional property');
 }
 return errors;
}
function matchOperation(pathname:string,method:string){
 for(const [template,operations] of Object.entries(contract.paths) as [string,Record<string,any>][]){
  const a=template.split('/'),b=pathname.split('/');
  if(a.length!==b.length||!a.every((s,i)=>s.startsWith('{')&&s.endsWith('}')||s===b[i]))continue;
  const operation=operations[method.toLowerCase()];
  if(operation)return operation;
 }
 throw Error('operation missing in contract: '+method+' '+pathname);
}
/** Every HTTP response exercised by the unit/API tests is additionally checked
 * against the matching OpenAPI response including nullable/union data shapes. */
export async function contractFetch(url:string,init?:RequestInit){
 const operation=matchOperation(new URL(url).pathname,init?.method??'GET');
 const r=await fetch(url,init);
 const response=operation.responses[String(r.status)]??(r.status>=500?operation.responses.default:undefined);
 assert(response,'Undocumented status '+r.status+' '+operation.operationId);
 const mime=r.headers.get('content-type')?.split(';')[0]??'';
 const content=response.content?.[mime];
 assert(content,'Undocumented content-type '+mime+' '+operation.operationId+' '+r.status);
 if(mime==='application/json'){
  const data=await r.clone().json();
  const errors=validate(content.schema,data);
  assert.deepEqual(errors,[],operation.operationId+' HTTP '+r.status+': '+errors.join('; '));
 }else if(mime==='application/zip'){
  const bytes=new Uint8Array(await r.clone().arrayBuffer());
  assert(bytes.length>4&&bytes[0]===0x50&&bytes[1]===0x4b,'invalid zip body');
 }else if(mime==='text/markdown'){
  const data=await r.clone().text();assert.deepEqual(validate(content.schema,data),[]);
 }
 return r;
}
