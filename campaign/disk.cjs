'use strict';
// Node adapter. Use an isolated, versioned campaign directory.
const fs=require('node:fs');
const path=require('node:path');
const {randomUUID}=require('node:crypto');
function disk(directory,engine){
  fs.mkdirSync(directory,{recursive:true});
  const file=name=>{
    if(!/^[A-Za-z0-9_-]+$/.test(name))throw Error('bad registry key');
    return path.join(directory,name+'.json');
  };
  const get=id=>{
    try{return JSON.parse(fs.readFileSync(file(id),'utf8'))}
    catch(e){if(e.code==='ENOENT')return null;throw e}
  };
  const put=(id,data)=>{
    const target=file(id),tmp=target+'.'+randomUUID()+'.tmp';
    const fd=fs.openSync(tmp,'wx',0o600);
    try{
      fs.writeFileSync(fd,JSON.stringify(data,null,2)+'\n');
      fs.fsyncSync(fd);
    }finally{fs.closeSync(fd)}
    try{fs.linkSync(tmp,target)}finally{fs.unlinkSync(tmp)}
    const dir=fs.openSync(directory,'r');
    try{fs.fsyncSync(dir)}finally{fs.closeSync(dir)}
  };
  const start=(id,trial)=>{
    const key=id+'-'+randomUUID();
    put('start-'+key,{trial,started:new Date().toISOString()});
    return key;
  };
  const fail=(id,attempt,reason)=>put('fail-'+attempt,{id,attempt,reason,failed:new Date().toISOString()});
  return {...engine,get,put,start,fail};
}
module.exports={disk};
