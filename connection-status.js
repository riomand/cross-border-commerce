"use strict";
(() => {
const dialog=document.getElementById("connect-dialog");
const head=dialog.querySelector(".dialog-head");
const el=(tag,text)=>{const e=document.createElement(tag);if(text)e.textContent=text;return e;};
const box=el("details"), open=el("summary","三路连接检查"), test=el("button","检查连接"), status=el("p"), list=el("ul");
box.className="volume-import";test.type="button";
status.setAttribute("role","status");
box.append(open,el("p","只直连固定官方地址，不读取或提交平台凭证。不把网页响应当作已读到商品数据。"),test,status,list);
head.after(box);
const descriptions={
 meli:"智利搜索接口。拿到只读授权并读到商品后，才算行情验通。",
 ali:"开放平台网关。正式商品读取仍需 AppKey、授权和签名测试。",
 partner:"尚未确认官方入口；可先导入第三方 CSV 对比。",
};
test.onclick=async()=>{
 test.disabled=true;list.replaceChildren();status.textContent="检查中…";
 try{
   const result=await api("/api/connections/check",{});
   for(const row of result.sources){
     const li=el("li"), label=el("strong",row.name+"：");
     const transport=row.network==="reachable"?"已收到 HTTP "+row.http+"；":row.network==="unreachable"?"未收到网络响应；":"";
     li.append(label,document.createTextNode(transport+(row.data==="verified"?"最近授权读取 "+row.count+" 条（"+row.data_at+"）。":descriptions[row.key])));
     list.append(li);
   }
   status.textContent="检查时间："+result.checked_at;
 }catch{status.textContent="检查未完成。若刚升级，请刷新工作台后重试。";}
 finally{test.disabled=false;}
};
})();
