import test from 'node:test';
import assert from 'node:assert/strict';
import {mkdtemp, readdir, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {UpdateAgent, updatePayload, validateTarget, WEBSITE_IMAGE} from './core.mjs';

function target(){
 return {
  Id:'abcdefabcdef0000',Name:'/ivyea-ops',
  Config:{Image:WEBSITE_IMAGE,Env:['APP_CONFIG=keep'],Labels:{
   'com.docker.compose.project':'ivyea-ops','com.docker.compose.service':'app',
  }},
  HostConfig:{Binds:[],PortBindings:{'80/tcp':[{HostPort:'3081'}]}},
  Mounts:[
   {Type:'volume',Name:'ops-data',Destination:'/app/data',RW:true},
   {Type:'volume',Name:'agent-data',Destination:'/root/.ivyea',RW:true},
  ],
 };
}

test('target identity and both persistent volumes are required',()=>{
 const current=target();
 validateTarget(current,'ivyea-ops','ivyea-ops');
 assert.throws(()=>validateTarget(current,'ivyea-ops','other'));
 current.Mounts.pop();
 assert.throws(()=>validateTarget(current,'ivyea-ops','ivyea-ops'));
});

test('replacement preserves service configuration, port and data mounts',()=>{
 const result=updatePayload(target(),WEBSITE_IMAGE,'verified-id','updates');
 assert.deepEqual(result.Env,['APP_CONFIG=keep']);
 assert.equal(result.HostConfig.PortBindings['80/tcp'][0].HostPort,'3081');
 assert.deepEqual(result.HostConfig.Binds,[
  'updates:/updates:rw','ops-data:/app/data:rw','agent-data:/root/.ivyea:rw',
 ]);
});

test('backups include both volumes and incomplete pairs are removed',async ()=>{
 const directory=await mkdtemp(join(tmpdir(),'ivyea-backup-'));
 try{
  const paths=[];
  let fail=false;
  const agent=new UpdateAgent({archive:async(_id,to,path)=>{
   paths.push(path);
   if(fail&&path==='/root/.ivyea')throw new Error('backup failed');
   to.end('fixture');
  }},{backupDir:directory});
  await agent.backup('abcdefabcdef0000');
  assert.deepEqual(paths,['/app/data','/root/.ivyea']);
  assert.equal((await readdir(directory)).length,2);
  fail=true;
  await assert.rejects(agent.backup('0123456789ab0000'),/backup failed/);
  assert.equal((await readdir(directory)).length,2);
 }finally{await rm(directory,{recursive:true,force:true});}
});

test('rollback refuses to remove a container created outside its transaction',async ()=>{
 const agent=new UpdateAgent({
  inspect:async()=>({Id:'foreign-container',Config:{Labels:{}}}),
  remove:async()=>assert.fail('foreign container must never be removed'),
 });
 await assert.rejects(agent.rollback({id:'local-update',oldId:'old'}),/其他操作改变/);
});

test('an unhealthy replacement restarts the original container',async ()=>{
 const dir=await mkdtemp(join(tmpdir(),'ivyea-rollback-'));
 try{
  const old={...target(),Image:'old-image',State:{Running:true,Health:{Status:'healthy'}}};
  let candidate;
  const calls=[];
  const engine={
   inspect:async id=>{
    if(id===old.Id||old.Name==='/ivyea-ops'&&id==='ivyea-ops')return old;
    if(candidate&&(id===candidate.Id||id==='ivyea-ops'))return candidate;
    throw Object.assign(new Error('missing'),{status:404});
   },
   negotiate:async()=>{},
   pull:async()=>{},
   image:async image=>({Id:image===WEBSITE_IMAGE?'new-image':'old-image',Config:{Labels:{
    'org.opencontainers.image.source':'https://github.com/canmingwei27-star/IvyeaOps',
    'io.ivyea-ops.data-schema':'1',
   }}}),
   stop:async id=>{(id===old.Id?old:candidate).State.Running=false;},
   archive:async(_id,to)=>{to.end('fixture');},
   rename:async(id,name)=>{assert.equal(id,old.Id);old.Name='/'+name;},
   create:async(_name,payload)=>{
    candidate={Id:'new-id',Config:payload,State:{Running:false,Health:{Status:'unhealthy'}}};
    return {Id:candidate.Id};
   },
   start:async id=>{calls.push(id);(id===old.Id?old:candidate).State.Running=true;},
   remove:async id=>{assert.equal(id,'new-id');candidate=null;},
  };
  const agent=new UpdateAgent(engine,{stateDir:dir,backupDir:dir});
  await agent.init();
  await agent.install();
  assert.equal(old.Name,'/ivyea-ops');
  assert.equal(old.State.Running,true);
  assert.deepEqual(calls,['new-id',old.Id]);
  assert.equal(agent.state.phase,'rolled_back');
 }finally{await rm(dir,{recursive:true,force:true});}
});
