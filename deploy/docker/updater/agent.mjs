import {readdir,unlink} from 'node:fs/promises';
import {join} from 'node:path';
import {DockerEngine} from './engine.mjs';
import {UpdateAgent,readJson,sleep} from './core.mjs';

const agent=new UpdateAgent(new DockerEngine(),{
 target:'ivyea-ops',project:process.env.UPDATE_COMPOSE_PROJECT||'ivyea-ops',
});
const filenames=async()=> (await readdir(agent.stateDir))
 .filter(f=>/^request-\d{13}-[a-f0-9-]{36}\.json$/.test(f)).sort();

let stopping=false,scanning=false;
process.on('SIGTERM',()=>{stopping=true;});
process.on('SIGINT',()=>{stopping=true;});

async function cancelRequests(){
 if(scanning||!agent.pullAbort)return;
 scanning=true;
 try{
  for(const filename of await filenames()){
   const path=join(agent.stateDir,filename);
   if((await readJson(path))?.action!=='stop')continue;
   try{await unlink(path);}catch(e){if(e.code==='ENOENT')continue;throw e;}
   await agent.stop();
  }
 }finally{scanning=false;}
}

try{
 await agent.init();
 const heartbeat=setInterval(()=>agent.save().catch(()=>console.error('更新状态保存失败')),5000);
 const cancellations=setInterval(()=>cancelRequests().catch(()=>console.error('读取取消请求失败')),500);
 try{
  let nextAuto=0;
  while(!stopping){
   const [filename]=await filenames();
   if(filename){
    const file=join(agent.stateDir,filename);
    try{
     const request=await readJson(file);
     if(request&&request.id!==agent.state.lastRequestId)await agent.process(request);
     await unlink(file).catch(e=>{if(e.code!=='ENOENT')throw e;});
    }catch{
     await unlink(file).catch(()=>{});
     await agent.event('error','更新请求处理失败，请刷新状态后重试');
    }
   }else if(Date.now()>=nextAuto){
    nextAuto=Date.now()+agent.config.intervalSeconds*1000;
    agent.busy=true;
    try{
     if(await readJson(join(agent.backupDir,'transaction.json')))throw new Error('存在待恢复的更新，请先检查日志');
     const info=await agent.check();
     if(agent.config.autoEnabled&&info.available)await agent.install();
    }catch(e){await agent.event('error',e.message,{lastError:e.message});}
    finally{agent.busy=false;}
   }
   if(!stopping)await sleep(2000);
  }
 }finally{clearInterval(heartbeat);clearInterval(cancellations);}
 await agent.writes;
}catch{
 console.error('更新助手启动失败，请检查 Docker socket、目标容器身份与数据卷权限');
 process.exitCode=1;
}
