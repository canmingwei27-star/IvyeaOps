import {randomUUID} from 'node:crypto';import {createWriteStream} from 'node:fs';import {mkdir,readFile,writeFile,rename,unlink,readdir} from 'node:fs/promises';import {join} from 'node:path';import {Transform} from 'node:stream';import {pipeline} from 'node:stream/promises';
export const WEBSITE_IMAGE='ghcr.io/canmingwei27-star/ivyeaops:latest';
export const sleep=ms=>new Promise(r=>setTimeout(r,ms));
export async function readJson(path,fallback=null){try{return JSON.parse(await readFile(path,'utf8'));}catch(e){if(e.code==='ENOENT')return fallback;throw e;}}
export async function atomicJson(path,value){const temp=path+'.'+randomUUID()+'.tmp';try{await writeFile(temp,JSON.stringify(value,null,2),{mode:0o644});await rename(temp,path);}finally{await unlink(temp).catch(()=>{});}}
export function validateTarget(container,name,project){
 const labels=container.Config?.Labels;
 if(container.Name!=='/'+name || container.Config?.Image!==WEBSITE_IMAGE
   || labels?.['com.docker.compose.project']!==project || labels?.['com.docker.compose.service']!=='app'){
   throw new Error('目标容器身份不匹配，仅允许更新本 Compose 项目的 IvyeaOps');
 }
 const mounts=container.Mounts??[];
 if(!['/app/data','/root/.ivyea'].every(path=>mounts.some(m=>m.Destination===path&&['volume','bind'].includes(m.Type)))){
   throw new Error('目标缺少 IvyeaOps 或 IvyeaAgent 持久化卷，停止更新');
 }
 if(container.HostConfig?.AutoRemove)throw new Error('不支持自动删除模式的目标容器');
}
export function updatePayload(old,candidateId,updateId,stateVolume){
 const config=structuredClone(old.Config),host=structuredClone(old.HostConfig);config.Image=candidateId;config.Labels={...config.Labels,'io.ivyea-ops.update-id':updateId};if(config.Hostname===old.Id.slice(0,12))delete config.Hostname;
 // Explicitly preserve current command, environment, ports and security settings.
 const mode=host.NetworkMode??'default';if(mode.startsWith('container:'))throw new Error('共享其他容器网络的部署需要手动更新');const endpoints={};
 for(const [network,settings]of Object.entries(old.NetworkSettings?.Networks??{})){if(settings.IPAMConfig&&Object.keys(settings.IPAMConfig).length)throw new Error('配置了静态容器 IP，请手动更新');if(['bridge','host','none'].includes(network))continue;endpoints[network]={Aliases:(settings.Aliases??[]).filter(a=>a!==old.Id&&a!==old.Id.slice(0,12)),...(settings.DriverOpts?{DriverOpts:settings.DriverOpts}:{})};}
 if(!(old.Mounts??[]).some(m=>m.Destination==='/updates')){host.Binds=[...(host.Binds??[]),stateVolume+':/updates:rw'];}
 // Mounts created as anonymous image volumes must never silently become new volumes.
 for(const m of old.Mounts??[]){if(m.Type==='volume'&&!(host.Binds??[]).some(b=>b.split(':')[1]===m.Destination)&&!(host.Mounts??[]).some(b=>(b.Target??b.Destination)===m.Destination)){host.Binds=[...(host.Binds??[]),m.Name+':'+m.Destination+':'+(m.RW?'rw':'ro')];}}
 return {...config,HostConfig:host,...(Object.keys(endpoints).length?{NetworkingConfig:{EndpointsConfig:endpoints}}:{})};
}
export class UpdateAgent{
 constructor(engine,{target='ivyea-ops',project='ivyea-ops',stateDir='/updates',backupDir='/backups',stateVolume='ivyea-ops-update-state',healthTimeout=240000,pollMs=2000,now=()=>Date.now()}={}){if(!/^[a-zA-Z0-9][a-zA-Z0-9_.-]+$/.test(target)||!/^[a-zA-Z0-9][a-zA-Z0-9_.-]+$/.test(stateVolume))throw new Error('更新服务配置无效');Object.assign(this,{engine,target,project,stateDir,backupDir,stateVolume,healthTimeout,pollMs,now});this.state={phase:'starting',message:'更新服务启动中',events:[],available:null};this.writes=Promise.resolve();this.busy=false;this.stopRequested=false;this.pullAbort=null;}
 async init(){await mkdir(this.stateDir,{recursive:true});await mkdir(this.backupDir,{recursive:true});const saved=await readJson(join(this.stateDir,'status.json'),{});this.state={...saved,...this.state,lastRequestId:saved.activeRequestId??saved.lastRequestId,activeRequestId:null,blockedImage:saved.blockedImage??null};this.config=await readJson(join(this.backupDir,'config.json'),{autoEnabled:process.env.UPDATE_AUTO_DEFAULT!=='false',intervalSeconds:300});this.config.autoEnabled=this.config.autoEnabled===true;this.config.intervalSeconds=Math.max(60,Math.min(86400,Number(this.config.intervalSeconds)||300));await atomicJson(join(this.backupDir,'config.json'),this.config);await this.engine.negotiate();const tx=await readJson(join(this.backupDir,'transaction.json'));if(tx){await this.event('recovering','检查未完成更新');if(tx.committed){try{const current=await this.engine.inspect(this.target);if(current.Config?.Labels?.['io.ivyea-ops.update-id']!==tx.id)throw new Error('目标已改变');await this.healthy(current.Id);try{await this.engine.remove(tx.oldId);}catch(e){if(e.status!==404)console.error('旧版停止容器清理失败，请手动检查');}await unlink(join(this.backupDir,'transaction.json'));await this.event('updated','已确认上次更新成功');}catch{await this.rollback(tx);}}else await this.rollback(tx);}await this.event('idle','更新服务已连接');}
 save(){const snapshot={...this.state,autoEnabled:this.config?.autoEnabled??true,intervalSeconds:this.config?.intervalSeconds??300,heartbeatAt:new Date(this.now()).toISOString(),target:this.target};const op=this.writes.then(()=>atomicJson(join(this.stateDir,'status.json'),snapshot));this.writes=op.catch(()=>{});return op;}
 async event(phase,message,extra={}){Object.assign(this.state,extra,{phase,message});const version=extra.candidateVersion??extra.currentVersion??this.state.currentVersion,feature=extra.candidateFeature??extra.currentFeature??this.state.currentFeature;if(phase!=='idle')this.state.events=[...(this.state.events??[]),{time:new Date(this.now()).toISOString(),phase,message,...(version?{version}:{}),...(feature?{feature}:{})}].slice(-25);console.log(new Date(this.now()).toISOString(),phase,message);await this.save();}
 async check(){const current=await this.engine.inspect(this.target);validateTarget(current,this.target,this.project);const image=await this.engine.image(current.Image),remote=await this.engine.distribution(WEBSITE_IMAGE);const digest=remote.Descriptor?.digest;if(!/^sha256:[a-f0-9]{64}$/.test(digest??''))throw new Error('镜像仓库未返回有效摘要');const available=!(image.RepoDigests??[]).some(d=>d.endsWith('@'+digest));await this.event('idle',available?'检测到新镜像':'当前已是最新镜像',{currentImage:current.Image,currentVersion:image.Config?.Labels?.['org.opencontainers.image.version']??'旧版本',currentRevision:image.Config?.Labels?.['org.opencontainers.image.revision']??null,remoteDigest:digest,available,lastCheckAt:new Date(this.now()).toISOString(),lastError:null});return {current,available,needsSetup:false};}
 async healthy(id){const deadline=this.now()+this.healthTimeout;do{const c=await this.engine.inspect(id);if(c.State?.Running&&c.State?.Health?.Status==='healthy')return;if(c.State?.Status==='exited'||c.State?.Status==='dead'||c.State?.Health?.Status==='unhealthy')throw new Error('新版容器健康检查未通过');await sleep(this.pollMs);}while(this.now()<deadline);throw new Error('新版容器健康检查超时');}
 async backup(id){
  const base='backup-'+new Date(this.now()).toISOString().replaceAll(':','-')+'-'+id.slice(0,12);
  const paths=[['app','/app/data'],['agent','/root/.ivyea']];
  const written=[];
  try{
   for(const [key,source] of paths){
    const filename=base+'-'+key+'.tar',path=join(this.backupDir,filename);
    let bytes=0;
    const limiter=new Transform({transform(chunk,encoding,callback){
     bytes+=chunk.length;
     callback(bytes>4*1024*1024*1024?new Error('单个数据卷备份超过 4 GiB，停止更新'):null,chunk);
    }});
    const finished=pipeline(limiter,createWriteStream(path+'.partial',{mode:0o600}));
    finished.catch(()=>{});
    try{await this.engine.archive(id,limiter,source);await finished;await rename(path+'.partial',path);}
    catch(e){limiter.destroy(e);await finished.catch(()=>{});await unlink(path+'.partial').catch(()=>{});throw e;}
    written.push(filename);
   }
   return written.join(', ');
  }catch(e){await Promise.all(written.map(name=>unlink(join(this.backupDir,name)).catch(()=>{})));throw e;}
 }
 async prune(){
  const files=(await readdir(this.backupDir)).filter(f=>/^backup-[0-9TZ.\-]+-[a-f0-9]{12}-(app|agent)\.tar$/.test(f));
  const groups=[...new Set(files.map(f=>f.replace(/-(app|agent)\.tar$/,'')))].sort().reverse();
  for(const f of files){if(groups.slice(5).includes(f.replace(/-(app|agent)\.tar$/,'')))await unlink(join(this.backupDir,f));}
 }
 async rollback(tx){
  let named;try{named=await this.engine.inspect(this.target);}catch(e){if(e.status!==404)throw e;}
  if(named&&named.Id!==tx.oldId){if(named.Config?.Labels?.['io.ivyea-ops.update-id']!==tx.id)throw new Error('容器被其他操作改变，保留现场，请手动处理');if(named.State?.Running)await this.engine.stop(named.Id);await this.engine.remove(named.Id);}
  const old=await this.engine.inspect(tx.oldId);if(old.Name!=='/'+this.target)await this.engine.rename(old.Id,this.target);if(!old.State?.Running)await this.engine.start(old.Id);await this.healthy(old.Id);await unlink(join(this.backupDir,'transaction.json')).catch(()=>{});await this.event('rolled_back','已恢复旧版容器；数据卷保留，备份可用于人工恢复',{lastError:tx.error??'更新中断',blockedImage:tx.candidateId??null,available:true});
 }
 async install({manual=false}={}){
  if(await readJson(join(this.backupDir,'transaction.json')))throw new Error('存在未完成的更新，请先检查更新助手日志');
  const current=await this.engine.inspect(this.target);validateTarget(current,this.target,this.project);if(!current.State?.Running)throw new Error('目标网站已停止，不自动启动或替换');await this.event('downloading','正在下载最新镜像，网站继续运行');this.pullAbort=new AbortController();if(this.stopRequested){this.pullAbort=null;this.stopRequested=false;await this.event('idle','已停止安装，未做任何更改');return;}try{await this.engine.pull(WEBSITE_IMAGE,()=>{},this.pullAbort.signal);}catch(e){this.pullAbort=null;if(this.stopRequested){this.stopRequested=false;await this.event('idle','已停止下载，网站继续运行');return;}throw e;}this.pullAbort=null;if(this.stopRequested){this.stopRequested=false;await this.event('idle','已停止安装，网站继续运行');return;}const candidate=await this.engine.image(WEBSITE_IMAGE),oldImage=await this.engine.image(current.Image);if(candidate.Config?.Labels?.['org.opencontainers.image.source']!=='https://github.com/canmingwei27-star/IvyeaOps')throw new Error('镜像来源标签不匹配，停止自动更新');const schema=image=>image.Config?.Labels?.['io.ivyea-ops.data-schema']??'1';if(schema(candidate)!==schema(oldImage))throw new Error('新版数据格式变更，需要手动升级，未停止网站');if(this.state.blockedImage===candidate.Id&&!manual){await this.event('blocked','该镜像曾更新失败，已暂停自动重试；可手动重试或等待下一版');return;}
  if(candidate.Id===current.Image&&(current.Mounts??[]).some(m=>m.Destination==='/updates')){await this.event('idle','当前已是最新镜像',{available:false});return;}
  const tx={id:randomUUID(),oldId:current.Id,oldImage:current.Image,candidateId:candidate.Id,backupName:this.target+'-rollback-'+Date.now()};const payload=updatePayload(current,WEBSITE_IMAGE,tx.id,this.stateVolume);await atomicJson(join(this.backupDir,'transaction.json'),tx);
  try{
   const again=await this.engine.inspect(this.target);if(again.Id!==current.Id)throw new Error('目标容器已改变，停止更新');if(this.stopRequested){this.stopRequested=false;await unlink(join(this.backupDir,'transaction.json')).catch(()=>{});await this.event('idle','已停止安装，网站未受影响');return;}
   await this.event('backing_up','正在停止网站并备份数据',{candidateVersion:candidate.Config?.Labels?.['org.opencontainers.image.version']??'新镜像',candidateFeature:candidate.Config?.Labels?.['io.ivyea-ops.release-notes']??null});await this.engine.stop(current.Id);tx.backupFile=await this.backup(current.Id);await atomicJson(join(this.backupDir,'transaction.json'),tx);await this.event('restarting','备份完成，正在替换网站容器',{backupFile:tx.backupFile});await this.engine.rename(current.Id,tx.backupName);if((await this.engine.image(WEBSITE_IMAGE)).Id!==candidate.Id)throw new Error('镜像标签被其他操作改变，请重新检查更新');const created=await this.engine.create(this.target,payload);if(!created.Id)throw new Error('Docker 未返回新版容器 ID');await this.engine.start(created.Id);await this.event('health_check','新版已启动，正在健康检查');await this.healthy(created.Id);
   // Commit success before removing the retained old container. Never delete its data volume.
   await atomicJson(join(this.backupDir,'transaction.json'),{...tx,committed:true});tx.committed=true;try{await this.engine.remove(current.Id);}catch{await this.event('cleanup_warning','新版已健康运行；旧的停止容器需手动清理');}await unlink(join(this.backupDir,'transaction.json'));await this.prune().catch(()=>{});await this.event('updated','更新完成，网站已健康运行',{currentImage:candidate.Id,currentVersion:candidate.Config?.Labels?.['org.opencontainers.image.version']??'新镜像',currentFeature:candidate.Config?.Labels?.['io.ivyea-ops.release-notes']??null,currentRevision:candidate.Config?.Labels?.['org.opencontainers.image.revision']??null,available:false,lastUpdateAt:new Date(this.now()).toISOString(),blockedImage:null,lastError:null});
  }catch(e){if(tx.committed)throw new Error('新版已运行，更新状态保存失败，请检查日志');tx.error=e.message;await this.event('rolling_back','更新失败，正在恢复旧容器',{lastError:e.message});try{await this.rollback(tx);}catch{await this.event('failed','自动恢复失败，请检查 Docker；旧容器与数据备份已保留',{lastError:'自动恢复失败，需要人工处理'});} }
 }
 async stop(){if(!this.pullAbort)return;this.stopRequested=true;this.pullAbort.abort();await this.save();}
 async process(request){if(request?.action==='stop'){await this.stop();return;}if(this.busy)throw new Error('更新服务正忙');this.busy=true;this.state.activeRequestId=request.id;await this.save();try{if(request.action==='configure'){if(typeof request.autoEnabled!=='boolean')throw new Error('自动更新设置无效');this.config.autoEnabled=request.autoEnabled;await atomicJson(join(this.backupDir,'config.json'),this.config);await this.event('idle',request.autoEnabled?'已开启自动更新':'已关闭自动更新');}else if(request.action==='check')await this.check();else if(request.action==='install')await this.install({manual:true});else if(request.action==='stop')await this.stop();else throw new Error('不支持的更新操作');}catch(e){await this.event('error',e.message,{lastError:e.message});}finally{this.state.lastRequestId=request.id;this.state.activeRequestId=null;this.busy=false;await this.save();}}
}
