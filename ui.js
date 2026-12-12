"use strict";
const $=id=>document.getElementById(id);
const proof=document.querySelector('meta[name="local-proof"]').content;
const money=new Intl.NumberFormat("es-CL",{maximumFractionDigits:0});
const yuan=new Intl.NumberFormat("zh-CN",{minimumFractionDigits:2,maximumFractionDigits:2});
const fx=()=>Number(rendered?.fx?.clp_per_cny)||154;
const amount=(value,base="CLP")=>{
 if(value==null||value===""||!Number.isFinite(Number(value)))return "待核";
 const n=Number(value), c=base==="CNY"?n*fx():n, y=base==="CNY"?n:n/fx();
 return base==="CNY"? `¥${yuan.format(y)} 人民币 ≈ ${money.format(c)} 智利比索（CLP）`:`${money.format(c)} 智利比索（CLP） ≈ ¥${yuan.format(y)} 人民币`;
};
const cvText=t=>String(t).replace(/([\d,]+) CLP\b/g,(_,n)=>amount(Number(n.replaceAll(",",""))));
const rateNote=()=> "换算口径：1 元人民币 ≈ "+money.format(fx())+" 智利比索（CLP）。测算使用固定假设，非实时汇率。";
function thumb(x){
 const wrap=node("span",undefined,"thumb"),miss=node("span",x.kind?.includes("模拟")?"演示":"无图");wrap.append(miss);
 try{const u=new URL(x.thumbnail);if(u.protocol!=="https:"||u.hostname!=="http2.mlstatic.com"||u.port||u.username||u.password||u.search||u.hash||!/^\/[A-Za-z0-9_.-]{1,240}\.(webp|jpe?g|png)$/i.test(u.pathname))return wrap;
 const img=node("img");img.alt=x.title?"商品缩略图："+x.title:"商品缩略图";img.loading="lazy";img.referrerPolicy="no-referrer";img.width=48;img.height=48;img.className="thumb-img";
 img.onload=()=>{img.classList.add("loaded");miss.hidden=true;};img.onerror=()=>img.remove();img.src=u.href;wrap.append(img);
 }catch{}
 return wrap;
}
const node=(tag,value,cls)=>{const n=document.createElement(tag);if(value!==undefined)n.textContent=value;if(cls)n.className=cls;return n;};
const set=(id,t)=>{$(id).textContent=t;};
let strategy="steady", mode="public", lastState=null, waiting=false, stamp=0, painted="", activeStep="discover", rendered=null, pageNo=0;
const phases={
 discover:["智利站 / MLC","智利选品清单","","","候选商品","扫描真实数据"],
 decision:["智利站 / 1688","核价决策","","","采购候选","扫描并匹配货源"],
 trials:["03 / REVIEW","试单复盘","集中跟踪你选中的商品，记下实际试单结果。","","",""]
};
const trialKey="meli-workbench.trial-log.v1";
const statuses=["待核价","已人工试单","已妥投","退回或取消","暂不采购"];
function records(){
 try{const x=JSON.parse(localStorage.getItem(trialKey)||"[]");return Array.isArray(x)?x.filter(i=>i&&typeof i.id==="string"&&typeof i.title==="string").slice(0,100):[];}catch{return [];}
}
function persist(data){try{localStorage.setItem(trialKey,JSON.stringify(data.slice(0,100)));return true;}catch{return false;}}
function slide(){
 for(const [group,sel] of [[".flow","[aria-current=step]"],[".policies","[aria-pressed=true]"]]){
  const g=document.querySelector(group),cur=g.querySelector(sel),bar=g.querySelector(".slider");
  if(!cur||!cur.offsetWidth)continue;
  Object.assign(bar.style,{transform:`translate(${cur.offsetLeft}px,${cur.offsetTop}px)`,width:cur.offsetWidth+"px",height:cur.offsetHeight+"px"});
 }
}
function renderTrials(){
 const list=$("trial-list"),items=records();list.replaceChildren();
 if(!items.length){list.append(node("p","还没有跟踪记录。可从采购候选里加入，演示商品不会写入清单。","empty"));return;}
 for(const x of items){
  const card=node("article",undefined,"rec"), actions=node("div",undefined,"record-actions");
  card.append(node("h3",x.title),node("p",`${x.kind||"来源待核"} · ${String(x.when||"").slice(0,10)}`));
  const pick=node("select"),note=node("input");pick.setAttribute("aria-label","试单状态 · "+x.title);note.setAttribute("aria-label","复盘备注 · "+x.title);note.className="record-note";note.maxLength=200;note.placeholder="可选：记录成本、物流或退回原因";note.value=x.note||"";
  for(const st of statuses){const opt=node("option",st);opt.value=st;pick.append(opt);}pick.value=statuses.includes(x.status)?x.status:statuses[0];
  const status=node("span","");status.setAttribute("role","status");
  const save=()=>{const next=records().map(i=>i.id===x.id?{...i,status:pick.value,note:note.value.trim()}:i);status.textContent=persist(next)?"已保存":"无法保存，请检查浏览器存储设置。";};
  pick.onchange=save;note.onchange=save;
  const a=link(x.url,"查看美客多商品 ↗");if(a)actions.append(a);
  actions.append(pick,note,status);card.append(actions);list.append(card);
 }
}
function track(row,button){
 const xs=records();if(xs.some(x=>x.id===row.id)){button.textContent="已在跟踪";return;}
 if(xs.length>=100){button.textContent="本机清单已满";return;}
 const ok=persist([{id:row.id,title:row.title||row.id,url:row.url,kind:rendered.mode==="public"?"公开观察":"美客多 API 候选",status:statuses[0],note:"",when:new Date().toISOString()},...xs]);
 if(ok){button.textContent="已加入跟踪";button.disabled=true;window.boardLoop?.remember(row);}else button.textContent="未保存，请检查浏览器设置";
}
function setStep(step){
 activeStep=Object.hasOwn(phases,step)?step:"discover";
 for(const b of document.querySelectorAll("[data-step]"))if(b.dataset.step===activeStep)b.setAttribute("aria-current","step");else b.removeAttribute("aria-current");
 const [phase,title,intro,kicker,result,action]=phases[activeStep];
 set("phase",phase);set("title",title);set("intro",intro);set("result-kicker",kicker);set("result-title",result);set("go",action);
 $("analysis").hidden=activeStep==="trials";$("trial-panel").hidden=activeStep!=="trials";$("go").hidden=activeStep==="trials";
 $("to-trial").hidden=activeStep!=="decision";
 if(activeStep==="trials"){if(window.boardLoop)window.boardLoop.renderTrials();else renderTrials();}else if(rendered)render(rendered);
 requestAnimationFrame(slide);
}
for(const b of document.querySelectorAll("[data-step]"))b.onclick=()=>setStep(b.dataset.step);
document.querySelector("[data-return]").onclick=()=>setStep("discover");
$("to-trial").onclick=()=>setStep("trials");
$("scope").onchange=()=>$("supplier-fields").hidden=$("scope").value!=="dual";
window.addEventListener("resize",slide);
document.addEventListener("DOMContentLoaded",()=>{
 const side=$("left-panel");
 if(window.matchMedia("(max-width:740px)").matches){
   try{
     if(localStorage.getItem("meli.rail.compact")===null){
       document.querySelector(".layout").classList.add("rail-compact");
       const b=$("left-toggle");b.setAttribute("aria-expanded","false");b.setAttribute("aria-label","展开侧栏");b.title="展开侧栏";
     }
   }catch{}
 }
 if(typeof ResizeObserver==="function"){
   const observer=new ResizeObserver(slide);
   observer.observe(side);observer.observe(document.querySelector(".flow"));observer.observe(document.querySelector(".policies"));
 }
 requestAnimationFrame(slide);
});
const choices={
 steady:"客单价至少 11,000 CLP；保守贡献率至少 20%；留更高运费和售后预留。",
 balanced:"客单价至少 9,500 CLP；保守贡献率至少 18%；更多机会，仍需通过压力测试。",
 bundle:"客单价至少 12,000 CLP；只看包装数量明确的多件装；保守贡献率至少 22%。"};
