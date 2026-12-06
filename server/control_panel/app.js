"use strict";
// Neon Sentinel control panel. Plain JavaScript, no libraries. All text goes in through textContent, never innerHTML.
const $=s=>document.querySelector(s),err=m=>$("#err").textContent=m||"";
const el=(t,p={},...k)=>{const e=Object.assign(document.createElement(t),p);e.append(...k.flat(9).filter(x=>x!=null&&x!==false&&x!==""));return e};
const css=(e,vars)=>{for(const[k,v]of Object.entries(vars))e.style.setProperty(k,v);return e};  // CSSOM, allowed by the strict CSP
const tag=v=>el("span",{className:"tag "+v,textContent:v});
const mono=v=>el("span",{className:"mono",textContent:v??"—"}),time=s=>mono(s?s.replace("T"," ").slice(0,16):null);
const btn=(text,onclick,cls="small")=>el("button",{type:"button",className:cls,textContent:text,onclick});
const opts=(list,cur,any)=>[any&&el("option",{value:"",textContent:any}),
  ...list.map(v=>{const[val,label]=Array.isArray(v)?v:[v,v];return el("option",{value:val,textContent:label,selected:val===cur})})];
const page=(title,sub,...k)=>[el("h1",{textContent:title}),el("p",{className:"sub",textContent:sub}),...k.flat()];
const SEV=["LOW","MEDIUM","HIGH","CRITICAL"],STAT=["OPEN","INVESTIGATING","RESOLVED","CLOSED"],ACT=["ALLOW","ALERT","BLOCK"];
const enc=encodeURIComponent;

async function api(path,method="GET",body){
  const r=await fetch("/api/v1"+path,{method,headers:{"Content-Type":"application/json"},body:body&&JSON.stringify(body)});
  const j=r.status===204?{}:await r.json().catch(()=>({}));
  if(r.status===401&&path!=="/auth/login"){showLogin();throw new Error("Please log in")}
  if(!r.ok)throw new Error(j.error?.message||"Request failed ("+r.status+")");return j.data}
const table=(rows,cols,rowCls=()=>"")=>rows.length?el("div",{className:"wrap"},el("table",{},
  el("thead",{},el("tr",{},cols.map(([h])=>el("th",{textContent:h})))),
  el("tbody",{},rows.map(r=>el("tr",{className:rowCls(r)},cols.map(([,f])=>{const v=f(r);return el("td",{},v instanceof Node?v:String(v??"—"))}))))))
  :el("p",{className:"empty",textContent:"Nothing here yet."});

// Filter bar shared by Incidents and Events; values survive re-renders.
const filt={events:{},incidents:{}},find=k=>api("/search/"+k+"?"+new URLSearchParams(Object.entries(filt[k]).filter(([,v])=>v)));
function filters(k,sel){const f=filt[k],run=e=>{e.preventDefault();filt[k]=Object.fromEntries(new FormData(e.currentTarget));show(current)};
  return el("form",{className:"row",onchange:run,onsubmit:run},sel.map(([n,o])=>el("select",{name:n,ariaLabel:n},opts(o,f[n],"Any "+n))),
    el("input",{name:"from",type:"date",value:f.from||"",ariaLabel:"From date"}),el("input",{name:"to",type:"date",value:f.to||"",ariaLabel:"To date"}),
    el("input",{name:"q",type:"search",placeholder:"Search text",value:f.q||"",ariaLabel:"Search text"}),el("button",{textContent:"Filter"}))}
const incidentTable=(rows,edit)=>table(rows,[["Opened",x=>time(x.created_at)],["Title",x=>x.title],["Severity",x=>tag(x.severity)],
  ["Status",x=>edit?el("select",{className:"small",ariaLabel:"Status of "+x.title,onchange:e=>act(()=>api("/incidents/"+x.incident_id,"PATCH",{status:e.target.value}))},opts(STAT,x.status)):tag(x.status)]]);

