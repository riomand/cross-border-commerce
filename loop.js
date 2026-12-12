"use strict";
(() => {
const $=id=>document.getElementById(id), mk=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
const root=document.querySelector(".layout"), panel=$("right-panel"), contents=$("single");
const stages=["待核价","待人工下单","采购已下单","待交运","运输中","已妥投","退回或取消"];
const proofKey="meli-workbench.volume-evidence.v1", importedKey="meli-workbench.recent-sales.v1", dealKey="meli-workbench.fulfillment.v1";
const read=k=>{try{const v=JSON.parse(localStorage.getItem(k)||"{}");return v&&typeof v==="object"&&!Array.isArray(v)?v:{};}catch{return {};}};
const write=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v));return true;}catch{return false;}};
let selected=null, chosenMode="public";
const today=()=>new Date().toISOString().slice(0,10);
const iso=()=>new Date().toISOString();
const quant=(input)=>{if(String(input).trim()==="")return null;const n=Number(input);return Number.isSafeInteger(n)&&n>=0&&n<=99999999?n:null;};
const fresh=d=>{const gap=(Date.parse(today())-Date.parse(d||""))/86400000;return Number.isFinite(gap)&&gap>=0&&gap<=7;};
const demo=x=>String(x.id||"").startsWith("DEMO-");
const selkey=x=>"MLC/"+x.id;
function ownProof(x){return read(proofKey)[selkey(x)]||{};}
function capacity(v){return fresh(v.date)&&v.basis&&v.source&&[v.committed,v.stock,v.delivery].every(n=>n!==null&&Number.isSafeInteger(n))?Math.min(v.committed,v.stock,v.delivery):null;}
function recent(x){
 const v=ownProof(x), imported=read(importedKey)[selkey(x)];
 const candidates=[v,imported].filter(y=>y&&fresh(y.date)&&Number.isSafeInteger(y.sold)&&y.source&&y.basis);
 candidates.sort((a,b)=>(b.date||"").localeCompare(a.date||"")||(a.basis==="own"?-1:b.basis==="own"?1:0));
 return candidates[0]||null;
}
function publicFloor(x){return Number.isSafeInteger(x.public_volume?.floor)?x.public_volume.floor:null;}
function volumeText(x){
 if(demo(x))return x.id==="DEMO-1"?["模拟近30天：86 包","模拟可承接：8 包"]:["模拟：无量证","不作为可成交量"];
 const v=ownProof(x), r=recent(x), liveCount=Number.isSafeInteger(x.sold_quantity)?x.sold_quantity:null, floor=publicFloor(x), qty=capacity(v);
 const basis=r?({own:"本店实付·导入/录入",third:"第三方估算",other:"人工核对"}[r.basis]||"手动录入"):"";
 return [r?("近30天 "+r.sold+" 包 · "+basis):liveCount!==null?("平台累计售出 "+liveCount+" · 非30天"):floor!==null?("公开已售 "+floor.toLocaleString("zh-CN")+"+ · 累计下限"):"近30天量待取证",
 qty===null?"可承接量待核":"可承接 "+qty+" 包 · 手动证据"];
}
function rank(x,data){
 const tiers={"优先核价":0,"待核":1,"不建议买样":2,"排除":3};
 const r=recent(x),floor=publicFloor(x), cum=Number.isSafeInteger(x.sold_quantity)?x.sold_quantity:floor;
 const demand=r?Math.min(r.basis==="third"?26:35,Math.round(12*Math.log10(1+r.sold))):cum===null?0:Math.min(12,Math.round(4*Math.log10(1+cum)));
 const fit=Math.round((x.offers?.[0]?.score||0)*.25);
 const econ=x.economy?Math.max(0,Math.min(25,Math.round(x.economy.margin*.7)+(x.economy.stress>0?6:0))):0;
 const term=x.state==="排除"?0:x.state==="不建议买样"?3:5+(Number(x.price)>=(data?.policy?.ticket||11000)?5:0)+(capacity(ownProof(x))>0?5:0);
 const cap=x.state==="排除"?25:!r||!x.economy?59:100;
 return {tier:tiers[x.state]??3,score:Math.min(cap,demand+fit+econ+term),demand,fit,econ,term};
}
$("volume-import").onclick=()=>{
 const out=$("volume-import-status"), data=$("volume-csv").value.trim(), source=$("volume-source").value.trim(), basis=$("volume-basis").value;
 if(!source||!data||data.length>90000){out.textContent="请填写来源和有效的三列 CSV（最多 500 条）。";return;}
 let lines=data.replace(/^\uFEFF/,"").split(/\r?\n/).filter(x=>x.trim());
 if(lines[0]?.match(/^(商品ID|item_id),/i))lines=lines.slice(1);
 if(!lines.length||lines.length>500){out.textContent="请提供 1–500 条记录。";return;}
 const pending={},ids=new Set();
 for(const [i,line] of lines.entries()){
   const [id,v,date,...extra]=line.split(",").map(s=>s.trim()),n=quant(v||"");
   if(extra.length||!/^MLC(?:U)?\d{5,18}$/.test(id||"")||n===null||!/^\d{4}-\d{2}-\d{2}$/.test(date||"")||!Number.isFinite(Date.parse(date))||new Date(date).toISOString().slice(0,10)!==date||date>today()||ids.has(id)){
     out.textContent="第 "+(i+1)+" 条无效或重复，未导入任何记录。";return;
   }
   ids.add(id);pending["MLC/"+id]={sold:n,date,basis,source:source.slice(0,100)};
 }
 const snapshot=read(importedKey);
 for(const [key,val] of Object.entries(pending)){if(!snapshot[key]||val.date>=snapshot[key].date)snapshot[key]=val;}
 if(!write(importedKey,snapshot)){out.textContent="浏览器本机存储不可用，未保存。";return;}
 const matched=(rendered?.rows||[]).filter(x=>ids.has(x.id)).length;
 out.textContent="读取 "+ids.size+" 条，当前清单精确命中 "+matched+" 条；超过7天保留为历史，不参加当前排序。";
 if(rendered)render(rendered);
};
function markSelected(){
 document.querySelectorAll(".product[data-item-id]").forEach(el=>{
  const on=!panel.hidden&&selected?.id===el.dataset.itemId;
  el.classList.toggle("is-selected",on);
  const b=el.querySelector(".product-action button[aria-pressed]");if(b)b.setAttribute("aria-pressed",String(on));
 });
}
function show(on){panel.hidden=!on;markSelected();}
function left(on){
 root.classList.toggle("rail-compact",!on);
 const toggle=$("left-toggle"),label=on?"收起侧栏":"展开侧栏";
 toggle.setAttribute("aria-expanded",String(on));toggle.setAttribute("aria-label",label);toggle.title=label;
 try{localStorage.setItem("meli.rail.compact",on?"0":"1");}catch{}
 requestAnimationFrame(slide);
}
$("left-toggle").onclick=()=>left(root.classList.contains("rail-compact"));
try{if(localStorage.getItem("meli.rail.compact")==="1")left(false);}catch{}
$("close-inspector").onclick=()=>show(false);
$("strategy-host").append($("strategy-block"));
function section(title){const s=mk("section",undefined,"inspect-section");s.append(mk("h4",title));contents.append(s);return s;}
function formField(label,kind,value,max){
 const l=mk("label",label),x=mk("input");x.type=kind;if(value!==undefined&&value!==null)x.value=String(value);if(max)x.maxLength=max;
 if(kind==="number"){x.min="0";x.max="99999999";x.step="1";x.inputMode="numeric";}
 l.append(x);return [l,x];
}
function panelContents(x){
 contents.replaceChildren(mk("h3",x.title||x.id),mk("p",x.kind||"来源待核"));
 const m=link(x.url,"查看美客多商品 ↗");if(m)contents.append(m);
 const vol=section("01 / 成交依据与可承接量"),v=ownProof(x), view=volumeText(x);
 vol.append(mk("p",view.join("；"),"inspect-result"),mk("p","挂牌价、累计销量与近 30 天出单不可互换。可承接量取已确认需求、可交货量和线路容量的最小值；不是销量预测。手工录入的证据不等同官方核验。"));
 const vSource=recent(x);
 if(vSource)vol.append(mk("p","近30天证据来源："+vSource.source+" · 截至 "+vSource.date));
 if(x.public_volume){
   const a=link(x.public_volume.url,"查公开已售标记 ↗");if(a)vol.append(a);
   vol.append(mk("p",x.public_volume.scope+"（"+x.public_volume.snapshot_age+"）。"));
 }
 const parts=rank(x,rendered);vol.append(mk("p",`推荐分 ${parts.score}/100：需求 ${parts.demand}/35 · 匹配 ${parts.fit}/25 · 贡献 ${parts.econ}/25 · 履约与风险 ${parts.term}/15。与可采购不是一回事。`));
 if(!demo(x)){
   const details=mk("details");details.append(mk("summary","录入可核实的量证（可选）"));vol.append(details);
   const grid=mk("div",undefined,"fit-grid");
   const specs=[["sold","近30天订单件数（包）","number"],["date","统计截止日","date"],["committed","确认需求（包）","number"],["stock","同规格可交货量（包）","number"],["delivery","同期线路容量（包）","number"],["source","来源或凭证编号","text"]];
   const fields={};
   for(const [k,label,type] of specs){const [l,f]=formField(label,type,v[k],140);grid.append(l);fields[k]=f;}
   const basisLabel=mk("label","近30天来源口径"),basis=mk("select");
   for(const [k,label] of [["","选择来源"],["own","本店已支付订单汇总（未扣退货）"],["third","第三方市场估算"],["other","采购方或人工核对"]]){const op=mk("option",label);op.value=k;basis.append(op);}
   basis.value=v.basis||"";basisLabel.append(basis);details.append(grid,basisLabel);
   const feedback=mk("p","");feedback.setAttribute("role","status");const save=mk("button","保存量证");
   save.onclick=()=>{
      const r={basis:basis.value,date:fields.date.value,source:fields.source.value.trim().slice(0,140)};
      for(const k of ["sold","committed","stock","delivery"])r[k]=quant(fields[k].value);
      if(!r.basis||!r.date||!r.source||Object.keys(fields).filter(k=>fields[k].type==="number").some(k=>fields[k].value!==""&&r[k]===null)){feedback.textContent="请填口径、有效日期和来源，数量必须为非负整数。";return;}
      const all=read(proofKey);all[selkey(x)]=r;
      if(!write(proofKey,all)){feedback.textContent="本机存储不可用，未保存。";return;}
      vol.querySelector(".inspect-result").textContent=volumeText(x).join("；");feedback.textContent=fresh(r.date)?"已保存本机证据":"已保存为历史证据，超过 7 天不计算当前可承接量。";
      if(rendered)render(rendered);
   };details.append(save,feedback);
 }
 const fit=section("02 / 1688 规格核对");
 const offers=x.offers||[];
 if(!offers.length)fit.append(mk("p","没有匹配到可核实的货源。须用「扫描并匹配货源」连接 1688 权限后取证。"));
 const review=mk("ul");fit.append(review);
 for(const s of offers.slice(0,3)){
   const li=mk("li"),a=link(s.url,s.title||"1688 货源");
   li.append(a||mk("span",s.title||"供货记录"),mk("div",`${s.score}/100 · ${s.notes.join("、")} · ${s.moq==null?"起订待核":"起订 "+s.moq+" 包"} · ${s.quote?amount(s.quote,"CNY"):"缺报价"}`));
   review.append(li);
 }
 const b=mk("button","规格核对建议"),reply=mk("p",""); reply.setAttribute("role","status");
 b.onclick=()=>{const a=offers[0];reply.textContent=a?"规则建议：先让供应商核同包装、材质、尺寸，以及实际单件代发价。"+(a.moq!==1||!a.dropship?"起订或代发未证，不视为可采购。":"即使可代发，也需核平台面单、交件时限和实际线路。"):"规则建议：先按中文同用途词找货，明确包装量和材质后再比价。当前不生成同款或利润结论。";};
 const model=mk("button","本地模型复核"),modelOut=mk("p","");modelOut.setAttribute("role","status");
 model.onclick=async()=>{model.disabled=true;modelOut.textContent="正在请求本机模型…";try{const y=await api("/api/fit-review",{id:x.id,strategy,mode:demo(x)?"demo":chosenMode});modelOut.textContent=y.note;}catch(e){modelOut.textContent=e.message;}finally{model.disabled=false;}};
 fit.append(b,model,reply,modelOut);
 const risk=section("03 / 价格、利润与风险");
 risk.append(mk("p",amount(x.price)+" · 挂牌参考"),mk("p",x.economy?amount(x.economy.net)+" / 包 · 保守贡献情景；压力情景 "+amount(x.economy.stress):"未取得关键报价 / 履约证据，不显示利润。"));
 const ul=mk("ul");
 for(const k of [...(x.why||[]),...(x.risks||[])].slice(0,4))ul.append(mk("li",cvText(k)));risk.append(ul);
 if(!demo(x)&&x.state!=="排除"){const btn=mk("button","加入采购跟踪");btn.onclick=()=>{track(x,btn);remember(x);};risk.append(btn);}
}
function inspect(x){selected=x;show(true);panelContents(x);panel.scrollTop=0;}
function remember(x){const all=read(dealKey);const k=selkey(x);if(!all[k]){all[k]={stage:stages[0],qty:null,cost:null,order:"",carrier:"",tracking:"",logs:[]};write(dealKey,all);}}
function renderTrials(){
 const list=$("trial-list"), base=records(), all=read(dealKey);
 const count=base.reduce((acc,x)=>{const tr=all["MLC/"+x.id],i=tr?.stage||stages[0];acc[i]=(acc[i]||0)+1;return acc;},{});
 list.replaceChildren();
 if(!base.length){list.append(mk("p","还没有跟踪商品。先在单品右栏或核价页加入采购跟踪。","empty"));return;}
 list.append(mk("p",stages.map(k=>k+" "+(count[k]||0)).join("　"),"deal-banner"));
 for(const x of base){
   const key="MLC/"+x.id;
   const stat=all[key]||{stage:x.status==="已妥投"?"已妥投":x.status==="已人工试单"?"采购已下单":x.status==="退回或取消"?"退回或取消":"待核价",logs:[],note:x.note||""};
   const card=mk("article",undefined,"rec deal-card");card.append(mk("h3",x.title),mk("p","智利 · "+(x.kind||"候选")+" · 手工留痕"));
   const steps=mk("div");for(const k of stages.slice(0,6))steps.append(mk("span",k,"stage-chip"+(k===stat.stage?" stage-current":"")));if(stat.stage===stages[6])steps.append(mk("span",stat.stage,"stage-chip stage-current"));card.append(steps);
   const form=mk("div",undefined,"record-actions"), controls={},labels=[["qty","实际采购量（包）","number"],["cost","每包采购价（人民币）","number"],["order","采购单号 / 凭证号","text"],["carrier","承运商","text"],["tracking","物流单号","text"],["note","复盘备注（不填买家身份资料）","text"]];
   for(const [k,label,ty] of labels){const [l,f]=formField(label,ty,stat[k],k==="note"?200:80);if(k==="cost"){f.step=".01";f.max=1000000;}form.append(l);controls[k]=f;}
   const stage=mk("select");stage.setAttribute("aria-label","采购履约状态 · "+x.title);
   const now=Math.max(0,stages.indexOf(stat.stage)),choices=new Set([now]);
   if(now<5)choices.add(now+1);if(now>=2&&now<=5)choices.add(6);
   for(const i of choices){const o=mk("option",stages[i]);o.value=stages[i];stage.append(o);}stage.value=stat.stage;
   const result=mk("p","");result.setAttribute("role","status");
   const submit=mk("button","保存本机记录","primary");
   submit.onclick=()=>{
      const qty=quant(controls.qty.value),cv=controls.cost.value.trim(),cost=cv===""?null:Number(cv);
      const next={stage:stage.value,qty,cost,logs:stat.logs||[]};
      for(const k of ["order","carrier","tracking","note"])next[k]=controls[k].value.trim().slice(0,k==="note"?200:80);
      const n=stages.indexOf(next.stage);
      if((controls.qty.value!==""&&qty===null)||(cost!==null&&(!Number.isFinite(cost)||cost<0||cost>1000000))){result.textContent="数量须为非负整数，采购价须是有效金额。";return;}
      if(n>=2&&n<=5&&(!qty||cost===null||!next.order)){result.textContent="登记已下单前，请补采购数量、实际每包价和采购单号。";return;}
      if(n>=4&&n<=5&&(!next.carrier||!next.tracking)){result.textContent="登记运输中或妥投前，请补承运商和物流单号。";return;}
      if(stat.stage!==next.stage)next.logs=[...next.logs,{when:iso(),stage:next.stage}].slice(-18);
      const live=read(dealKey);live[key]=next;
      if(write(dealKey,live))renderTrials();else result.textContent="本机存储不可用，未保存。";
   };
   form.append(stage,submit);card.append(form,result);
   if(stat.cost!=null)card.append(mk("p","实际货价（未含物流）："+amount(stat.cost,"CNY")+" / 包"));
   const actions=mk("div",undefined,"record-actions"),ml=link(x.url,"美客多原商品 ↗");if(ml)actions.append(ml);const data=rendered?.rows?.find(r=>r.id===x.id);if(data){const view=mk("button","打开右侧单品分析");view.onclick=()=>inspect(data);actions.append(view);const src=(data.offers||[]).find(y=>y.url);const source=src&&link(src.url,"打开 1688 货源，由你下单 ↗");if(source)actions.append(source);}
   card.append(actions);
   if(stat.logs?.length){const d=mk("details");d.append(mk("summary","履约时间线"));const ul=mk("ul");stat.logs.forEach(y=>ul.append(mk("li",new Date(y.when).toLocaleString("zh-CN")+" · "+y.stage)));d.append(ul);card.append(d);}
   list.append(card);
 }
}
const partnerKey="meli-workbench.partner-snapshot.v1";
function itemId(x){
 const id=String(x.id||"").toUpperCase();
 if(!/^MLC\d{5,18}$/.test(id))return "";
 if(x.public_reference || chosenMode==="public"){
   try{if(new URL(x.url).pathname.match(/\/(?:p|up)\//i))return "";}catch{return "";}
 }
 return id;
}
function partnerTable(){
 const saved=read(partnerKey),rows=Array.isArray(saved.rows)?saved.rows:[], target=$("partner-result");
 target.replaceChildren();
 if(!rows.length){$("partner-summary").textContent="尚未导入第三方数据。连接状态：未授权实时接口。";return;}
 const board=new Map((rendered?.rows||[]).map(x=>[itemId(x),x]).filter(([id])=>id));
 const matched=rows.filter(r=>board.has(r.id)),useful=matched.filter(r=>fresh(r.date));
 $("partner-summary").textContent=saved.name+" · 已导入 "+rows.length+" 条 · 同商品 ID 命中 "+matched.length+" 条（其中近 7 天 "+useful.length+" 条）。第三方销量是估算；公开累计与近 30 天销量不计算差值。";
 const table=mk("table"),head=mk("thead"),hr=mk("tr"),body=mk("tbody");
 for(const h of ["智利商品","美客多挂牌","第三方挂牌","第三方近 30 天销量","对照结论"]){const th=mk("th",h);th.scope="col";hr.append(th);}
 head.append(hr);
 for(const r of [...matched,...rows.filter(r=>!board.has(r.id))]){
   const x=board.get(r.id), tr=mk("tr");
   const identity=mk("td",x?.title||r.id), market=mk("td",x?.price!=null?amount(x.price):"—"), vendor=mk("td",r.price!=null?amount(r.price):"未提供"), count=mk("td",r.units==null?"未提供":money.format(r.units)+" 件（估算）");
   if(x)identity.append(mk("small",r.id));
   if(x){
     const live=Number.isSafeInteger(x.sold_quantity)?x.sold_quantity:null;
     const floor=publicFloor(x);
     if(x.observed)market.append(mk("small",String(x.observed)));
     market.append(mk("small",live!==null?"平台累计："+money.format(live):floor!==null?"公开累计下限："+money.format(floor)+"+":"没有可核平台成交量"));
   }
   count.append(mk("small","截至 "+r.date+(fresh(r.date)?"":" · 历史数据")));
   const verdict=mk("td",!x?"未命中：缺同 ID 挂牌":!fresh(r.date)?"同 ID · 历史参考":r.price==null?"同 ID · 无第三方挂牌价":"同 ID · 需核对采集时间、规格和促销");
   tr.append(identity,market,vendor,count,verdict);body.append(tr);
 }
 table.append(head,body); target.append(table);
}
$("compare-open").onclick=()=>{partnerTable();$("compare-dialog").showModal();};
$("partner-entry").onclick=()=>{$("connect-dialog").close();$("compare-open").click();$("partner-import").open=true;};
$("partner-file").onchange=async e=>{
 const file=e.target.files[0]; if(!file)return;
 if(file.size>90000){$("partner-status").textContent="CSV 超过 90 KB，请分批导出。";e.target.value="";return;}
 try{$("partner-csv").value=await file.text();$("partner-status").textContent="文件已读取，点击导入并对比。";}catch{$("partner-status").textContent="文件无法读取，请粘贴 CSV。";}
 e.target.value="";
};
$("partner-save").onclick=()=>{
 const name=$("partner-name").value.trim(), raw=$("partner-csv").value.trim().replace(/^\uFEFF/,""), output=$("partner-status");
 if(!name || !raw || raw.length>90000){output.textContent="请填写数据源名称和 CSV。";return;}
 let lines=raw.split(/\r?\n/).filter(line=>line.trim());
 const header=lines[0]?.split(",").map(x=>x.trim().replace(/^"|"$/g,"").toLowerCase()).join(",");
 if(["item_id,sold_30d,as_of,price_clp","商品id,近30天销量,截止日期,挂牌价"].includes(header))lines.shift();
 if(!lines.length || lines.length>500){output.textContent="请提供 1–500 条记录。";return;}
 const rows=[],ids=new Set();
 for(const [i,line] of lines.entries()){
   const [key,sales,date,price,...remaining]=line.split(",").map(x=>x.trim().replace(/^"|"$/g,""));
   const id=key.toUpperCase(),units=/^\d{1,8}$/.test(sales)?quant(sales):null,cost=/^\d{1,8}$/.test(price)?quant(price):null;
   if(remaining.length || !/^MLC\d{5,18}$/.test(id) || ids.has(id) || !/^\d{4}-\d{2}-\d{2}$/.test(date||"") || !Number.isFinite(Date.parse(date)) || new Date(date).toISOString().slice(0,10)!==date || date>today() || (sales!==""&&units===null) || (price!==""&&(!cost||cost<=0)) || (units===null&&cost===null)){
     output.textContent="第 "+(i+1)+" 条有无效字段、不是智利商品 ID 或 ID 重复。原数据未更改。";return;
   }
   ids.add(id);rows.push({id,units,date,price:cost});
 }
 if(!write(partnerKey,{name,rows})){output.textContent="无法保存，请检查浏览器的本机存储。";return;}
 $("partner-csv").value="";output.textContent="已替换本机对比快照；不会改写挂牌数据、销量证据或采购排名。";partnerTable();
};
$("partner-clear").onclick=()=>{
 if(!write(partnerKey,{})){$("partner-status").textContent="无法清空浏览器存储。";return;}
 $("partner-status").textContent="已清空本机第三方对比快照。";partnerTable();
};

window.boardLoop={inspect,remember,volumeText,renderTrials,rank,isSelected(x){return !panel.hidden&&selected?.id===x.id;},refresh(data){chosenMode=data.mode;if($("compare-dialog").open)partnerTable();}};
if(rendered)render(rendered);
requestAnimationFrame(slide);
})();
