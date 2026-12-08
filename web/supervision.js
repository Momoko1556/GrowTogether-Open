const $ = id => document.getElementById(id);
let token = "";
const msg = s => { $("status").textContent = s; };
async function api(action, data={}) {
  const headers={"Content-Type":"application/json"};
  if(token) headers.Authorization="Bearer "+token;
  const res=await fetch("/api/"+action,{method:"POST",headers,body:JSON.stringify(data)});
  const body=await res.json();
  if(res.status===401){$("login").classList.remove("hide");$("page").classList.add("hide");}
  if(!res.ok || !body.ok) throw new Error(body.error || "操作失败");
  return body.result;
}
const run = (f) => async e => { if(e) e.preventDefault(); try {await f(e);} catch(err) {msg(err.message);} };
function node(tag, text){const n=document.createElement(tag);n.textContent=text;return n;}
["一","二","三","四","五","六","日"].forEach((d,i)=>{
  const l=node("label",d), c=document.createElement("input");
  c.type="checkbox"; c.name="days"; c.value=String(i); c.checked=true;l.prepend(c);$("days").append(l);
});
async function refresh(){
  const {tasks}=await api("supervise_list");
  $("login").classList.add("hide");$("page").classList.remove("hide");
  const rows=tasks.map(s=>{
    const a=node("article",""), pause=node("button",s.active?"暂停":"恢复"),
      instructions=node("button","查看可复制工作流"), out=document.createElement("textarea");
    out.classList.add("hide");out.readOnly=true;out.setAttribute("aria-label",s.title+" 工作流");
    pause.addEventListener("click",run(async()=>{await api(s.active?"supervise_pause":"supervise_resume",{task:s.id});await refresh();msg(s.active?"已在本地暂停；宿主独立日程须分别暂停。":"本地已恢复。");}));
    instructions.addEventListener("click",run(async()=>{const p=await api("supervise_workflow",{task:s.id});
      out.value=p.shared+"\n\n提醒提示词："+p.remind+"\n\n验收提示词："+p.review;
      out.classList.remove("hide");out.focus();out.select();
    }));
    a.append(node("h3",s.title+(s.active?"":"（已暂停）")),node("p",s.host+" / "+s.window+" · "+s.tz),
      node("p","提醒 "+s.remind+" / 验收 "+s.review+" · 周"+s.days.map(d=>"一二三四五六日"[d]).join("、")),pause,instructions,out);
    return a;
  });
  $("tasks").replaceChildren(...(rows.length?rows:[node("p","还没有监督任务。")]));
}
$("login").addEventListener("submit",run(async e=>{token=new FormData(e.target).get("token");await refresh();e.target.reset();msg("");}));
$("create").addEventListener("submit",run(async e=>{
  const fields=new FormData(e.target);
  await api("supervise_create",{...Object.fromEntries(fields),days:fields.getAll("days").map(Number),consent:fields.has("consent")});
  e.target.reset();await refresh();msg("已保存本地配置；宿主提醒尚未安装。");
}));
run(refresh)();