async function rulesSection(p,types){
  const rules=await api(`/policies/${p.policy_id}/rules`),code=Object.fromEntries(types.map(t=>[t.sensitive_type_id,t.code]));
  const add=e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));
    const b={name:d.name,action:d.action,channel:d.channel.trim()||"*",event_type:d.event_type.trim()||"*",priority:+d.priority||100};
    if(d.sensitive_type_id)b.sensitive_type_id=d.sensitive_type_id;act(()=>api(`/policies/${p.policy_id}/rules`,"POST",b))};
  return [el("h2",{textContent:`Rules of "${p.name}" (first match by priority wins)`}),
    el("form",{className:"row",onsubmit:add},el("input",{name:"name",placeholder:"Rule name",required:true,ariaLabel:"Rule name"}),
      el("select",{name:"action",ariaLabel:"Action"},opts(ACT,"ALERT")),el("select",{name:"sensitive_type_id",ariaLabel:"Sensitive data type"},opts(types.map(t=>[t.sensitive_type_id,t.code]),"","Any data")),
      el("input",{name:"channel",placeholder:"Channel, * = any",ariaLabel:"Channel"}),el("input",{name:"event_type",placeholder:"Event type, * = any",ariaLabel:"Event type"}),
      el("input",{name:"priority",type:"number",min:1,max:1000,value:100,ariaLabel:"Priority"}),el("button",{textContent:"Add rule"})),
    table(rules,[["Priority",x=>x.priority],["Name",x=>x.name],["Data",x=>code[x.sensitive_type_id]||"any"],["Channel",x=>x.channel],["Event",x=>x.event_type],
      ["Action",x=>el("select",{className:"small",ariaLabel:"Action of "+x.name,onchange:e=>act(()=>api("/rules/"+x.rule_id,"PATCH",{action:e.target.value}))},opts(ACT,x.action))],
      ["Enabled",x=>btn(x.enabled?"ON":"OFF",()=>act(()=>api("/rules/"+x.rule_id,"PATCH",{enabled:!x.enabled})))],
      ["",x=>btn("Delete",()=>confirm(`Delete rule "${x.name}"?`)&&act(()=>api("/rules/"+x.rule_id,"DELETE")),"small danger")]])]}

