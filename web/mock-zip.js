// A standards-compatible uncompressed ZIP for mock download checks.
const encoder=new TextEncoder();
function crc32(bytes){
  let crc=0xffffffff;
  for(const byte of bytes){crc^=byte;for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);}
  return (crc^0xffffffff)>>>0;
}
function header(length,fields){
  const bytes=new Uint8Array(length), view=new DataView(bytes.buffer);
  for(const [offset,value,size] of fields){if(size===2)view.setUint16(offset,value,true);else view.setUint32(offset,value,true);}
  return bytes;
}
export function zipBlob(entries){
  const local=[],central=[];let offset=0,centralsize=0;
  for(const [name,text] of entries){
    const file=encoder.encode(name),data=encoder.encode(text),crc=crc32(data);
    const h=header(30,[[0,0x04034b50,4],[4,20,2],[6,0x800,2],[14,crc,4],[18,data.length,4],[22,data.length,4],[26,file.length,2]]);
    local.push(h,file,data);
    const c=header(46,[[0,0x02014b50,4],[4,20,2],[6,20,2],[8,0x800,2],[16,crc,4],[20,data.length,4],[24,data.length,4],[28,file.length,2],[42,offset,4]]);
    central.push(c,file);offset+=h.length+file.length+data.length;centralsize+=c.length+file.length;
  }
  const end=header(22,[[0,0x06054b50,4],[8,entries.length,2],[10,entries.length,2],[12,centralsize,4],[16,offset,4]]);
  return new Blob([...local,...central,end],{type:'application/zip'});
}
