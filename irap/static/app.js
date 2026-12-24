"use strict";
const $ = (s) => document.querySelector(s);
const state = {assets: [], apiKey: sessionStorage.getItem("irap-api-key") || ""};
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const num = (v,d=0) => new Intl.NumberFormat(undefined,{maximumFractionDigits:d}).format(v ?? 0);
const date = (v) => v ? new Intl.DateTimeFormat(undefined,{day:"2-digit",month:"short",year:"numeric"}).format(new Date(v)) : "Not scheduled";
const toast = (message,bad=false) => { const el=document.createElement("div");el.className="toast"+(bad?" bad":"");el.textContent=message;$("#toasts").append(el);setTimeout(()=>el.remove(),4200); };
async function api(path,options={}) {
 const headers={"Accept":"application/json",...(options.body?{"Content-Type":"application/json"}:{}),...(state.apiKey?{"X-API-Key":state.apiKey}:{})};
 const response=await fetch(path,{...options,headers:{...headers,...(options.headers||{})}});
 if(!response.ok){let message="Request failed ("+response.status+")";try{const body=await response.json();message=body.detail||message;}catch{}throw new Error(message);}
 return response.status===204?null:response.json();
}
const set=(id,value)=>{ $(id).textContent=value; };
const pct=(part,total)=>total?Math.round(part/total*100)+"%":"0%";
const showDialog=(id,open=true)=>{const el=$(id);if(open)el.showModal();else el.close();};
function connection(ok,detail){set("#connection",ok?"Connected":"Connection issue");set("#connection-detail",detail);$("#connection").style.color=ok?"#74c9a9":"#ef7775";}
function renderOverview(d){
 set("#availability",num(d.availability_pct,2)+"%");set("#asset-count",num(d.assets_total));
 set("#asset-caption",num(d.status.operational)+" operational · "+num(d.status.maintenance+d.status.offline)+" constrained");
 $("#asset-track").style.width=pct(d.status.operational,d.assets_total);
 const risk=d.health.watch+d.health.critical;set("#risk-count",num(risk));$("#risk-track").style.width=pct(risk,d.assets_total);
 set("#work-count",num(d.maintenance_open));set("#overdue",num(d.maintenance_overdue)+" overdue");
 $("#work-track").style.width=pct(d.maintenance_overdue,d.maintenance_open);set("#health-total",num(d.assets_total));
 ["healthy","watch","critical"].forEach((band)=>{const count=d.health[band];set("#"+band+"-count",num(count));set("#"+band+"-pct",pct(count,d.assets_total));$("#"+band+"-bar").style.width=pct(count,d.assets_total);});
}
function renderChart(items){
 const rows=items.filter((r)=>r.metric==="vibration_mm_s").sort((a,b)=>a.date.localeCompare(b.date));
 if(!rows.length){$("#trend-chart").textContent="No vibration readings in this period.";set("#vibration","— mm/s");return;}
 const values=rows.map((r)=>Number(r.average)),latest=values[values.length-1];set("#vibration",num(latest,2)+" mm/s");
 const w=640,h=130,pad=10,min=Math.min(0,...values),max=Math.max(...values)*1.12||1,range=max-min||1;
 const pts=values.map((v,i)=>({x:pad+(w-2*pad)*(values.length===1?.5:i/(values.length-1)),y:h-pad-(v-min)/range*(h-2*pad)}));
 const path=pts.map((p,i)=>(i?"L":"M")+p.x.toFixed(1)+","+p.y.toFixed(1)).join(" ");
 const fill=path+" L"+pts[pts.length-1].x+","+h+" L"+pts[0].x+","+h+" Z";
 const dots=pts.map((p)=>'<circle cx="'+p.x+'" cy="'+p.y+'" r="3.5" fill="#0e1d2a" stroke="#8be9df" stroke-width="2"/>').join("");
 $("#trend-chart").innerHTML='<svg viewBox="0 0 '+w+" "+h+'" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="area" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#59d7cf" stop-opacity=".28"/><stop offset="1" stop-color="#59d7cf" stop-opacity="0"/></linearGradient></defs><path d="M0 '+(h-20)+'H'+w+" M0 "+(h/2)+'H'+w+'" stroke="#294150" stroke-dasharray="4 7" fill="none"/><path d="'+fill+'" fill="url(#area)"/><path d="'+path+'" fill="none" stroke="#59d7cf" stroke-width="3" vector-effect="non-scaling-stroke" stroke-linecap="round" stroke-linejoin="round"/>'+dots+"</svg>";
}
function fillAssetSelects(items){
 ["#reading-asset","#work-asset","#event-asset"].forEach((id)=>{
  const el=$(id),old=el.value;el.innerHTML=items.map((a)=>'<option value="'+esc(a.asset_id)+'">'+esc(a.name)+" · "+esc(a.asset_id)+"</option>").join("");
  if(items.some((a)=>a.asset_id===old))el.value=old;
 });
}
function renderAssets(items,total){
 state.assets=items;set("#table-count",num(total));set("#table-foot","Showing "+num(items.length)+" of "+num(total)+" registered assets");
 if(!items.length){$("#asset-rows").innerHTML='<tr><td class="empty" colspan="5">No assets match this filter.</td></tr>';return;}
 $("#asset-rows").innerHTML=items.map((a)=>{
  const score=Number(a.condition_score),band=score>=80?"healthy":score>=60?"watch":"critical";
  const color=band==="healthy"?"#74c9a9":band==="watch"?"#e8b65d":"#ef7775";
  const status=["operational","maintenance","offline"].includes(a.status)?a.status:"offline";
  return '<tr><td><span class="asset-name">'+esc(a.name)+'</span><span class="asset-id">'+esc(a.asset_id)+" · "+esc(a.serial_number)+'</span><small class="muted">'+esc(a.site)+'</small></td><td><span class="pill">'+esc(a.criticality)+" · "+(a.criticality==="A"?"Critical":a.criticality==="B"?"Important":"Standard")+'</span></td><td><span class="score">'+num(score)+'<span class="score-track"><i style="width:'+Math.max(0,Math.min(100,score))+"%;background:"+color+'"></i></span></span></td><td><span class="pill '+status+'">'+esc(status)+'</span></td><td>'+date(a.next_service_at)+"</td></tr>";
 }).join("");
 fillAssetSelects(items);
}
function renderWork(items){
 const open=items.filter((i)=>["planned","in_progress"].includes(i.status));
 $("#work-list").innerHTML=open.length?open.map((i)=>{
  const tone=["critical","high"].includes(i.priority)?"critical":i.priority==="medium"?"watch":"healthy";
  return '<div class="list-item"><div><b>'+esc(i.title)+'</b><small>'+esc(i.asset_name)+" · Due "+date(i.due_at)+'</small><small>'+esc(i.description||"No description")+'</small></div><div class="list-actions"><span class="pill '+tone+'">'+esc(i.priority)+'</span><button class="mini-btn" data-complete="'+esc(i.work_order_id)+'">Complete</button></div></div>';
 }).join(""):'<p class="empty">No open work orders. The queue is clear.</p>';
}
function renderEvents(items){
 $("#event-list").innerHTML=items.length?items.slice(0,8).map((i)=>{
  const tone=["critical","high"].includes(i.severity)?"critical":i.severity==="medium"?"watch":"healthy";
  return '<div class="list-item"><div><b>'+esc(i.failure_mode)+'</b><small>'+esc(i.asset_name)+" · "+date(i.started_at)+'</small><small>'+esc(i.notes||"No incident notes")+'</small></div><div class="list-actions"><span class="pill '+tone+'">'+esc(i.severity)+'</span>'+(i.status==="open"?'<button class="mini-btn" data-resolve="'+esc(i.event_id)+'">Resolve</button>':'<span class="pill healthy">Resolved</span>')+'</div></div>';
 }).join(""):'<p class="empty">No failure events recorded.</p>';
}
async function loadAssets(){
 const q=new URLSearchParams({page:"1",page_size:"100"});if($("#search").value.trim())q.set("q",$("#search").value.trim());if($("#status-filter").value)q.set("status",$("#status-filter").value);
 const result=await api("/api/v1/assets?"+q);renderAssets(result.items,result.total);
}
async function refresh(){
 try{
  const result=await Promise.all([api("/api/v1/overview"),api("/api/v1/assets?page=1&page_size=100"),api("/api/v1/maintenance?limit=100"),api("/api/v1/events?limit=100"),api("/api/v1/analytics/trends?days=14")]);
  const d=result[0];renderOverview(d);renderAssets(result[1].items,result[1].total);renderWork(result[2].items);renderEvents(result[3].items);renderChart(result[4].items);
  connection(true,d.assets_total+" assets · API v1.0.0");
 }catch(error){connection(false,error.message);toast(error.message,true);if(error.message.toLowerCase().includes("api key"))showDialog("#key-dialog");}
}
const formData=(form)=>Object.fromEntries(new FormData(form).entries());
async function submit(formSelector,path,errorSelector,transform,success){
 const form=$(formSelector),button=form.querySelector('button[type="submit"]');$(errorSelector).textContent="";
 const data=transform?transform(formData(form)):formData(form);button.disabled=true;
 try{await api(path,{method:"POST",body:JSON.stringify(data)});showDialog(formSelector.replace("-form","-dialog"),false);form.reset();toast(success);await refresh();}
 catch(error){$(errorSelector).textContent=error.message;}
 finally{button.disabled=false;}
}
$("#refresh").addEventListener("click",refresh);
$("#key-open").addEventListener("click",()=>showDialog("#key-dialog"));
$("#asset-open").addEventListener("click",()=>{$("#asset-form").reset();showDialog("#asset-dialog");});
$("#reading-open").addEventListener("click",()=>{fillAssetSelects(state.assets);$("#reading-form").reset();showDialog("#reading-dialog");});
$("#work-open").addEventListener("click",()=>{fillAssetSelects(state.assets);$("#work-form").reset();showDialog("#work-dialog");});
$("#event-open").addEventListener("click",()=>{fillAssetSelects(state.assets);$("#event-form").reset();showDialog("#event-dialog");});
document.querySelectorAll("[data-close]").forEach((b)=>b.addEventListener("click",()=>b.closest("dialog").close()));
document.querySelectorAll("dialog").forEach((d)=>d.addEventListener("click",(e)=>{if(e.target===d)d.close();}));
$("#asset-form").addEventListener("submit",(e)=>{e.preventDefault();submit("#asset-form","/api/v1/assets","#asset-error",(d)=>{d.condition_score=Number(d.condition_score);if(d.next_service_at)d.next_service_at+="T00:00:00Z";else delete d.next_service_at;return d;},"Asset registered.");});
$("#reading-form").addEventListener("submit",(e)=>{e.preventDefault();submit("#reading-form","/api/v1/readings","#reading-error",(d)=>{d.value=Number(d.value);return d;},"Telemetry reading saved.");});
$("#work-form").addEventListener("submit",(e)=>{e.preventDefault();submit("#work-form","/api/v1/maintenance","#work-error",(d)=>{d.due_at+="T00:00:00Z";return d;},"Work order created.");});
$("#event-form").addEventListener("submit",(e)=>{e.preventDefault();submit("#event-form","/api/v1/events","#event-error",null,"Failure event recorded.");});
$("#key-form").addEventListener("submit",async(e)=>{e.preventDefault();state.apiKey=String(new FormData(e.currentTarget).get("api_key")||"");sessionStorage.setItem("irap-api-key",state.apiKey);try{await api("/api/v1/overview");showDialog("#key-dialog",false);toast("Secure connection established.");await refresh();}catch(error){$("#key-error").textContent=error.message;}});
$("#key-clear").addEventListener("click",()=>{state.apiKey="";sessionStorage.removeItem("irap-api-key");$("#key-form").reset();$("#key-error").textContent="";showDialog("#key-dialog",false);toast("API key cleared from this tab.");});
$("#search").addEventListener("input",()=>{clearTimeout(window.irapSearchDelay);window.irapSearchDelay=setTimeout(()=>loadAssets().catch((e)=>toast(e.message,true)),250);});
$("#status-filter").addEventListener("change",()=>loadAssets().catch((e)=>toast(e.message,true)));
$("#work-list").addEventListener("click",async(e)=>{const b=e.target.closest("[data-complete]");if(!b)return;b.disabled=true;try{await api("/api/v1/maintenance/"+encodeURIComponent(b.dataset.complete),{method:"PATCH",body:JSON.stringify({status:"completed"})});toast("Work order completed.");await refresh();}catch(error){toast(error.message,true);b.disabled=false;}});
$("#event-list").addEventListener("click",async(e)=>{const b=e.target.closest("[data-resolve]");if(!b)return;b.disabled=true;try{await api("/api/v1/events/"+encodeURIComponent(b.dataset.resolve),{method:"PATCH",body:JSON.stringify({status:"resolved"})});toast("Failure event resolved.");await refresh();}catch(error){toast(error.message,true);b.disabled=false;}});
$("#export").addEventListener("click",async()=>{try{const response=await fetch("/api/v1/export/assets.csv",{headers:state.apiKey?{"X-API-Key":state.apiKey}:{}});if(!response.ok)throw new Error(response.status===401?"API key required.":"Export failed.");const url=URL.createObjectURL(await response.blob()),link=document.createElement("a");link.href=url;link.download="irap-assets.csv";link.click();URL.revokeObjectURL(url);toast("Asset register exported.");}catch(error){toast(error.message,true);if(error.message.includes("key"))showDialog("#key-dialog");}});
set("#connection","Connecting");refresh();