let selPolicy=null,newToken=null;
const views={
  async Overview(){const[p,i,e,d]=await Promise.all([api("/policies"),api("/incidents"),api("/events?limit=500"),api("/devices")]);
    const open=i.filter(x=>x.status==="OPEN"||x.status==="INVESTIGATING"),bySev=SEV.map(s=>open.filter(x=>x.severity===s).length),sevTop=Math.max(1,...bySev);
    const days=[...Array(7)].map((_,n)=>new Date(Date.now()-(6-n)*864e5).toISOString().slice(0,10));
    const perDay=days.map(day=>e.filter(x=>(x.received_at||"").startsWith(day)).length),dayTop=Math.max(1,...perDay);
    return page("Overview","What is happening right now.",
      el("div",{className:"cards"},[["Open incidents",open.length,"var(--high)"],["Critical open",bySev[3],"var(--crit)"],["Events (last 500)",e.length,"var(--accent)"],
        ["Devices online",d.filter(x=>x.status==="ONLINE").length+" / "+d.length,"var(--low)"],["Active policies",p.filter(x=>x.enabled).length,"var(--med)"]]
        .map(([l,n,c])=>css(el("div",{className:"card"},el("b",{textContent:n}),l),{"--c":c}))),
      el("div",{className:"grid2"},
        el("section",{className:"box"},el("h2",{textContent:"Open incidents by severity"}),
          SEV.map((s,n)=>el("div",{className:"hbar"},tag(s),el("span",{className:"bar"},css(el("i",{className:s}),{"--w":bySev[n]/sevTop*100+"%"})),el("b",{textContent:bySev[n]})))),
        el("section",{className:"box"},el("h2",{textContent:"Events in the last 7 days"}),
          el("div",{className:"cols"},days.map((day,n)=>el("div",{},el("b",{textContent:perDay[n]}),css(el("i",{title:`${perDay[n]} events on ${day}`}),{"--h":perDay[n]/dayTop*75+"%"}),day.slice(5)))))),
      el("h2",{textContent:"Latest incidents"}),incidentTable(i.slice(0,6)))},
  async Policies(){const[p,types]=await Promise.all([api("/policies"),api("/sensitive-types")]),sp=p.find(x=>x.policy_id===selPolicy);
    const name=el("input",{placeholder:"New policy name",required:true,ariaLabel:"New policy name"});
    return page("Policies","A policy is a set of rules. Over all enabled policies, the strictest decision wins.",
      el("form",{className:"row",onsubmit:e=>{e.preventDefault();act(()=>api("/policies","POST",{name:name.value}))}},name,el("button",{textContent:"Create policy"})),
      table(p,[["Name",x=>x.name],["Mode",x=>el("button",{type:"button",className:"small",ariaLabel:"Switch mode of "+x.name,onclick:()=>act(()=>api("/policies/"+x.policy_id,"PATCH",{mode:x.mode==="MONITOR"?"ENFORCE":"MONITOR"}))},tag(x.mode))],
        ["Default",x=>tag(x.default_action)],["Enabled",x=>btn(x.enabled?"ON":"OFF",()=>act(()=>api("/policies/"+x.policy_id,"PATCH",{enabled:!x.enabled})))],
        ["Version",x=>x.version],["Updated",x=>time(x.updated_at)],
        ["",x=>el("div",{className:"acts"},btn(x.policy_id===selPolicy?"Hide rules":"Rules",()=>{selPolicy=x.policy_id===selPolicy?null:x.policy_id;show(current)}),
          btn("Delete",()=>confirm(`Delete policy "${x.name}" and all its rules?`)&&act(()=>api("/policies/"+x.policy_id,"DELETE")),"small danger"))]],x=>x.policy_id===selPolicy?"sel":""),
      sp?await rulesSection(sp,types):[])},
  async Incidents(){return page("Incidents","Opened automatically when an event is blocked or carries sensitive data.",
    filters("incidents",[["severity",SEV],["status",STAT]]),incidentTable(await find("incidents"),true))},
  async Events(){return page("Events","What the Agents reported. Metadata only, never the content itself.",
    filters("events",[["decision",[...ACT,"NO_MATCH"]],["type",(await api("/sensitive-types")).map(t=>t.code)]]),
    table(await find("events"),[["Time",x=>time(x.event_timestamp)],["Device",x=>mono(x.device_id)],["Channel",x=>x.channel],["Type",x=>x.event_type],
      ["Decision",x=>x.decision?tag(x.decision):"—"],["Sensitive",x=>(x.findings_metadata.sensitive_types||[]).join(", ")||"—"]]))},
  async Devices(){const d=await api("/devices"),tk=newToken;newToken=null;
    const add=e=>{e.preventDefault();act(()=>api("/devices","POST",Object.fromEntries(new FormData(e.target))))};
    const edit=x=>{const hostname=prompt("Device hostname:",x.hostname);if(hostname===null)return;
      const platform=prompt("Platform (Windows, Linux, macOS):",x.platform);if(platform===null)return;
      if(!hostname.trim()||!platform.trim())return err("Hostname and platform cannot be empty.");
      act(()=>api("/devices/"+enc(x.device_id),"PATCH",{hostname:hostname.trim(),platform:platform.trim()}))};
    const issue=x=>confirm(`Issue a new token for ${x.device_id}? Any old token stops working.`)&&act(async()=>{newToken=await api(`/devices/${enc(x.device_id)}/token`,"POST",{})});
    return page("Devices","Computers running the Agent. Add the device, issue a token, then put the token in the Agent's settings.",
      tk&&el("div",{className:"notice",role:"status"},el("b",{textContent:`Token for ${tk.device_id}. Copy it now, it is shown only once.`}),el("code",{textContent:tk.token}),
        el("div",{className:"acts"},btn("Copy",e=>navigator.clipboard.writeText(tk.token).then(()=>e.target.textContent="Copied",()=>e.target.textContent="Select the text and copy it")))),
      el("form",{className:"row",onsubmit:add},el("input",{name:"device_id",placeholder:"Device id, e.g. lab-pc-01",required:true,ariaLabel:"Device id"}),
        el("input",{name:"hostname",placeholder:"Hostname",required:true,ariaLabel:"Hostname"}),el("select",{name:"platform",ariaLabel:"Platform"},opts(["Windows","Linux","macOS"],"Windows")),
        el("button",{textContent:"Add device"})),
      table(d,[["Device",x=>mono(x.device_id)],["Hostname",x=>x.hostname],["Platform",x=>x.platform],["Status",x=>tag(x.status)],["Last seen",x=>time(x.last_seen_at)],
        ["",x=>el("div",{className:"acts"},btn("Edit",()=>edit(x)),btn("New token",()=>issue(x)),
          btn(x.status==="DISABLED"?"Enable":"Disable",()=>act(()=>api("/devices/"+enc(x.device_id),"PATCH",{status:x.status==="DISABLED"?"PENDING":"DISABLED"})),x.status==="DISABLED"?"small":"small danger"))]]))},
  async "Data types"(){const t=await api("/sensitive-types");
    const add=e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));act(()=>api("/sensitive-types","POST",{code:d.code,name:d.name,regex:d.regex,description:d.description}))};
    return page("Sensitive data types","What the Agent looks for. Each regex is checked on the server so it cannot hang detection.",
      el("form",{className:"row",onsubmit:add},el("input",{name:"code",placeholder:"CODE_NAME",required:true,ariaLabel:"Code"}),el("input",{name:"name",placeholder:"Name",required:true,ariaLabel:"Name"}),
        el("input",{name:"regex",placeholder:"Regex",required:true,ariaLabel:"Regex",className:"mono"}),el("input",{name:"description",placeholder:"Why it matters",ariaLabel:"Description"}),el("button",{textContent:"Add type"})),
      table(t,[["Code",x=>mono(x.code)],["Name",x=>x.name],["Pattern",x=>mono(x.pattern&&x.pattern.length>48?x.pattern.slice(0,48)+"…":x.pattern)],
        ["Kind",x=>x.is_custom?"custom":"built-in"],["Why",x=>x.description||"—"]]))},
  async Audit(){return page("Audit log","Every change an administrator made, and every failed login.",
    table(await api("/audit-logs"),[["Time",x=>time(x.created_at)],["Action",x=>x.action],["Target",x=>x.target_type],["Id",x=>mono(x.target_id)],["Status",x=>x.details.status]]))},
  async Account(){const pw=(n,l)=>el("label",{},l,el("input",{name:n,type:"password",required:true,minLength:n==="current_password"?1:12,autocomplete:n==="current_password"?"current-password":"new-password"}));
    const save=async e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));
      if(d.new_password!==d.confirm)return err("The new passwords do not match.");
      try{await api("/auth/password","POST",{current_password:d.current_password,new_password:d.new_password});showLogin();err("Password changed. Please log in again.")}catch(x){err(x.message)}};
    return page("Account","Change your password. You will be signed out after.",
      el("form",{className:"account",onsubmit:save},el("h2",{textContent:"Change password"}),pw("current_password","Current password"),
        pw("new_password","New password (12+ characters)"),pw("confirm","Repeat new password"),el("button",{textContent:"Save"})))}};

