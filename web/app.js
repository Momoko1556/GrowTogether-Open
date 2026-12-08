const paths={
 seed:'<path d="M11 21c0-7 2-11 8-14M11 15c-1-6-4-8-8-8 0 6 3 9 8 8Zm3-4c0-4 3-7 8-7 0 4-3 7-8 7Z"/>',
 home:'<path d="M3 11l9-8 9 8v9H3Zm6 9v-6h6v6"/>',
 flag:'<path d="M5 22V3m0 1c5-4 9 4 15 0v10c-6 4-10-4-15 0"/>',
 gift:'<path d="M3 8h18v4H3Zm2 4v9h14v-9M12 8v13m0-13C3 8 5 1 9 4l3 4Zm0 0c9 0 7-7 3-4l-3 4Z"/>',
 chart:'<path d="M3 4v16h18M8 15v-3m5 3V7m5 8V9"/>',
 settings:'<circle cx="12" cy="12" r="3"/><path d="m9 3-.6 2.6-2 .9-2.3-1.4-2 3.4 2 1.7v3.2l-2 1.7 2 3.4 2.3-1.4 2 .9.6 2.6h4l.6-2.6 2-.9 2.3 1.4 2-3.4-2-1.7v-3.2l2-1.7-2-3.4-2.3 1.4-2-.9L13 3Z"/>',
 spark:'<path d="M12 2l2.8 7.2L22 12l-7.2 2.8L12 22l-2.8-7.2L2 12l7.2-2.8L12 2Z"/>',
 add:'<path d="M12 5v14M5 12h14"/>', check:'<path d="m4 12 5 5L20 6"/>',
 pause:'<path d="M8 5v14m8-14v14"/>', play:'<path d="m8 4 12 8-12 8Z"/>',
 moon:'<path d="M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10Z"/>', arrow:'<path d="M4 12h15m-6-6 6 6-6 6"/>'
};
const icon=(k)=>'<svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(paths[k]||paths.seed)+'</svg>';
document.querySelectorAll('[data-icon]').forEach(el=>{el.innerHTML=icon(el.dataset.icon)});
const main=document.querySelector('main'), dialog=document.querySelector('dialog'), notice=document.querySelector('#notice'), briefBtn=document.querySelector('#brief');
const nav=[...document.querySelectorAll('[data-view]')];
const e=(s='')=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const fnum=(n)=>new Intl.NumberFormat('zh-CN',{maximumFractionDigits:2}).format(Number(n)||0);
const actionBtn=(text,type,id='',theme='quiet',i='')=>'<button type="button" class="button '+theme+'" data-action="'+type+'" data-id="'+e(id)+'">'+(i?icon(i):'')+e(text)+'</button>';
const link=(text,href,theme='outline')=>'<a class="button '+theme+'" href="'+href+'">'+e(text)+'</a>';
const badge=(s,t='')=>'<span class="pill '+t+'">'+e(s)+'</span>';
const progress=(p)=>'<div class="progress" role="progressbar" aria-label="完成进度" aria-valuemin="0" aria-valuemax="100" aria-valuenow="'+Math.round(p)+'"><span style="width:'+Math.max(0,Math.min(100,p))+'%"></span></div>';
const ratio=(a,b)=>b?Math.max(0,Math.min(100,Number(a)*100/Number(b))):0;
const title=(tag,h,sub='')=>'<header class="page-head"><p class="eyebrow">'+e(tag)+'</p><h1>'+e(h)+'</h1><p class="muted">'+e(sub)+'</p></header>';
const section=(tag,h,extra='')=>'<header class="section-head"><div><p class="eyebrow">'+e(tag)+'</p><h2>'+e(h)+'</h2></div>'+extra+'</header>';
const empty=(k,h,s)=>'<div class="card empty"><span class="mark">'+icon(k)+'</span><h3>'+e(h)+'</h3><p>'+e(s)+'</p></div>';
const noticeMsg=(s)=>{notice.textContent=s;clearTimeout(noticeMsg.t);noticeMsg.t=setTimeout(()=>{notice.textContent=''},4200)};
const views={home:'成长面板',goals:'目标管理',rewards:'奖励收藏',review:'成长复盘',settings:'设置'};
const cadenceName={daily:'每日',weekly:'每周',milestone:'里程碑'};
const tierName={task:'单项任务',daily:'每日',weekly:'每周',monthly:'每月',milestone:'里程碑'};
const stateName={active:'进行中',paused:'已暂停',completed:'已结束'};
const styleNames=['温柔','幽默','认真','理性','严格','陪伴'];
const strength=['温柔陪伴','积极引导','认真督促','严格导师','高强度教练'];
const consentControls=[
 ['allow_chat_checkins','允许原有 AI 通过工具提出打卡操作（仍须本人确认）'],
 ['allow_chat_rewards','允许原有 AI 使用已授权资料创作奖励'],
 ['allow_scheduled_reminders','同意使用平台的定时提醒（需另行配置，不会在此自动创建）']
];
const surveyFields=[
 ['focus','督促项目','英语、阅读、运动或创作等'],['current_state','目前状态和可用时间','已有习惯、困难、本周有多少时间'],['long_term','长期目标','什么结果对你有意义？'],['phases','阶段目标','这周、这个月及里程碑'],['frequency','追问与复盘频率','例：工作日提醒一次，周末复盘'],['permissions','同意导师做什么','例：主动提醒、追问一次、建议补救，不反复催促'],['rewards','奖励偏好','例：双语小剧情、收藏卡、角色插画'],['verification','完成验证方式','默认自主打卡；不要附上敏感资料'],['exceptions','什么时候应该休息或暂停','例：生病、疲劳、出差时先暂停'],['appearance','已有角色形象（可选）','仅填愿意使用的形象文字描述，不填私密图片链接'],['privacy','允许使用和保存的资料','例：仅目标、打卡与已确认配置；不同步原始聊天']
];
let state=null,review=null,token='',authRequired=false, active='home',wizard=null,busy=false,openFocus=null;
let proposals=[],inboxError='',rewardAssetGeneration=0;
const assetUrls=new Set();
const getDate=()=>state?.date||new Date().toISOString().slice(0,10);
const formatDate=(d)=>d?new Intl.DateTimeFormat('zh-CN',{month:'long',day:'numeric',weekday:'short',timeZone:'UTC'}).format(new Date(d+'T12:00:00Z')):'';
const protocol=()=>state?.protocol;
const mentorDisplay=()=>protocol()?.survey?.show_mentor_name===false?'你的 AI 伙伴':protocol()?.mentor_name;
const goals=()=>Array.isArray(state?.goals)?state.goals:[];
const rewards=()=>Array.isArray(state?.rewards)?state.rewards:[];
const checkins=()=>Array.isArray(state?.checkins)?state.checkins:[];
const pendingCheckins=()=>Array.isArray(state?.pending_checkins)?state.pending_checkins:[];
const resting=()=>Array.isArray(state?.rest_dates)&&state.rest_dates.includes(getDate());
const userId=()=>globalThis.crypto?.randomUUID?.()??Date.now().toString(36)+Math.random().toString(36).slice(2);
function uierror(err){const message=err instanceof Error?err.message:String(err);noticeMsg(message);const el=dialog.querySelector('.error')||main.querySelector('.error'); if(el)el.textContent=message}
function readable(value){return value==null||value===''?'未填写':String(value)}
async function api(action,data={}){
 const headers={'Content-Type':'application/json'};
 if(token) headers.Authorization='Bearer '+token;
 const res=await fetch('/api/'+action,{method:'POST',headers,body:JSON.stringify(data)});
 const body=await res.json().catch(()=>null);
 if(res.status===401&&action!=='login'){token='';state=null;wizard=null;proposals=[];dialog.close();render();throw new Error('登录已失效，请重新输入访问令牌。')}
 if(!res.ok||!body?.ok)throw new Error(typeof body?.error==='string'?body.error:body?.error?.message||'请求未成功（'+res.status+'）');
 return body.result;
}
async function refreshInbox(){
 try{const x=await api('owner_pending');proposals=Array.isArray(x?.proposals)?x.proposals:[];inboxError=''}
 catch(err){proposals=[];inboxError=err.message||'暂时无法读取待确认事项。'}
}
async function load(){state=await api('dashboard');await refreshInbox();if(active==='review'&&protocol())review=await api('review');render()}
function currentView(){const h=location.hash.slice(1);return Object.hasOwn(views,h)?h:'home'}
async function route(){
 active=currentView();
 for(const a of nav) a.dataset.view===active?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current');
 if(active==='review'&&protocol()){try{review=await api('review')}catch(err){uierror(err)}}
 render();main.focus({preventScroll:true});window.scrollTo({top:0,left:0,behavior:'instant'})
}
function hero(initial=false){
 const m=mentorDisplay()||'你的 AI 伙伴';
 return '<section class="hero"><div class="hero-inner"><p class="eyebrow">'+(initial?'桃源星庭 · 成长导师':'GROW TOGETHER  /  成长日记')+'</p><h1>'+(initial?'与你，一起长大。':'种下今天的一小步。')+'</h1><p>'+(initial?'让你原来的 AI 伙伴，陪你把想做的事，做成自己的节奏。':'和'+e(m)+'一起守住自己的节奏。允许休息，也记得回来。')+'</p><div class="hero-actions">'+(initial?actionBtn('开始需求调查','start-wizard','','gold','arrow'):actionBtn(resting()?'结束休息':'今天休息','rest','','gold','moon')+link('查看目标','#goals','outline hero-link'))+'</div></div></section>';
}
function statCard(k,label,value,desc){return '<article class="card quick-stat"><div class="card-head"><span class="mark">'+icon(k)+'</span><span class="muted">'+e(label)+'</span></div><p class="figure">'+e(value)+'</p><p class="muted small">'+e(desc)+'</p></article>'}
function goalCard(g,{detail=false}={}){
 const max=g.progress?.target??g.target??1,val=g.progress?.value??0;
 const status=g.state||g.status||'active', enabled=status==='active'&&g.in_window!==false&&!resting();
 const done=Boolean(g.progress?.met);
 return '<article class="card"><header class="card-head"><div><p class="eyebrow">'+e(g.category||'自定义目标')+'</p><h3>'+e(g.name)+'</h3></div>'+badge(stateName[status]||status,status==='active'?'':'neutral')+'</header><div class="row"><span>'+e(cadenceName[g.cadence]||g.cadence)+'进度</span><strong>'+fnum(val)+' / '+fnum(max)+' '+e(g.unit)+'</strong></div>'+progress(ratio(val,max))+'<p class="muted small">'+(done?'已达到本阶段最低标准':'最低完成标准：'+fnum(g.minimum)+' '+e(g.unit))+'</p>'+(detail?'<p class="small muted">'+e(g.start_date||'')+(g.end_date?' 至 '+e(g.end_date):' 起')+' · '+e(readable(g.current_level))+'</p>':'')+'<div class="actions">'+(enabled?actionBtn('记一次','check',g.id,'','check'):'')+(detail&&status!=='completed'?actionBtn(status==='paused'?'恢复':'暂停','goal-toggle',g.id,'quiet',status==='paused'?'play':'pause'):'')+(detail&&status!=='completed'?actionBtn('调整计划','goal-edit',g.id,'outline'):'')+(detail&&status!=='completed'?actionBtn('结束目标','goal-complete',g.id,'outline'):'')+'</div></article>';
}
const proposalName={
 enroll_confirmed:'建立成长计划',save_protocol:'更新成长协议',create_goal:'新建目标',update_goal:'调整目标',
 goal_state:'调整目标状态',checkin:'记录完成量',confirm_checkin:'确认疑似重复',correct_checkin:'更正打卡',
 rest:'调整休息状态',save_review:'记录复盘',reward_publish:'发布奖励',reward_collect:'收藏奖励'
};
function renderInbox({expanded=false}={}){
 const dup=pendingCheckins(), count=proposals.length+dup.length;
 if(!count&&!expanded&&!inboxError)return '';
 const items=proposals.map(p=>'<div class="row inbox-row"><div><strong>'+e(proposalName[p.action]||p.action||'待确认提议')+'</strong><p class="muted small preserve">'+e(p.summary||'需要你核对后决定。')+'</p></div>'+actionBtn('查看并决定','proposal',p.id,'quiet','arrow')+'</div>').join('');
 const checks=dup.map(p=>'<div class="row inbox-row"><div><strong>疑似重复打卡</strong><p class="muted small">'+e(goals().find(g=>g.id===p.goal_id)?.name||'目标')+' · '+e(p.date)+' · '+fnum(p.quantity)+'</p></div>'+actionBtn('核对记录','duplicate',p.id,'quiet','check')+'</div>').join('');
 return '<section class="section" id="owner-inbox">'+section('YOUR CONFIRMATION','待确认事项',actionBtn('刷新','refresh-inbox','','outline'))+
  (count?'<div class="card state-list">'+items+checks+'</div>':empty('check',inboxError?'暂时无法核对待确认事项':'这里暂时没有待确认事项',inboxError||'导师提交的提议和疑似重复的打卡会先停在这里，不会自动计入进度。'))+'</section>';
}
function renderHome(){
 if(!protocol())return hero(true)+renderInbox()+'<section class="section">'+section('YOUR PACE','成长工具，不是新的人设')+'<div class="grid three">'+statCard('seed','目标','01','先把模糊愿望变成一个可做的小行动。')+statCard('moon','节奏','02','自己决定提醒与休息，偶尔没做到也能调整。')+statCard('gift','奖励','03','回望努力时，收获你真正喜欢的纪念。')+'</div></section>'+
  '<section class="section">'+section('CONNECT YOUR MENTOR','接上原来的 AI')+'<div class="card"><p class="muted">不改全局指令或人格。复制项目指引给现有的 AI 伙伴，或者先手动设置成长协议。</p><div class="actions">'+actionBtn('项目指引','project-guide','','quiet','spark')+actionBtn('导入提议','proposal-import','','outline')+actionBtn('打开待确认事项','open-inbox')+'</div></div></section>';
 const activeGoals=goals().filter(g=>(g.state||g.status)==='active'), done=activeGoals.filter(g=>g.progress?.met).length;
 const todayHits=checkins().filter(c=>!c.voided&&c.date===getDate()).length, unlocked=rewards().filter(r=>r.status==='unlocked').length;
 return hero()+renderInbox()+'<section class="section">'+section('TODAY','今日小径',link('管理目标','#goals'))+'<div class="grid three">'+statCard('flag','本周期达标',done+' / '+activeGoals.length,'按每个目标自己的周期计算')+statCard('check','今日记录',String(todayHits),'成功保存的有效签到次数')+statCard('gift','待领取',String(unlocked),'已解锁且尚未领取的奖励')+'</div></section><section class="section">'+section('MY GOALS','正在照料的目标',actionBtn('新建目标','goal-add','','quiet','add'))+(activeGoals.length?'<div class="grid">'+activeGoals.map(g=>goalCard(g)).join('')+'</div>':empty('seed','这里还没有进行中的目标','从一个小而具体的行动开始，或去目标页恢复已有计划。'))+'</section><section class="section">'+section('UP NEXT','提醒和后续')+renderReminders()+'</section>';
}
function renderGoals(){
 const rows=goals(), records=checkins().slice().sort((a,b)=>String(b.date).localeCompare(String(a.date)));
 return title('MY GOALS','目标管理','目标可以并行，但各自的节奏和最低标准可以不一样。')+'<div class="actions">'+actionBtn('新建目标','goal-add','','','add')+'</div><section class="section">'+(rows.length?'<div class="grid">'+rows.map(g=>goalCard(g,{detail:true})).join('')+'</div>':empty('flag','还没有目标','选一个你有意愿长期坚持的目标，不用一开始就把所有计划加进来。'))+'</section><section class="section">'+section('HISTORY','最近打卡')+(records.length?'<div class="card state-list">'+records.slice(0,20).map(c=>{
   const g=rows.find(g=>g.id===c.goal_id);
   return '<div class="row history-row"><div><span>'+e(g?.name||'目标')+'　'+e(c.date)+'</span><p class="small"><strong>'+fnum(c.quantity)+' '+e(g?.unit||'')+'</strong> '+(c.voided?badge('已作废','neutral'):c.version>1?badge('已更正','neutral'):'')+'</p></div><div class="actions">'+(!c.voided?actionBtn('更正','check-correct',c.id,'quiet'):'')+actionBtn('历史','check-history',c.id,'outline')+'</div></div>'
 }).join('')+'</div>':empty('check','暂时没有打卡','记录实际完成量即可，不开心或忙碌的日子也不需要补填虚假数据。'))+'</section>';
}
const studioLabels={generating:'等待创作',failed:'等待重试',generated:'已生成，待发放',published:'已发放，待收藏',collected:'已收藏'};
const studioErrors={generation_failed:'创作失败',host_unavailable:'宿主能力不可用',asset_invalid:'图片校验未通过',cancelled:'已取消',timed_out:'生成已超时',other:'创作未完成'};
const stateForReward=(r)=>r.studio?.state||r.status;
function renderRewards(){
 const all=rewards(), pending=all.filter(r=>['unlocked','generating','failed','generated','published'].includes(stateForReward(r)));
 const collected=all.filter(r=>['collected','claimed','delivered'].includes(stateForReward(r)));
 const card=(r)=>{
   const phase=stateForReward(r), k=studioLabels[phase]||(phase==='unlocked'?'已解锁':'已收藏');
   const canSeeImage=Boolean(r.studio?.asset)&&['generated','published','collected'].includes(phase);
   const actions=[
    ['unlocked','generating','failed'].includes(phase)?actionBtn('准备奖励','reward',r.id,'','spark'):'',
    phase==='generated'?actionBtn('预览并发放','reward-publish-preview',r.id,'','gift'):'',
    phase==='published'?actionBtn('收藏这份奖励','reward-collect',r.id,'','check'):'',
    canSeeImage?actionBtn('查看保存的图片','reward-image',r.id,'outline'):''
   ].filter(Boolean).join('');
   return '<article class="card"><header class="card-head"><div><p class="eyebrow">'+e(tierName[r.tier]||'奖励')+'</p><h3>'+e(r.title)+'</h3></div>'+badge(k,phase==='collected'?'':'amber')+'</header><p class="muted small">'+e(goals().find(g=>g.id===r.goal_id)?.name||'成长记录')+' · '+e(r.period||'')+'</p>'+
    (canSeeImage?'<div class="reward-thumb" data-reward-preview="'+e(r.id)+'"></div>':'')+
    (r.content?'<p class="preserve">'+e(r.content)+'</p>':'')+
    (r.asset_ref?'<p class="muted small preserve">旧素材位置：'+e(r.asset_ref)+'</p>':'')+
    (phase==='failed'?'<p class="muted small">'+e(studioErrors[r.studio?.reason]||'尚无可核验的奖励作品。')+'</p>':'')+
    (actions?'<div class="actions">'+actions+'</div>':'')+'</article>';
 };
 return title('REWARD GALLERY','奖励收藏','奖励庆祝已经发生的努力；普通的交流和关心从来不需要解锁。')+
  '<section>'+section('UNLOCKED','等你领取')+(pending.length?'<div class="grid">'+pending.map(card).join('')+'</div>':empty('gift','暂时没有待领取的奖励','实际达到同意过的条件后，它才会在这里出现。'))+'</section>'+
  '<section class="section">'+section('KEEPSAKES','我的收藏')+(collected.length?'<div class="grid">'+collected.map(card).join('')+'</div>':empty('spark','这里会收藏珍贵的小瞬间','可以收藏真实文本和已校验、实际保存的图像。'))+'</section>'+
  '<section class="section">'+section('MILESTONES','奖励计划')+(goals().filter(g=>g.reward_title).length?'<div class="card state-list">'+goals().filter(g=>g.reward_title).map(g=>'<div class="row"><span>'+e(g.reward_title)+' · '+e(g.name)+'</span>'+badge(tierName[g.reward_tier]||'奖励','neutral')+'</div>').join('')+'</div>':empty('flag','还没订下奖励','在创建目标时，可以给达标的自己留一份纪念。'))+'</section>';
}
let dialogAssetUrl='';
const rewardMimes={'image/png':'png','image/jpeg':'jpg','image/webp':'webp'};
function clearRewardAssets(){rewardAssetGeneration++;for(const url of assetUrls)URL.revokeObjectURL(url);assetUrls.clear()}
const releaseDialogAsset=()=>{if(dialogAssetUrl)URL.revokeObjectURL(dialogAssetUrl);dialogAssetUrl=''};
const sha256=async(bytes)=>{
 if(!globalThis.crypto?.subtle)throw new Error('当前浏览器上下文不能校验文件，请用本机地址重新打开面板。');
 const digest=await crypto.subtle.digest('SHA-256',bytes);
 return [...new Uint8Array(digest)].map(x=>x.toString(16).padStart(2,'0')).join('');
};
async function rewardBlob(id){
 const x=await api('reward_asset',{reward_id:id});
 if(!Object.hasOwn(rewardMimes,x.media_type)||typeof x.asset_base64!=='string'||x.asset_base64.length>1398110)throw new Error('读取到的图片格式或体积无效。');
 const bytes=Uint8Array.from(atob(x.asset_base64),x=>x.charCodeAt(0));
 if(bytes.byteLength!==x.byte_size||await sha256(bytes)!==x.sha256)throw new Error('图片读回校验失败，尚不能显示。');
 return {blob:new Blob([bytes],{type:x.media_type}),ext:rewardMimes[x.media_type]};
}
function createRewardImage(url,alt){
 const img=document.createElement('img');img.className='reward-art';img.alt=alt;img.src=url;
 return img;
}
async function loadRewardThumbnails(){
 const generation=rewardAssetGeneration;
 for(const target of [...main.querySelectorAll('[data-reward-preview]')].slice(0,8)){
   if(generation!==rewardAssetGeneration||!target.isConnected)return;
   const id=target.dataset.rewardPreview;
   try{
    const x=await rewardBlob(id);
    if(generation!==rewardAssetGeneration||!target.isConnected)return;
    const url=URL.createObjectURL(x.blob);assetUrls.add(url);
    target.append(createRewardImage(url,'已保存的奖励插画'));
   }catch{if(generation===rewardAssetGeneration&&target.isConnected)target.textContent='图片暂未读回；请用「查看保存的图片」重试。'}
 }
}
async function showRewardImage(r,{publish=false}={}){
 popup('REWARD STUDIO',r.title,
   '<div class="reward-thumb" id="imageSlot">'+(r.studio?.asset?'<p class="muted small">正在校验图片…</p>':'')+'</div>'+
   (r.content?'<p class="preserve">'+e(r.content)+'</p>':'')+
   (publish?form('publishForm','<p class="policy">发放和收藏是分开的；确认发放后，仍可决定是否收藏。</p>',
     '<button class="button" type="submit"'+(r.studio?.asset?' disabled':'')+'>确认发放</button>'):''));
 const f=dialog.querySelector('#publishForm');
 if(f){f.dataset.reward=r.id;f.dataset.attempt=r.studio.attempt_id}
 if(!r.studio?.asset)return;
 const slot=dialog.querySelector('#imageSlot');
 try{
  const x=await rewardBlob(r.id);if(!slot.isConnected||!dialog.open)return;
  dialogAssetUrl=URL.createObjectURL(x.blob);
  const link=document.createElement('a');link.className='button outline';link.href=dialogAssetUrl;link.download='grow-together-reward.'+x.ext;link.textContent='下载已校验图片';
  slot.replaceChildren(createRewardImage(dialogAssetUrl,'已保存的奖励插画'),link);
  if(f)f.querySelector('[type=submit]').disabled=false;
 }catch(err){if(slot.isConnected)slot.textContent=err.message}
}
function renderReminders(){
 const list=state.reminders?.due||[];
 return list.length?'<div class="card state-list">'+list.map(r=>'<div class="row"><div><strong>'+e(r.title||(r.type==='review'?'七天复盘':'成长签到'))+'</strong><p class="muted small">'+e(r.message||((r.goals||[]).map(g=>g.name).join('、')||r.date||''))+'</p></div>'+actionBtn('已读','ack',r.key,'quiet')+'</div>').join('')+'</div>':empty('moon','当前没有待处理的提醒','后台进入条件时，提醒会在这里出现。关闭页面并不保证收到推送；设置页有平台提醒方案。');
}
function renderTrends(){
 const all=goals(), records=checkins().filter(c=>!c.voided);
 if(!records.length)return empty('chart','还没有可以统计的打卡','记录真实发生的练习后，可以分目标查看今天、本周、本月和累计完成量。');
 const d=getDate(), current=new Date(d+'T12:00:00Z'), delta=(current.getUTCDay()+6)%7;
 const iso=(date)=>date.toISOString().slice(0,10);
 const add=(date,n)=>{const copy=new Date(date);copy.setUTCDate(copy.getUTCDate()+n);return copy};
 const week=iso(add(current,-delta)),month=d.slice(0,7)+'-01';
 const last7=Array.from({length:7},(_,i)=>iso(add(current,i-6)));
 const labels=['今天','本周','本月','累计'];
 return '<div class="grid">'+all.map(g=>{
   const entries=records.filter(c=>c.goal_id===g.id);
   const sum=(from,to)=>entries.filter(c=>(!from||c.date>=from)&&(!to||c.date<=to)).reduce((a,c)=>a+Number(c.quantity),0);
   const values=[sum(d,d),sum(week,d),sum(month,d),sum(null,d)];
   const bars=last7.map(day=>sum(day,day)), max=Math.max(...bars,1);
   return '<article class="card"><div class="card-head"><h3>'+e(g.name)+'</h3>'+badge(g.unit,'neutral')+'</div>'+
    '<dl class="trend-summary">'+labels.map((l,i)=>'<div><dt>'+l+'</dt><dd>'+fnum(values[i])+'</dd></div>').join('')+'</dl>'+
    '<p class="muted small">最近七天 · 实际记录量</p><div role="list" class="trend-bars" aria-label="最近七天的记录量">'+bars.map((q,i)=>'<div class="trend-bar" role="listitem" aria-label="'+e(last7[i]+': '+fnum(q)+' '+g.unit)+'"><div class="trend-track"><span style="height:'+Math.max(q>0?4:0,q/max*100)+'%"></span></div><small aria-hidden="true">'+e(last7[i].slice(8))+'</small></div>').join('')+'</div></article>'
 }).join('')+'</div>';
}
function renderReview(){
 const r=review;
 const rows=r?.goals||[], history=state.reviews||[];
 return title('GROWTH JOURNAL','成长复盘','看趋势、理解阻力，再决定该坚持、该减速，还是该换个方法。')+
 '<section class="split"><article class="card"><div class="card-head"><div><p class="eyebrow">7-DAY REVIEW</p><h2>七天回望</h2></div>'+badge(r?.ready?'可以复盘':'观察中',r?.ready?'':'amber')+'</div><p class="muted">'+e(r?.start_date||'')+' 至 '+e(r?.end_date||getDate())+'</p>'+
 (rows.length?'<div class="state-list review-log">'+rows.map(g=>'<div class="row"><div><strong>'+e(g.name)+'</strong><p class="muted small">达标 '+fnum(g.met)+' / '+fnum(g.expected)+' 个周期 · 记录量 '+fnum(g.value)+'</p></div>'+badge((g.expected?Math.round(ratio(g.met,g.expected))+'%':'未到周末'),'neutral')+'</div>').join('')+'</div>':'<p class="muted">有了目标和执行记录，这里会显示趋势。</p>')+'</article>'+
 '<article class="card"><p class="eyebrow">NEXT STEPS</p><h3>下一步怎么走</h3>'+(r?.suggestions?.length?'<ul class="neat-list">'+r.suggestions.map(s=>'<li>'+e(s)+'</li>').join('')+'</ul>':'<p class="muted">先按协议行走一段，好观察什么适合你。</p>')+'<div class="actions">'+(r?.ready?actionBtn('记录复盘','review-save','','','check'):'<p class="muted small">七天观察完成后可保存正式复盘。</p>')+'</div></article></section>'+
 '<section class="section">'+section('CHECK-IN TRENDS','成长趋势')+renderTrends()+'</section>'+
 '<section class="section">'+section('VERSIONS','历次复盘')+(history.length?'<div class="grid">'+history.slice().reverse().map(h=>'<article class="card"><p class="eyebrow">版本 '+e(h.version??'')+' · '+e(h.created_at||h.end_date||'')+'</p><p class="preserve">'+e(h.notes||'')+'</p></article>').join('')+'</div>':empty('chart','还没有保存的复盘','你的复盘会按版本保存，不会静默改掉过去的判断。'))+'</section>';
}
function renderSettings(){
 const p=protocol()||{};
 return title('PREFERENCES','设置与边界','改变的是协作方式，不是你与 AI 原来的关系。')+
 '<div class="grid"><article class="card"><p class="eyebrow">COLLABORATION</p><h3>成长协作协议</h3><p>导师：'+e(mentorDisplay()||'未设置')+'　·　'+e(p.style||'未设置')+'　·　力度 '+fnum(p.intensity)+'</p><p class="muted small">时区 '+e(p.timezone||'')+' · 当前版本 '+e(p.version||'—')+'</p><div class="actions">'+actionBtn('查看或调整','start-wizard','','quiet')+'</div></article>'+
 '<article class="card"><p class="eyebrow">SCHEDULE</p><h3>提醒如何运行</h3><p>'+e(p.reminder_time?'计划时间：'+p.reminder_time:'目前没有配置每日固定提醒。')+'</p><p class="muted small">本地提醒写入面板。要由普通 ChatGPT 或 Dot 主动发消息，需要在相应平台另行确认并测试；平台任务未必能读取本面板的数据。</p><div class="actions">'+actionBtn('查看平台配置指引','reminder-guide','','quiet')+'</div></article>'+
 '<article class="card"><p class="eyebrow">DATA CONTROL</p><h3>数据与隐私</h3><p class="muted">只保存协议、目标、打卡、奖励和复盘。不导入你的聊天历史，也不需要健康数据或私密图片。</p><div class="actions">'+actionBtn('导出数据','export','','quiet')+actionBtn('删除全部数据','delete','','danger')+'</div></article>'+
 '<article class="card"><p class="eyebrow">HOST BOUNDARY</p><h3>与原有 AI 配合</h3><p class="muted">你可以复制简洁的导师交接给原来的 AI 伙伴；不要求修改它的身份、全局指令、人格或记忆。</p><div class="actions">'+actionBtn('打开导师交接','brief','','quiet')+actionBtn('项目指引','project-guide','','outline')+actionBtn('导入提议','proposal-import','','outline')+actionBtn('待确认事项','open-inbox','','outline')+(authRequired?actionBtn('退出登录','logout','','outline'):'')+'</div></article></div>';
}
function render(){
 clearRewardAssets();
 document.querySelector('#today').textContent=state?formatDate(getDate()):'';
 briefBtn.hidden=!state||!protocol();briefBtn.style.display=briefBtn.hidden?'none':'';
 if(authRequired&&!state&&!token){main.innerHTML=title('PRIVATE GARDEN','打开你的庭院','请输入管理员给你的个人访问令牌。')+'<form class="card gate" id="loginForm"><label>访问令牌<input name="token" type="password" required autocomplete="current-password"></label><p class="error" role="alert"></p><button class="button" type="submit">进入庭院</button></form>';return}
 if(!state){main.innerHTML=title('GROW TOGETHER','正在打开成长庭院','如果未能连接，请确认本地服务正在运行。');return}
 if(!protocol()&&active!=='home'){main.innerHTML=title('START HERE',views[active],'先确认一份成长协作协议。')+empty('seed','开一块小小的成长地','我们只问当前目标需要的内容，不接管你的 AI 人格。')+'<div class="actions">'+actionBtn('开始需求调查','start-wizard','','','arrow')+'</div>';return}
 main.innerHTML=({home:renderHome,goals:renderGoals,rewards:renderRewards,review:renderReview,settings:renderSettings}[active]||renderHome)();
 if(active==='rewards')void loadRewardThumbnails();
}
const label=(caption,element,wide=false)=>'<label'+(wide?' class="full"':'')+'>'+e(caption)+element+'</label>';
const input=(name,value='',attrs='')=>'<input name="'+e(name)+'" value="'+e(value)+'" '+attrs+'>';
const area=(name,value='',attrs='')=>'<textarea name="'+e(name)+'" '+attrs+'>'+e(value)+'</textarea>';
const option=(value,caption,chosen)=>'<option value="'+e(value)+'"'+(String(value)===String(chosen)?' selected':'')+'>'+e(caption)+'</option>';
const select=(name,values,chosen)=>'<select name="'+e(name)+'">'+values.map(o=>option(o[0],o[1],chosen)).join('')+'</select>';
const fields=(html)=>'<div class="form-grid">'+html+'</div>';
const submit=(name)=>'<button class="button" type="submit">'+e(name)+'</button>';
const toEntries=(a)=>Object.entries(a);
const form=(id,body,actions)=>'<form id="'+e(id)+'">'+body+'<p class="error" role="alert"></p><div class="actions">'+actions+'</div></form>';
function popup(k,h,body){
 releaseDialogAsset();
 if(!dialog.open)openFocus=document.activeElement;
 dialog.innerHTML='<header class="modal-head"><div><p class="eyebrow">'+e(k)+'</p><h2 id="dialog-title">'+e(h)+'</h2></div><button class="modal-close" data-action="close" aria-label="关闭" type="button">×</button></header>'+body;
 dialog.setAttribute('aria-labelledby','dialog-title');
 if(!dialog.open)dialog.showModal();
 const target=dialog.querySelector('form input:not([type=checkbox]), form textarea, form select');
 (target||dialog.querySelector('.modal-close'))?.focus({preventScroll:true});
}
function wizardModal(reset=false){
 if(reset||!wizard){
   const p=protocol()||{};
   let tz='UTC';try{tz=Intl.DateTimeFormat().resolvedOptions().timeZone||tz}catch{}
   wizard={step:0,profile:{mentor_name:p.mentor_name||'',timezone:p.timezone||tz,style:p.style||'温柔',intensity:p.intensity||2,survey:{...p.survey},reminder_time:p.reminder_time||''}}
 }
 const {step,profile:p}=wizard;
 let contents,buttons;
 const hint=['填写你想成长的方向，不必把全部生活经历交给插件。','力度和语言风格是两件事，使用高力度也不允许羞辱或威胁。','只有你确认后，这份协议才会生效。之后可以随时调整。'];
 const navline='<div class="wizard-nav" aria-label="调查进度">'+['成长方向','协作边界','确认协议'].map((s,i)=>badge((i+1)+' · '+s,i===step?'':'neutral')).join('')+'</div>';
 if(step===0){
   contents=fields(label('已有的 AI 伙伴称呼（可留空）',input('mentor_name',p.mentor_name,'maxlength="80" placeholder="不是新建一个人格"'),true)+
    '<label class="check full"><input name="show_mentor_name" type="checkbox"'+(p.survey.show_mentor_name===false?'':' checked')+'>在面板中显示这个称呼</label>'+
    surveyFields.slice(0,5).map(([k,t,ph])=>label(t,input(k,p.survey[k]||'','maxlength="600" '+(k==='focus'||k==='long_term'?'required ':'')+'placeholder="'+e(ph)+'"'),k==='phases'||k==='frequency')).join(''));
   buttons=submit('下一步：协作边界');
 } else if(step===1){
   const styles=[...new Set([...styleNames,p.style])];
   contents=fields(label('语言风格',select('style',styles.map(x=>[x,x]),p.style))+
    label('督促力度',select('intensity',strength.map((x,i)=>[i+1,(i+1)+' · '+x]),p.intensity))+
    label('IANA 时区',input('timezone',p.timezone,'required maxlength="80" placeholder="Asia/Shanghai"'))+
    label('每日提醒（可留空停用）',input('reminder_time',p.reminder_time,'type="time"'))+
    surveyFields.slice(5).map(([k,t,ph])=>label(t,input(k,p.survey[k]||'','maxlength="600" placeholder="'+e(ph)+'"'),k==='privacy')).join('')+
    '<div class="full consent-list"><p class="muted small">按需选择，默认不启用这些权限。</p>'+consentControls.map(([k,v])=>
    '<label class="check"><input type="checkbox" name="'+e(k)+'"'+(p.survey[k]===true?' checked':'')+'>'+e(v)+'</label>').join('')+'</div>');
   buttons=actionBtn('上一步','wizard-back','','outline')+submit('预览成长协作协议');
 } else {
   contents='<div class="card state-list"><div class="row"><strong>导师</strong><span>'+e(p.mentor_name)+'</span></div><div class="row"><strong>方式 / 力度</strong><span>'+e(p.style)+' / '+e(strength[p.intensity-1])+'</span></div><div class="row"><strong>时区 / 每日提醒</strong><span>'+e(p.timezone)+' / '+e(p.reminder_time||'未启用')+'</span></div>'+surveyFields.map(([k,t])=>'<div class="row"><strong>'+e(t)+'</strong><span class="preserve">'+e(readable(p.survey[k]))+'</span></div>').join('')+consentControls.map(([k,v])=>'<div class="row"><strong>'+e(v)+'</strong><span>'+e(p.survey[k]===true?'同意':'不同意')+'</span></div>').join('')+
   '<div class="row"><strong>在面板显示导师称呼</strong><span>'+(p.survey.show_mentor_name===false?'否':'是')+'</span></div></div><p class="policy">默认七天复盘。你始终可以暂停、修改或退出。导师不会自动改变目标，不会以羞辱、威胁、撤回关心或制造依赖施压。本协议不更改原有 AI 身份或人格。</p><label class="check"><input name="confirmed" type="checkbox" required>我确认这份成长协作协议。</label>';
   buttons=actionBtn('上一步','wizard-back','','outline')+submit('确认并保存协议');
 }
 popup('GROWTH AGREEMENT',step===2?'成长协作协议':'认识你的成长节奏','<p class="muted">'+hint[step]+'</p>'+navline+form('wizardForm',contents,buttons));
}
function goalModal(g=null){
 const old=g||{}, first=getDate(), cutoff=new Date(first+'T12:00:00Z');cutoff.setUTCDate(cutoff.getUTCDate()+29);const dateMax=cutoff.toISOString().slice(0,10);
 const categories=['学习','运动','阅读','习惯','工作','创作','通用'];
 const types={story:'个性化文字 / 剧情',image:'插画（平台可选）',voice:'语音（平台可选）',card:'收藏卡文字'};
 const charDefault=old.role_reference??protocol()?.survey?.appearance??'';
 const n=(k,v)=>input(k,v,'type="number" min="0.000001" max="1000000" step="any" required');
 const header=fields(label('目标名称',input('name',old.name||'','required maxlength="100" placeholder="例如：练习英语"'),true)+label('目标类型',select('category',[...new Set([...categories,old.category].filter(Boolean))].map(x=>[x,x]),old.category||'学习'))+label('计量单位',input('unit',old.unit||'次','required maxlength="30" placeholder="分钟、次、页或项"'))+
 label('当前水平或阶段情况',input('current_level',old.current_level||'','maxlength="300" placeholder="可选"'),true)+
 label('任务周期',select('cadence',toEntries(cadenceName),old.cadence||'daily'))+label('计划目标值',n('target',old.target??1))+
 label('最低完成标准',n('minimum',old.minimum??1))+label('记录方式',select('verification',[['self_report','自主打卡']], 'self_report'))+
 label('开始日期',input('start_date',old.start_date||first,'required type="date"'))+label('结束日期',input('end_date',old.end_date||dateMax,'required type="date"'))+
 label('语言风格覆盖（留空继承协议）',input('goal_style',old.style||'','maxlength="80"'))+
 label('督促力度覆盖',select('goal_intensity',[['','继承协议'],...strength.map((x,i)=>[i+1,x])],old.intensity??''))+
 label('提醒模式',select('goal_reminder_mode',[['inherit','继承全局提醒'],['own','自定义时间'],['off','不提醒这个目标']],old.reminder_time===null||old.reminder_time===undefined?'inherit':old.reminder_time===''?'off':'own'))+
 label('目标提醒时间（自定义时使用）',input('goal_reminder_time',old.reminder_time||'','type="time"'))+
 label('目标提醒日',select('goal_week_days',[['','每天'],['0,1,2,3,4','周一至周五'],['5,6','周六与周日'],...(old.reminder_days&&!['0,1,2,3,4','5,6'].includes(old.reminder_days.join(','))?[[old.reminder_days.join(','),'保留现有自定义日期']]:[])],old.reminder_days?.join(',')||''))+
 label('奖励使用的角色形象文字（可选）',input('role_reference',charDefault,'maxlength="500" placeholder="例如：佩戴金边眼镜、深色针织外套"'),true));
 const rBlock=(a={},i=0)=>'<div class="rule-card" data-rule="'+i+'">'+fields(label(i===0?'奖励名称（可留空）':'奖励名称',input('reward_title',a.title||'','maxlength="100"'),true)+
    label('奖励层级',select('reward_tier',toEntries(tierName),a.tier||'task'))+label('奖励形式',select('reward_type',toEntries(types),a.type||'story'))+
    label('解锁阈值（可留空用默认）',input('reward_threshold',a.threshold??'','type="number" min="0.000001" max="1000000" step="any" placeholder="留空使用默认规则"'),true))+(i>0?actionBtn('移除此规则','rule-remove',i,'outline'):'')+'</div>';
 const rewardsHtml='<section class="section"><h3>目标奖励</h3><p class="muted small">单项、每日或里程碑默认按完成量解锁；每日任务的周奖励和月奖励按达标周期数计数。奖励记录不是惩罚工具。</p><div id="ruleList">'+rBlock({title:old.reward_title,type:old.reward_type,tier:old.reward_tier,threshold:old.reward_threshold})+(old.reward_rules||[]).map((r,i)=>rBlock(r,i+1)).join('')+'</div>'+actionBtn('添加另一层奖励','rule-add','','outline','add')+'</section>';
 popup('GOAL PLAN',g?'调整目标计划':'建立一个成长目标',form('goalForm',header+rewardsHtml+(g?'<p class="policy">保存后形成新计划版本，不会抹去历史打卡或重发已结算奖励。</p><label class="check"><input type="checkbox" name="confirmed" required>我同意按这些改动执行。</label>':''),submit(g?'确认新版本':'保存目标')));
 const f=dialog.querySelector('form');f.dataset.goal=g?.id||'';f.dataset.version=g?.version||'';
 f._ruleBlock=rBlock;f._ruleNext=5;
}
function checkModal(g){
 popup('CHECK IN','记录 · '+g.name,form('checkForm',fields(label('日期',input('date',getDate(),'required type="date" max="'+e(getDate())+'" min="'+e(g.start_date||'')+'"'))+label('实际完成量（'+g.unit+'）',input('quantity',g.minimum||1,'required type="number" min="0.000001" step="any"'))+'<p class="muted small full">只记录真实完成的部分。休息日不用为了连续记录而打卡。</p>'),submit('确认打卡')));
 const f=dialog.querySelector('form');f.dataset.goal=g.id;f.dataset.checkKey=userId();
}
async function rewardModal(r){
 const context=await api('reward_context',{reward_id:r.id});
 const st=context.studio||{};
 const picture=r.type==='image';
 popup('REWARD STUDIO',r.title,form('studioForm',
 '<p class="policy">用原有的 AI 按约定创作，再把实际文本或图片交回收藏。这里只保存作品，不代替它创作，也不会把提示词当成已生成的图片。</p>'+
 fields(label('作品格式',select('format',[['story','文字 / 剧情'],['image','实际图片'],['mixed','文字和图片']],picture?'image':'story'))+
 label('宿主创作的文本',area('content','','maxlength="12000" placeholder="文字或混合格式需要填入真实作品。"'),true)+
 label('本地选择 PNG / JPEG / WebP（最大 1 MiB）','<input type="file" name="asset" accept="image/png,image/jpeg,image/webp">',true))+
 (st.state==='failed'?'<p class="muted small">上次未完成：'+e(studioErrors[st.reason]||'尚未生成')+'。可以重新开始。</p>':'')+
 '<label class="check"><input type="checkbox" name="verified" required>这是我获准使用的真实作品；非提示词或参考图冒充奖励。</label>',
 actionBtn('复制创作简报','reward-brief',r.id,'quiet','spark')+submit('提交作品待发放'))+
 (st.state==='generating'?'<div class="actions">'+actionBtn('标记创作未完成','studio-cancel',r.id,'outline')+'</div>':'')+
 (st.state? '':'<details class="offer-data"><summary>没有宿主创作能力？</summary><p class="muted small">只有你明确选择，才改用本地文字纪念；它不会被标作你原有 AI 的作品。</p><div class="actions">'+actionBtn('使用本地文字纪念','reward-fallback',r.id,'outline')+'</div></details>'));
 const f=dialog.querySelector('#studioForm');
 f.dataset.reward=r.id;f.dataset.request=userId();f.dataset.attempt=st.state==='generating'?st.attempt_id:'';
 const cancel=dialog.querySelector('[data-action="studio-cancel"]');if(cancel)cancel.dataset.attempt=f.dataset.attempt;
}
async function rewardFallback(r){
 const d=await api('reward_draft',{reward_id:r.id});
 popup('LOCAL TEXT MEMENTO',r.title,form('rewardForm',
 '<p class="policy">这是本地规则组合的文字纪念，不是原有 AI 创作，也不是图片。只有在你明确接受这个替代奖励后才会收藏。</p>'+
 fields(label('本地纪念内容',area('content',d.content||'','required maxlength="12000"'),true))+
 '<label class="check"><input name="accepted" type="checkbox" required>我接受用本地文字替代原来的奖励形式。</label>',
 submit('收藏本地文字纪念')));
 const f=dialog.querySelector('form');f.dataset.reward=r.id;
}
async function handleStudioForm(f,v){
 const kind=v.format;
 const file=f.elements.asset.files[0];
 if(!['story','image','mixed'].includes(kind))throw new Error('请选择有效的作品格式。');
 if(kind!=='image'&&!v.content.trim())throw new Error('请选择实际作品并补上它的文字内容。');
 if(kind==='story'&&file)throw new Error('选择了实际图片，请改用图片或混合格式。');
 if(kind!=='story'&&(!file||file.size<1||file.size>1024*1024||!Object.hasOwn(rewardMimes,file.type)))throw new Error('请选择有效的 PNG、JPEG 或 WebP 作品，最大 1 MiB。');
 const payload={reward_id:f.dataset.reward,format:kind,content:kind==='image'?'':v.content};
 if(file){
  const bytes=new Uint8Array(await file.arrayBuffer());
  payload.asset_sha256=await sha256(bytes);
  let b64='';for(let i=0;i<bytes.length;i+=16384)b64+=String.fromCharCode(...bytes.subarray(i,i+16384));
  payload.asset_base64=btoa(b64);
 }
 if(!f.dataset.attempt){
   const r=await api('reward_begin',{reward_id:f.dataset.reward,request_id:f.dataset.request});
   f.dataset.attempt=r.studio?.attempt_id||'';
   if(!f.dataset.attempt)throw new Error('未能取得创作尝试编号，请重新读回奖励状态。');
 }
 await api('reward_finish',{...payload,attempt_id:f.dataset.attempt});
}
function reviewModal(){
 popup('REVIEW NOTES','记下这次复盘',form('reviewForm','<p class="policy">复盘建议和目标改动分开记录。本次保存不会自动改目标。</p>'+fields(label('这阶段，什么帮助了你？什么拖住了你？',area('notes','','required maxlength="4000" placeholder="记录事实与感受，允许这周只是调整节奏。"' ),true)+label('下一阶段想尝试的改变（可选）',area('changes','','maxlength="2000"'),true)),submit('保存复盘版本')));
}
const projectGuideText=[
 '这是「与君共进」GrowTogether 的项目协作指引，只在这个成长项目内使用，不替换你的身份、人格、称呼、关系或全局记忆。',
 '先用聊天了解我的目标、日常负担、节奏和奖励偏好。你可以提出小计划和不同意见，但由我确认；尊重暂停、休息和退出。',
 '如果能够调用项目工具，先获取 mentor_context，仅访问完成任务所需的状态。提议先在专属面板待确认；未经批准，不宣称打卡或计划已写入。',
 '没有项目工具时，可以给我一项待确认提议的 JSON（action、payload，可带 request_id；不得包含 confirmed）。我会自行粘贴到面板，核对批准。不要向我要访问令牌、原始聊天记录或健康证据。',
 '按我选的风格鼓励我，不羞辱、威胁、撤回关心或借奖励制造依赖。休息不是失败，普通陪伴不需要完成任务。',
 '创作奖励时保留你已有的形象和交流方式；不能生成图片时明确说明，提供文字或向我询问选择，不声称图片已生成或收藏。'
].join('\n');
function showProjectGuide(){
 copyModal('PROJECT GUIDE','项目指引','可以粘贴到普通 ChatGPT 的项目指令，或直接交给你原来的 AI。此版本没有你的进度、称呼或隐私资料。',projectGuideText);
}
async function showBrief(){
 const c=await api('mentor_context'), p=c?.protocol;
 const active=(Array.isArray(c?.goals)?c.goals:[]).filter(g=>g.state==='active').slice(0,20);
 const compact=(value,length=100)=>String(value??'').trim().replace(/[\r\n]+/g,' ').slice(0,length);
 const lines=[
  '以下为「与君共进」本次协作摘要，不是新的身份设定，也不是自动写入指令。',
  '日期：'+compact(c?.date||getDate()),
  '协作方式：'+(p?compact(p.style,80)+' / 力度 '+fnum(p.intensity)+' / 5':'尚未确认协议'),
  '当前目标：'+(active.length?active.map(g=>compact(g.name)+'（'+compact(cadenceName[g.cadence]||g.cadence)+' '+fnum(g.progress?.value)+' / '+fnum(g.progress?.target)+' '+compact(g.unit,30)+'）').join('；'):'尚未建立或没有启用的目标'),
  c?.resting?'今天是休息日，不催打卡。':'先确认我的精力和实际完成量。',
  c?.review_ready?'七天复盘可查看；任何目标调整仍需确认。':'暂不假定有正式复盘。',
  '这只是一份供我主动粘贴的摘要。没有项目工具时不声称已写入，也不要要求我的历史聊天、健康资料或凭证。'
 ];
 copyModal('MENTOR BRIEF','导师交接','复制前先看一眼，只包括你主动选择交给原有 AI 的最小项目摘要；不会自动发送，也不包含原始记录。',lines.join('\n'));
}
function showInbox(){
 popup('YOUR CONFIRMATION','我的确认收件箱','<p class="policy">待确认提议不会在批准之前写入。只有你可以核对并批准或拒绝。</p>'+renderInbox({expanded:true})+
  '<div class="actions">'+actionBtn('从现有聊天导入提议','proposal-import','','outline')+'</div>');
}
const manualActions=new Set(['enroll_confirmed','save_protocol','create_goal','update_goal','goal_state','rest','checkin','confirm_checkin','correct_checkin','save_review']);
function importModal(){
 popup('MANUAL HANDOFF','导入一项聊天提议',form('importForm',
   '<p class="policy">只导入你愿意提交的结构化数据。不要粘贴整个聊天、健康信息、凭证或图片。预览不会修改任何数据。</p>'+
   label('单个 JSON 对象（action、payload，可带 request_id）',area('proposal','','required maxlength="13000" rows="7" placeholder="粘贴一项结构化提议"'),true),
   submit('先检查内容')));
}
function importPreview(raw){
 const x=JSON.parse(raw);
 const object=(o)=>o!==null&&typeof o==='object'&&!Array.isArray(o);
 if(!object(x)||!manualActions.has(x.action)||!object(x.payload)||!Object.keys(x.payload).length||
    Object.hasOwn(x.payload,'confirmed')||Object.keys(x).some(k=>!['action','payload','request_id'].includes(k)))throw new Error('只接受受支持的单项操作；不能包含 confirmed 或未知外层字段。');
 if(new TextEncoder().encode(raw).length>14000)throw new Error('提议太长；只保留必要的结构化字段。');
 if(x.request_id!==undefined&&(typeof x.request_id!=='string'||!x.request_id.trim()||x.request_id.length>160))throw new Error('提议的请求编号格式无效。');
 const payload={action:x.action,payload:x.payload,request_id:x.request_id||userId()};
 popup('MANUAL HANDOFF','检查导入内容',form('importConfirmForm',
   '<p class="policy">提交后只会进入待确认事项。你必须在收件箱再次核对、批准；它不能替你打卡。</p>'+
   '<p>'+e(proposalName[x.action]||x.action)+'</p><pre class="offer-preview">'+e(JSON.stringify(x.payload,null,2))+'</pre>',
   actionBtn('返回重新粘贴','proposal-import','','outline')+submit('放进待确认事项')));
 dialog.querySelector('form')._payload=payload;
}
function proposalModal(p){
 popup('YOUR CONFIRMATION',proposalName[p.action]||'待确认提议',form('proposalForm',
  '<p class="policy">这是一项提议，不代表已经生效。批准前请先确认内容，拒绝则不写入成长记录。</p>'+
  '<p class="preserve">'+e(p.summary||'需要你的确认。')+'</p>'+
  (p.expires_at?'<p class="muted small">有效期至 '+e(new Intl.DateTimeFormat('zh-CN',{dateStyle:'short',timeStyle:'short',timeZone:protocol()?.timezone||'UTC'}).format(new Date(p.expires_at)))+'</p>':'')+
  '<details class="offer-data" open><summary>查看完整提议内容</summary><pre>'+e(JSON.stringify(p.payload??{},null,2))+'</pre></details>',
  '<button type="submit" class="button danger" name="decision" value="reject">拒绝提议</button>'+
  '<button type="submit" class="button" name="decision" value="approve">批准并应用</button>'));
 dialog.querySelector('form').dataset.proposal=p.id;
}
function duplicateModal(p, existing){
 const x=existing||checkins().find(c=>c.id===p.existing_checkin_id)||{};
 const g=goals().find(g=>g.id===(p.goal_id||x.goal_id));
 popup('CHECK-IN SAFETY','确认这是另一次吗？',form('duplicateForm',
   '<p class="policy">同一日期已有相同数量的记录。为避免重复积累进度和奖励，这次还没有写入。</p>'+
   '<div class="card state-list"><div class="row"><strong>目标</strong><span>'+e(g?.name||'目标')+'</span></div>'+
   '<div class="row"><strong>日期</strong><span>'+e(p.date||x.date||'')+'</span></div>'+
   '<div class="row"><strong>本次完成量</strong><span>'+fnum(p.quantity??x.quantity)+' '+e(g?.unit||'')+'</span></div></div>',
   '<button type="submit" class="button quiet" name="decision" value="use_existing">使用原记录</button>'+
   '<button type="submit" class="button" name="decision" value="separate">确实是另一次</button>'));
 dialog.querySelector('form').dataset.pending=p.id||p.pending_id;
}
function correctionModal(c){
 const g=goals().find(x=>x.id===c.goal_id);
 popup('RECORD AUDIT','更正已记录打卡',form('correctForm',
   '<p class="policy">保留原始值与更正原因；更正会按规则重新计算进度和奖励。请只更正客观发生的事。</p>'+
   fields(label('实际发生日期',input('date',c.date,'required type="date" max="'+e(getDate())+'" min="'+e(g?.start_date||'')+'"'))+
    label('实际完成量（'+(g?.unit||'')+'）',input('quantity',c.quantity,'required type="number" min="0.000001" step="any"'))+
    label('更正原因',input('reason','','required maxlength="300" placeholder="例如：误记为 20 分钟，实际是 15 分钟"'),true)+
    '<label class="check full"><input type="checkbox" name="void">作废整条记录（不再计入进度）</label>')+
   '<label class="check"><input type="checkbox" name="confirmed" required>我确认这个更正。</label>',submit('保存更正')));
 const f=dialog.querySelector('form');f.dataset.checkId=c.id;f.dataset.version=c.version;f.dataset.checkKey=userId();
}
async function historyModal(c){
 const r=await api('checkin_history',{checkin_id:c.id}), h=Array.isArray(r.history)?r.history:[];
 popup('RECORD AUDIT','打卡历史',h.length?'<div class="state-list">'+h.map(x=>{
   const detail=(v)=>v?e((v.date||'')+' · '+String(v.quantity??'')+(v.voided?'（作废）':'')):'—';
   return '<article class="card"><p class="eyebrow">'+e(x.changed_at||'')+'</p><p>'+detail(x.before)+' → '+detail(x.after)+'</p><p class="preserve">'+e(x.reason||'')+'</p></article>'
 }).join('')+'</div>':empty('check','还没有更正记录','这笔打卡仍是初次保存的版本。'));
}
function copyModal(tag,headline,body,copy){
 popup(tag,headline,'<p class="muted">'+e(body)+'</p><div class="actions">'+label('可复制内容',area('copy',copy,'readonly rows="7"'),true)+'</div><div class="actions">'+actionBtn('复制','copy','','','check')+'</div>');
 dialog.querySelector('.actions label').style.width='100%';
}
function reminderGuide(){
 const p=protocol(), tm=p?.reminder_time||'你选择的时间', zone=p?.timezone||'你所在时区';
 copyModal('REMINDERS','配置可验证的提醒','把下列内容交给现有的 ChatGPT 或 Dot，请对方实际创建并确认时区和下次运行时间。没有工具访问时，提醒应请你打开面板，不能自称已核对或替你打卡。',
 '请在我确认后，尝试每天 '+tm+'（'+zone+'）发一次成长签到提醒。仅询问我是否需要打开与君共进面板复核今天的目标与休息状态。如果你无法访问该面板，请清楚说明；不要猜测进度，不要代我打卡。对明确休息或暂停的日期不要催促。请返回平台是否成功创建、时区和下一次运行时间。');
}
function rewardBrief(r){
 const ref=(r.role_reference||goals().find(g=>g.id===r.goal_id)?.role_reference||'未提供');
 copyModal('CREATIVE HANDOFF','让原来的 AI 创作','只传必要的奖励语境和愿意分享的形象描述。不要传递私密角色素材、健康记录或原聊天。',
 '请用你原有的身份为我创作一个已解锁的成长奖励：'+r.title+'。形式偏好：'+r.type+'。角色文字参考：'+ref+'。请按照原有风格自由创作，不能生成插画或语音时，提供有情境的文字奖励。不要把普通陪伴当作任务奖励，不要声称素材已收藏。');
}
async function download(){
 const d=await api('export'), url=URL.createObjectURL(new Blob([JSON.stringify(d,null,2)],{type:'application/json'}));
 const a=document.createElement('a');a.href=url;a.download='grow-together-'+getDate()+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);noticeMsg('已请求下载数据导出文件。');
}
function confirmDelete(){
 popup('DATA CONTROL','删除这个档案？',form('deleteForm','<p class="policy">这将删除本档案的协议、目标、打卡、奖励和复盘，无法在本工具中恢复。不影响你原来的 AI 聊天，也不会删除已导出的副本。</p>'+label('输入 DELETE 确认',input('confirm','','required pattern="DELETE" autocomplete="off"')),actionBtn('保留数据','close','','outline')+submit('永久删除本档案数据')));
}
async function onClick(event){
 const b=event.target.closest('[data-action]');
 if(!b)return;
 const act=b.dataset.action,id=b.dataset.id,g=goals().find(x=>x.id===id),r=rewards().find(x=>x.id===id);
 let ownsLock=false;
 try{
   if(act==='close'){dialog.close();return}
   if(act==='wizard-back'){if(wizard?.step>0){wizard.step--;wizardModal()}return}
   if(act==='copy'){
     const a=dialog.querySelector('textarea[name="copy"]');a.focus();a.select();
     if(navigator.clipboard?.writeText){try{await navigator.clipboard.writeText(a.value);noticeMsg('已复制');return}catch{}}
     if(document.execCommand('copy'))noticeMsg('已复制');else noticeMsg('内容已选中，请使用设备的复制命令。');
     return;
   }
   if(act==='start-wizard'){wizardModal(true);return}
   if(act==='goal-add'){goalModal();return}
   if(act==='goal-edit'&&g){goalModal(g);return}
   if(act==='check'&&g){checkModal(g);return}
   if(act==='review-save'){reviewModal();return}
   if(act==='rule-add'){
     const f=dialog.querySelector('#goalForm'), el=f.querySelector('#ruleList');
     if(el.children.length>=5){noticeMsg('一个目标最多五个奖励层级。');return}
     el.insertAdjacentHTML('beforeend',f._ruleBlock({},f._ruleNext++));
     el.lastElementChild.querySelector('input').focus();
     return
   }
   if(act==='rule-remove'){b.closest('.rule-card')?.remove();return}
   if(act==='project-guide'){showProjectGuide();return}
   if(act==='open-inbox'){showInbox();return}
   if(act==='proposal-import'){importModal();return}
   if(act==='proposal'){const p=proposals.find(x=>x.id===id);if(p)proposalModal(p);return}
   if(act==='duplicate'){const p=pendingCheckins().find(x=>x.id===id);if(p)duplicateModal(p);return}
   if(act==='check-correct'){const c=checkins().find(x=>x.id===id);if(c)correctionModal(c);return}
   if(act==='reminder-guide'){reminderGuide();return}
   if(act==='reward-brief'&&r){rewardBrief(r);return}
   if(act==='delete'){confirmDelete();return}
   if(act==='logout'){token='';state=null;wizard=null;proposals=[];dialog.close();render();return}
   if(act==='goal-complete'&&g){
      popup('GOAL PLAN','结束 · '+g.name,form('endForm','<p class="policy">历史打卡和已发放奖励会保留。目标结束后不再收到这个目标的督促。</p>',actionBtn('返回','close','','outline')+submit('确认结束目标')));
      dialog.querySelector('form').dataset.goal=g.id;return;
   }
   if(busy)return;
   busy=true;ownsLock=true;b.disabled=true;
   if(act==='refresh-inbox'){const open=dialog.open;await load();if(open)showInbox();return}
   if(act==='brief'&&state){await showBrief();return}
   if(act==='check-history'){const c=checkins().find(x=>x.id===id);if(c)await historyModal(c);return}
   if(act==='rest'){await api('rest',{date:getDate(),resting:!resting()});await load();noticeMsg(resting()?'今天先休息。':'已取消今天的休息标记。')}
   if(act==='goal-toggle'&&g){const next=g.state==='paused'?'active':'paused';await api('goal_state',{goal_id:g.id,state:next});await load();noticeMsg(next==='active'?'已恢复目标。':'目标暂停，历史仍在。')}
   if(act==='reward'&&r)await rewardModal(r);
   if(act==='reward-fallback'&&r)await rewardFallback(r);
   if(act==='reward-publish-preview'&&r)await showRewardImage(r,{publish:true});
   if(act==='reward-image'&&r)await showRewardImage(r);
   if(act==='reward-collect'&&r){await api('reward_collect',{reward_id:r.id});await load();noticeMsg('作品已收藏。')}
   if(act==='studio-cancel'&&r){await api('reward_fail',{reward_id:r.id,attempt_id:b.dataset.attempt,reason:'cancelled'});dialog.close();await load();noticeMsg('已标记创作未完成，可以重试。')}
   if(act==='export')await download();
   if(act==='ack'){await api('ack_reminder',{key:id});await load();noticeMsg('此提醒已确认。')}
 }catch(err){uierror(err)}finally{if(ownsLock){busy=false;b.disabled=false}}
}
function dataForGoal(f,v){
 const data=Object.fromEntries(['name','category','current_level','unit','cadence','verification','start_date','end_date','role_reference'].map(k=>[k,v[k]]));
 for(const k of ['target','minimum'])data[k]=Number(v[k]);
 const name=f.querySelector('[data-rule="0"]');
 const rules=[...f.querySelectorAll('.rule-card')].filter(x=>x!==name);
 const value=(el,k)=>el.querySelector('[name="'+k+'"]').value;
 const def=(tier)=>tier==='monthly'||(tier==='weekly'&&data.cadence==='daily')?1:data.minimum;
 for(const k of ['reward_title','reward_type','reward_tier'])data[k]=value(name,k);
 const t=value(name,'reward_threshold');if(t!=='')data.reward_threshold=Number(t);else data.reward_threshold=def(data.reward_tier);
 data.reward_rules=rules.filter(x=>value(x,'reward_title').trim()).map(el=>{
   const tier=value(el,'reward_tier'), th=value(el,'reward_threshold');
   return {title:value(el,'reward_title'),type:value(el,'reward_type'),tier,threshold:th===''?def(tier):Number(th)};
 });
 if(v.goal_style!==undefined)data.style=v.goal_style.trim();
 if(v.goal_intensity!==undefined)data.intensity=v.goal_intensity===''?null:Number(v.goal_intensity);
 if(v.goal_reminder_mode!==undefined)data.reminder_time=v.goal_reminder_mode==='own'?v.goal_reminder_time:v.goal_reminder_mode==='off'?'':null;
 if(v.goal_week_days!==undefined)data.reminder_days=v.goal_week_days?String(v.goal_week_days).split(',').map(Number):null;
 return data;
}
async function onSubmit(event){
 const f=event.target;if(!f.matches('form'))return;event.preventDefault();
 if(busy)return;
 const b=f.querySelector('button[type=submit]'),error=f.querySelector('.error');if(error)error.textContent='';
 const v=Object.fromEntries(new FormData(f));const decision=event.submitter?.value;
 try{
   busy=true;f.querySelectorAll('[type=submit]').forEach(x=>x.disabled=true);
   if(f.id==='loginForm'){await api('login',{token:v.token});token=v.token;await load();return}
   if(f.id==='wizardForm'){
     const p=wizard.profile;
     if(wizard.step<2){
       if(wizard.step===0){p.mentor_name=v.mentor_name.trim()||'你的 AI 伙伴';p.survey.show_mentor_name=v.show_mentor_name==='on'}
       else{
         Object.assign(p,{style:v.style,intensity:Number(v.intensity),timezone:v.timezone.trim(),reminder_time:v.reminder_time});
         for(const [k] of consentControls)p.survey[k]=v[k]==='on';
       }
       for(const [k] of surveyFields)if(k in v)p.survey[k]=v[k].trim();
       wizard.step++;wizardModal();return;
     }
     await api('save_protocol',{...p,confirmed:v.confirmed==='on'});wizard=null;dialog.close();await load();noticeMsg('协议已确认并保存。');return;
   }
   if(f.id==='goalForm'){
     const data=dataForGoal(f,v);
     if(v.goal_reminder_mode==='own'&&!v.goal_reminder_time)throw new Error('请设置该目标的提醒时间。');
     if(f.dataset.goal){
       const original=goals().find(g=>g.id===f.dataset.goal);
       const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
       const changes=Object.fromEntries(Object.entries(data).filter(([k,val])=>!same(val,original[k])));
       if(Object.keys(changes).length)await api('update_goal',{goal_id:f.dataset.goal,confirmed:v.confirmed==='on',expected_version:Number(f.dataset.version),changes});
     }else await api('create_goal',data);
     dialog.close();await load();noticeMsg('目标已保存。');return;
   }
   if(f.id==='checkForm'){
     const outcome=await api('checkin',{goal_id:f.dataset.goal,date:v.date,quantity:Number(v.quantity),idempotency_key:f.dataset.checkKey});
     if(outcome.status==='needs_confirmation'){await load();duplicateModal({pending_id:outcome.pending_id,goal_id:f.dataset.goal,date:v.date,quantity:Number(v.quantity)},outcome.existing_checkin);return}
     dialog.close();await load();noticeMsg(outcome.duplicate?'这笔打卡此前已保存。':outcome.unlocked?.length?'打卡已保存，有新奖励。':'打卡已保存。');return;
   }
   if(f.id==='duplicateForm'){
     if(!['use_existing','separate'].includes(decision))return;
     const outcome=await api('confirm_checkin',{pending_id:f.dataset.pending,decision,confirmed:true});
     dialog.close();await load();noticeMsg(decision==='use_existing'?'保留原记录，没有重复计入。':outcome.unlocked?.length?'另一次打卡已保存，有新奖励。':'另一次打卡已保存。');return;
   }
   if(f.id==='correctForm'){
     const payload={checkin_id:f.dataset.checkId,expected_version:Number(f.dataset.version),confirmed:v.confirmed==='on',idempotency_key:f.dataset.checkKey,reason:v.reason};
     if(v.void==='on')payload.void=true;else Object.assign(payload,{date:v.date,quantity:Number(v.quantity)});
     const out=await api('correct_checkin',payload);dialog.close();await load();noticeMsg(out.revoked_rewards?.length?'更正已保存，相关奖励已重新核算。':'更正和审计记录已保存。');return;
   }
   if(f.id==='importForm'){try{importPreview(v.proposal)}catch(err){throw new Error(err instanceof SyntaxError?'内容不是有效的 JSON 对象。':err.message)}return}
   if(f.id==='importConfirmForm'){
     const x=await api('propose',f._payload);
     await load();showInbox();
     noticeMsg(x.state==='pending'?'已放入待确认事项，没有应用。':'已存在该请求，当前状态：'+e(x.state));
     return;
   }
   if(f.id==='proposalForm'){
     if(!['approve','reject'].includes(decision))return;
     const out=await api('owner_decide',{proposal_id:f.dataset.proposal,decision});
     dialog.close();await load();
     if(out.result?.status==='needs_confirmation'){
       const pending=pendingCheckins().find(x=>x.id===out.result.pending_id);
       noticeMsg('提议已处理，但疑似重复的打卡还没有计入。');
       if(pending)duplicateModal(pending,out.result.existing_checkin);
       return;
     }
     noticeMsg(out.state==='applied'?'提议已应用。':out.state==='rejected'?'提议已拒绝，没有写入成长记录。':'提议处理结果：'+String(out.state||'请重新核对'));
     return;
   }
   if(f.id==='endForm'){await api('goal_state',{goal_id:f.dataset.goal,state:'completed'});dialog.close();await load();noticeMsg('目标已结束，历史仍在。');return}
   if(f.id==='studioForm'){await handleStudioForm(f,v);dialog.close();await load();noticeMsg('作品已保存并通过校验，等你确认发放。');return}
   if(f.id==='publishForm'){await api('reward_publish',{reward_id:f.dataset.reward,attempt_id:f.dataset.attempt});dialog.close();await load();noticeMsg('作品已发放，可以收藏。');return}
   if(f.id==='rewardForm'){await api('claim_reward',{reward_id:f.dataset.reward,content:v.content,asset_ref:''});dialog.close();await load();noticeMsg('本地文字纪念已收藏。');return}
   if(f.id==='reviewForm'){await api('save_review',{notes:v.notes,changes:v.changes});dialog.close();await load();noticeMsg('复盘版本已保存。');return}
   if(f.id==='deleteForm'){await api('delete',{confirm:v.confirm});dialog.close();wizard=null;await load();location.hash='home';noticeMsg('当前档案已清空。');return}
 }catch(err){uierror(err)}finally{busy=false;f.querySelectorAll('[type=submit]').forEach(x=>x.disabled=false)}
}
document.addEventListener('click',onClick);
document.addEventListener('submit',onSubmit);
briefBtn.addEventListener('click',()=>showBrief().catch(uierror));
dialog.addEventListener('close',()=>{releaseDialogAsset();if(openFocus?.isConnected)openFocus.focus({preventScroll:true});else main.focus({preventScroll:true});openFocus=null});
window.addEventListener('hashchange',route);
(async()=>{
 try{
  active=currentView();
  const h=await fetch('/health',{cache:'no-store'});
  if(!h.ok)throw new Error('无法连接本地服务');
  authRequired=Boolean((await h.json()).auth_required);
  if(!authRequired)await load();
  await route();
 }catch(err){main.innerHTML=title('SERVICE NOT AVAILABLE','庭院暂时无法打开','请确认本地服务已启动，然后刷新页面。');uierror(err)}
})();