async function api(path, body){const req=body?{method:"POST",headers:{"Content-Type":"application/json","X-Local-Proof":proof},body:JSON.stringify(body)}:{};
 const out=await fetch(path,req);const x=await out.json();if(!out.ok)throw Error(x.error||"操作失败");return x;}
function link(url,title){try{const u=new URL(url);if(u.protocol!=="https:"||u.username||u.password||!/(^|\.)(mercadolibre\.cl|1688\.com)$/.test(u.hostname)) return null;
 const tag=node("a",title);tag.href=u.href;tag.target="_blank";tag.rel="noopener noreferrer";return tag;}catch{return null;}}
function priceCell(cell,label,value){
 const n=Number(value);
 if(value==null||value===""||!Number.isFinite(n))return cell(label,"待核",null);
 const c=cell(label,money.format(n)+" 智利比索","≈ ¥"+yuan.format(n/fx())+" 人民币");
 c.classList.add("money-pair");return c;
}
function buildCard(x,i){
 const box=node("article",undefined,"rec product"), row=node("div",undefined,"product-grid"), item=node("div",undefined,"product-identity"),names=node("div",undefined,"names");
 const cell=(label,main,sub)=>{const z=node("div",undefined,"product-cell");z.append(node("small",label,"cell-label"),node("strong",main));if(sub)z.append(node("small",sub));return z;};
 box.dataset.itemId=x.id;box.classList.toggle("is-selected",window.boardLoop?.isSelected(x)===true);
 const direct=link(x.url,x.title||x.id), best=(x.offers||[])[0];
 const ranked=window.boardLoop?.rank(x,rendered);
 const rank=node("small","#"+(i+1),"rank-no");rank.title="按全清单推荐顺序";
 if(direct)direct.title=x.public_reference?"查看美客多公开列表（非商品详情）":"查看原商品";
 const meta=node("small",[(ranked?ranked.score+" 分":""), x.public_reference?"公开列表":(x.kind||"来源待核")].filter(Boolean).join(" · "),"rank-label");
 meta.title=[x.id,x.observed].filter(Boolean).join(" / ");
 names.append(direct||node("strong",x.title||x.id),meta);
 item.append(rank,thumb(x),names);
 const topScore=best?.score;
 const volume=window.boardLoop?.volumeText(x) || ["待取证","挂牌不等于成交"];
 const demand=cell("成交依据",volume[0].replace(" · 累计下限",""),volume[1]);
 if(volume[0].includes("累计下限"))demand.querySelector("strong").after(node("small","累计下限 · 非月销量"));
 const match=cell("货源匹配",Number.isFinite(topScore)?topScore+"/100":"未匹配",best?"非同款认证":null);
 const price=priceCell(cell,"挂牌价",x.price);
 const net=x.economy?priceCell(cell,"预计贡献 / 包",x.economy.net):cell("预计贡献 / 包",x.state==="排除"?"未测算":"待核成本",null);
 if(x.economy)net.append(node("small","保守估算 "+x.economy.margin+"%"));
 const why=cvText(x.why?.[0]||"待核");
 const risk=cell("建议与风险",x.state,x.state==="排除"?(why.startsWith("低于")?"低于客单价门槛":why):(x.public_reference&&x.risks?.[0])||(why.startsWith("达到客单")?"核实规格与代发报价":why));
 risk.title=why;risk.classList.add("risk-cell");box.dataset.decision=x.state;
 if(x.state==="优先核价")risk.classList.add("qualified");
 const action=node("div",undefined,"product-action");
 row.append(item,demand,match,price,net,risk,action);
 box.append(row);
 const inspect=node("button","分析");inspect.type="button";inspect.setAttribute("aria-pressed",String(window.boardLoop?.isSelected(x)===true));inspect.onclick=()=>window.boardLoop?.inspect(x);action.append(inspect);
 if(activeStep==="discover"){
   if(x.state!=="排除"){
    const detailButton=node("button","去核价");action.append(detailButton);
    detailButton.onclick=()=>{
     setStep("decision");const target=[...$("cards").children,...$("reject").children].find(n=>n.dataset.itemId===x.id);
     if(target?.parentElement.id==="reject")target.closest(".discard").open=true;
     const d=target?.querySelector("details");if(d){d.open=true;d.querySelector("summary")?.focus({preventScroll:true});target.scrollIntoView({block:"nearest"});}
    };
   }
   return box;
 }
 const detail=node("details");detail.append(node("summary","查看货源、成本与风险"));
 const bar=node("div",undefined,"links"),m=link(x.url,x.public_reference?"美客多公开列表 ↗":"美客多原商品 ↗");if(m)bar.append(m);detail.append(bar);
 for(const s of x.offers||[]){
   const included=node("div",undefined,"links"),a=link(s.url,"1688："+s.title+" ↗");if(a)included.append(a);else included.append(node("span",s.title));
   included.append(node("small",`匹配度 ${s.score}/100 · ${s.quote?"参考 "+amount(s.quote,"CNY"):"报价未核"} · ${s.notes.join("、")}`));detail.append(included);
 }
 if(!x.offers?.length)detail.append(node("p","没有已匹配的货源。"));
 if(x.economy){
   const e=x.economy;detail.append(node("p",`每包贡献估算 ${amount(e.net)} 至 ${amount(e.upper)} · 压力情景 ${amount(e.stress)} · 贡献率区间 ${e.margin}%–${e.margin_high}%`));
   const costs=node("div",undefined,"costs");for(const [k,v] of Object.entries(e.costs))costs.append(node("div",`${k} ${amount(v)}`));detail.append(costs,node("p",e.scope));
 }
 if(x.risks?.length){const ul=node("ul");for(const t of x.risks)ul.append(node("li",t));detail.append(ul);}
 else if(x.state==="待核")detail.append(node("p","校核点：同规格、单件发货、实际物流与税费口径未验，不宜直接下单。"));
 if(x.observed)detail.append(node("small","观察日期："+x.observed));box.append(detail);
 if(x.state!=="排除"&&["public","live","market","partial"].includes(rendered?.mode)){
   const go=node("button",records().some(y=>y.id===x.id)?"已在跟踪":"加入跟踪");go.disabled=records().some(y=>y.id===x.id);go.onclick=()=>track(x,go);
   action.append(go);
 }
 return box;
}
let decisionLens="all";
const lenses={
 all:()=>true,
 verify:x=>x.state==="待核"||x.state==="优先核价",
 sold:x=>(Number.isSafeInteger(x.public_volume?.floor)&&x.public_volume.floor>0)||(Number.isSafeInteger(x.sold_quantity)&&x.sold_quantity>0),
 supply:x=>!!x.offers?.length,
 skip:x=>x.state==="排除"||x.state==="不建议买样"
};
function resetLens(){decisionLens="all";$("find-listing").value="";pageNo=0;}
function applyLens(rows,isDemo){
 $("decision-tools").hidden=isDemo;
 const query=$("find-listing").value.trim().toLocaleLowerCase();
 const scope=rows.filter(x=>!query||[x.id,x.title].some(value=>String(value||"").toLocaleLowerCase().includes(query)));
 for(const button of document.querySelectorAll("[data-lens]")){
   button.setAttribute("aria-pressed",String(button.dataset.lens===decisionLens));
   button.querySelector("b").textContent=scope.filter(lenses[button.dataset.lens]).length;
 }
 const filtered=scope.filter(lenses[decisionLens]);
 const show=!isDemo&&(query!==""||decisionLens!=="all");
 $("query-count").parentElement.hidden=!show;
 if(show)set("query-count","筛选结果 "+filtered.length+" / "+rows.length+" 条，保留原推荐顺序。");
 return isDemo?rows:filtered;
}
function filterNow(){
 pageNo=0;
 if(!rendered)return;
 if(!$("right-panel").hidden)$("close-inspector").click();
 render(rendered);
}
for(const button of document.querySelectorAll("[data-lens]"))button.onclick=()=>{decisionLens=button.dataset.lens;filterNow();};
$("find-listing").oninput=filterNow;
$("clear-query").onclick=()=>{resetLens();filterNow();};
function render(data){
 if(rendered?.mode!==data.mode)resetLens();

 rendered=data;window.boardLoop?.refresh(data);set("fx-note",rateNote());set("strategy-note",cvText(choices[strategy]));
 const counts=data.rows.filter(x=>x.state==="优先核价").length;
 set("checked",data.scanned);set("count",counts);
 set("mode",({public:"公开观察",demo:"模拟",live:"双端实时",partial:"实时不完整",market:"美客多实盘行情"})[data.mode]||"—");
 set("info",data.mode==="public"?"公开挂牌和已售标记；近30天订单与可承接量另取证。排名不代表可采购。":
   data.mode==="demo"?"演示数据：不构成采购建议，不展示虚假商品链接。":
   data.mode==="market"? (data.price_band ? `智利挂牌价格（样本 ${data.scanned}）最低 ${amount(data.price_band.low)}、中位 ${amount(data.price_band.median)}、最高 ${amount(data.price_band.high)}。仅挂牌价，非成交或利润。` : "官方接口返回空样本；不代表市场没有成交。") :
   data.mode==="partial"?"至少一端未验通，以下不是完整采购清单。":
   `已匹配 ${data.sources} 条货源数据。实际物流和合规未核对前，只提示优先核价。`);
 const ordered=[...data.rows].sort((a,b)=>{
   const ar=window.boardLoop?.rank(a,data),br=window.boardLoop?.rank(b,data);
   return ar&&br?(ar.tier-br.tier||br.score-ar.score||a.id.localeCompare(b.id)):0;
 });
 const listed=applyLens(ordered,data.mode==="demo");
 const rankedMode=data.mode!=="demo", per=10, pages=Math.max(1,Math.ceil(listed.length/per));
 pageNo=Math.max(0,Math.min(pageNo,pages-1));
 $("page-strip").hidden=!rankedMode||pages<2;
 $("page-prev").disabled=pageNo===0;$("page-next").disabled=pageNo>=pages-1;
 set("page-label",`第 ${pageNo+1} / ${pages} 页 · 每页 ${per} 条 · 按推荐度`);
 const keep=rankedMode?listed.slice(pageNo*per,(pageNo+1)*per):listed.filter(x=>x.state==="优先核价"||x.state==="待核");
 const other=rankedMode?[]:listed.filter(x=>!keep.includes(x));
 document.querySelector(".discard").hidden=rankedMode;
 $("cards").replaceChildren(...keep.map((x,i)=>buildCard(x,rankedMode?ordered.indexOf(x):i)));
 $("reject").replaceChildren(...other.map((x,i)=>buildCard(x,i+keep.length)));
 if(!keep.length)$("cards").append(node("p",rankedMode&&ordered.length?"没有符合筛选条件的商品，请切换范围或清除筛选。":"当前没有可展示的商品。","empty"));
 set("reject-count",`（${other.length}）`);
}
async function preview(kind){
 const seq=++stamp;mode=kind;painted="";pageNo=0;$("examples").textContent=kind==="demo"?"返回公开观察":"切换演示";
 try{const x=await api("/api/preview",{kind,strategy});if(seq===stamp)render(x);}
 catch(e){if(seq===stamp)set("info",e.message);}
}
async function sync(){
 try{
 const s=await api("/api/state");lastState=s;
 set("connection",s.running?"本机 / 扫描中":s.verified?(s.scan_scope==="market"?"本机 / 美客多已验通":"本机 / 双端已验通"):s.last_at?"本机 / 连接待核":"本机 / 未验通");
 $("go").disabled=s.running;
 if(s.running&&mode==="live")set("info",s.scan_scope==="market"?"后台正在查询智利站挂牌行情…":"后台正在查询美客多和 1688…");
 if(mode==="live"&&!s.running&&s.data&&s.data.strategy===strategy){
   const sig=s.last_at+"|"+strategy+"|"+s.scan_scope;if(painted===sig)return;painted=sig;render(s.data);
   const errors=Object.entries(s.issues||{}).map(([k,v])=>k+"："+v);
   if(errors.length)set("info",errors.join("　"));
   else if(s.next_at)set("info",$("info").textContent+" 下次："+new Date(s.next_at).toLocaleString("zh-CN"));
 }else if(mode==="live"&&!s.running&&Object.keys(s.issues||{}).length){
   set("info",Object.values(s.issues).join("　"));
 }
 }catch(e){set("connection","本机 / 服务未连接");}
}
async function scan(fromDialog=false){
 if(waiting)return;
 waiting=true;++stamp;
 try{
   await api("/api/scan",{strategy,scan_scope:$("scope").value,mt:$("mt").value,key:$("key").value,secret:$("secret").value,token:$("token").value,auto:$("auto").checked});
   mode="live";rendered=null;painted="";resetLens();$("decision-tools").hidden=true;$("query-count").parentElement.hidden=true;for(const k of ["mt","key","secret","token"])$(k).value="";
   $("cards").replaceChildren();$("reject").replaceChildren();set("checked","—");set("count","—");set("mode","查询中");set("reject-count","");set("info",$("scope").value==="market"?"后台正在查询智利站挂牌行情…":"后台正在查询美客多和 1688…");set("setup-status","");
   if(fromDialog&&$("connect-dialog").open)$("connect-dialog").close();
   await sync();
 }catch(e){
   if(fromDialog)set("setup-status",e.message);
   else if(/凭证/.test(e.message)){set("setup-status",e.message);$("connect-dialog").showModal();}
   else set("info",e.message);
 }finally{waiting=false;}
}
for(const b of document.querySelectorAll("[data-s]"))b.onclick=()=>{
 strategy=b.dataset.s;for(const u of document.querySelectorAll("[data-s]"))u.setAttribute("aria-pressed",String(u===b));set("strategy-note",cvText(choices[strategy]));slide();
 if(mode==="live"){
   rendered=null;++stamp;painted="";resetLens();$("decision-tools").hidden=true;$("query-count").parentElement.hidden=true;$("cards").replaceChildren();$("reject").replaceChildren();set("checked","—");set("count","—");set("mode","等待新扫描");set("reject-count","");
   set("info","策略已切换；点「扫描真实数据」应用新策略。");
 }else void preview(mode);
};
$("page-prev").onclick=()=>{if(rendered&&pageNo>0){pageNo--;render(rendered);}};
$("page-next").onclick=()=>{if(rendered&&pageNo+1<Math.ceil(rendered.rows.length/10)){pageNo++;render(rendered);}};
$("setup").onclick=()=>$("connect-dialog").showModal();
$("connect").onclick=()=>scan(true);
$("go").onclick=()=>{if(activeStep==="decision"&&$("scope").value!=="dual"){$("scope").value="dual";$("scope").onchange();}else if(activeStep==="discover"&&$("scope").value!=="market"){$("scope").value="market";$("scope").onchange();}return scan(false);};
$("examples").onclick=()=>preview(mode==="demo"?"public":"demo");
$("disconnect").onclick=async()=>{try{await api("/api/disconnect",{});for(const k of ["mt","key","secret","token"])$(k).value="";
 $("auto").checked=false;set("setup-status","已清空凭证、停止自动刷新。");await preview("public");await sync();}catch(e){set("setup-status",e.message);}};
set("strategy-note",cvText(choices[strategy]));setStep("discover");
(async()=>{await preview("public");await sync();if(lastState&&(lastState.running||lastState.data)){
 mode="live";if(lastState.data){strategy=lastState.data.strategy;for(const b of document.querySelectorAll("[data-s]"))b.setAttribute("aria-pressed",String(b.dataset.s===strategy));set("strategy-note",cvText(choices[strategy]));}$("auto").checked=!!lastState.auto;$("scope").value=lastState.scan_scope==="dual"?"dual":"market";$("scope").onchange();slide();await sync();}
 setInterval(sync,2000);})();