let current="Overview",refreshing=false;
async function show(name,options={}){current=name;err();for(const b of $("#nav").children)b.textContent===name?b.setAttribute("aria-current","page"):b.removeAttribute("aria-current");
  if(!options.silent)$("#view").replaceChildren(el("p",{className:"empty",textContent:"Loading…"}));
  try{const content=await views[name]();if(current===name)$("#view").replaceChildren(...content.flat());}
  catch(e){if(!options.silent){$("#view").replaceChildren();err(e.message)}}}
async function refreshCurrent(){
  if(refreshing||document.hidden||document.body.classList.contains("out"))return;
  const active=document.activeElement;
  if(active&&$("#view").contains(active)&&active.matches("input,select,textarea"))return;
  if($("#view .notice"))return; // Keep the one-time device token visible until copied.
  refreshing=true;
  try{await show(current,{silent:true});$("#live-status").textContent="Live · updated "+new Date().toLocaleTimeString();}
  finally{refreshing=false}
}
const act=async f=>{try{await f();await show(current)}catch(e){err(e.message)}};
function showLogin(){document.body.classList.add("out");$("#login").hidden=false;$("#setup").hidden=true;$("#side").hidden=true;$("#live-status").hidden=true;$("#view").replaceChildren()}
function showSetup(){document.body.classList.add("out");$("#setup").hidden=false;$("#login").hidden=true;$("#side").hidden=true;$("#live-status").hidden=true;$("#view").replaceChildren()}
async function bootstrap(){
  try{
    const status=await api("/auth/setup-status");
    if(status.setup_required){showSetup();return}
    try{await api("/auth/session");showApp()}catch(_){showLogin()}
  }catch(e){showLogin();err(e.message)}
}
function showApp(){document.body.classList.remove("out");$("#login").hidden=true;$("#side").hidden=false;$("#live-status").hidden=false;show(current)}
$("#nav").append(...Object.keys(views).map(n=>btn(n,()=>show(n),"")));
$("#setup").onsubmit=async e=>{
  e.preventDefault();const d=Object.fromEntries(new FormData(e.target));
  if(d.password!==d.confirm)return err("The passwords do not match.");
  delete d.confirm;
  try{await api("/auth/setup","POST",d);e.target.reset();showLogin();$("#login [name=username]").value=d.username;err("Administrator created. Please sign in.")}catch(x){err(x.message)}
};
$("#login").onsubmit=async e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));
  try{await api("/auth/login","POST",d);e.target.reset();err();showApp()}catch(x){err(x.message)}};
$("#logout").onclick=async()=>{await api("/auth/logout","POST",{}).catch(()=>{});showLogin()};
bootstrap();

// Keep the current dashboard section fresh without a manual page reload.
window.setInterval(refreshCurrent,5000);
