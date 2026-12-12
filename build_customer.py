from pathlib import Path
from html import escape
from decimal import Decimal as D
import base64, hashlib, json
from engine import public,economy,POLICIES,FX_CLP_PER_CNY
d=Path(__file__).resolve().parent
samples=json.loads((d/'customer_samples.json').read_text())
quote=[4,6,7.5,9,8]
risks=['低客单，跨境固定成本敏感','需核尺寸/适用线径；固定费占比高','长款规格容易错配；售价低于当前门槛','需验同长度、材质、整包报价与面单交件','粘性和残胶要实测；核规格与整包报价']
for i,m in enumerate(public()[0]):
    samples.append([m['id'],'理线',m['title'],m['price'],12,quote[i],risks[i],m['url']])
assert len(samples)==len({r[0] for r in samples})==30
def clp(x):return f'{x:,.0f}'
def cny(x):return f'¥{x/FX_CLP_PER_CNY:,.2f}'
def unit(x):return f'{clp(x)} CLP · {cny(x)}'
def pair(x):return f'<strong>{clp(x)} CLP</strong><small>{cny(x)} 人民币</small>'
def svg(cat):
    paths={'理线':'<path d="M5 10h18a5 5 0 0 1 0 10H9a4 4 0 0 0 0 8h18"/><rect x="15" y="7" width="8" height="9" rx="2"/>','旅行收纳':'<rect x="5" y="10" width="23" height="17" rx="4"/><path d="M12 10V7h9v3m-7 10h9m-9-3h2"/>','家居收纳':'<rect x="5" y="10" width="23" height="16" rx="2"/><path d="M4 10h25V6H4zm11 7h4"/>','家具防护':'<rect x="5" y="5" width="23" height="23" rx="4"/><circle cx="11" cy="11" r="2"/><circle cx="22" cy="11" r="2"/><circle cx="11" cy="22" r="2"/><circle cx="22" cy="22" r="2"/>'}
    return f'<span class="spec-icon" role="img" aria-label="品类示意，非商品原图"><svg viewBox="0 0 33 33" aria-hidden="true">{paths[cat]}</svg><small>示意</small></span>'
cards=[]; picks=0
volumes=json.loads((d/'public_volume.json').read_text())
for id,cat,name,price,pack,quote_cny,risk,source,*extras in samples:
    freight=extras[0] if extras else 3000
    brand=len(extras)>1 and extras[1]
    pol={**POLICIES['steady'],'freight':freight}
    e=economy(D(price),D(str(quote_cny)),1,pol)
    # For this fixed-freight sensitivity case, buy price enters net linearly.
    zero=economy(D(price),D(0),1,pol)
    cap=min(zero['net']-price*.20,zero['stress'])
    eligible=not brand and price>=11000 and e['margin']>=20 and e['stress']>0
    picks+=eligible
    state='可询价' if eligible else ('品牌参照' if brand else '暂不采购')
    qty='核价后 1–2 包' if eligible else '0 包'
    qty_note='现在不下单；MOQ 待核' if eligible else '当前不建议备货'
    mref='商品原页' if id.startswith('MLC') else '公开列表来源'
    keys=escape(' '.join([cat,name,id,risk]).lower(),quote=True)
    costs=''.join(f'<div><span>{escape(k)}</span><b>{unit(v)}</b></div>' for k,v in e['costs'].items())
    floor=volumes.get(id,{}).get('floor')
    demand_label=f'{floor:,}+ · 累计下限' if floor is not None else '近30天量待取证'
    demand_points=min(12,int(4*__import__('math').log10(1+floor))) if floor is not None else 0
    score=demand_points+max(0,int(e['margin']/2))+(5 if price>=11000 else 0)
    cards.append((not eligible,score,price, f'''<details class="item" data-cat="{cat}" data-eligible="{int(eligible)}" data-search="{keys}"><summary class="rows">
<div class="identity">{svg(cat)}<div><strong>{escape(name)}</strong><small>{cat} · {pack} 件/包 · 情景排序 {score} 分</small></div></div>
<div><small class="mlabel">成交依据</small><strong>{demand_label}</strong><small>非近 30 天订单量</small></div><div class="p"><small class="mlabel">公开挂牌</small>{pair(price)}</div>
<div><small class="mlabel">采购量</small><strong>{qty}</strong><small>{qty_note}</small></div>
<div class="nums"><small class="mlabel">情景贡献 / 包</small><span class="base">{pair(e['net'])}</span><span class="stress">{pair(e['stress'])}</span><small>未核价情景 · {e['margin']:.1f}% 基准</small></div>
<div><span class="tag {'pass' if eligible else ''}">{state}</span><small>{escape(risk)}</small></div><span class="chevron" aria-hidden="true">⌄</span>
</summary><div class="item-details"><div class="evidence"><a href="{escape(source,quote=True)}" target="_blank" rel="noopener noreferrer">{mref} ↗</a><span>挂牌价来自公开索引或此前观察；不代表成交价、销量或库存。</span></div>
<div class="why"><div><b>货源与采购量</b><p>未验证同款、1688 报价、MOQ 或代发。{qty_note}。{"报价和实际交件满足门槛后最多买样两包。" if eligible else "先核报价和履约，再重新评估。"}</p></div><div><b>假设采购与运费</b><p>假设货价 {unit(quote_cny*FX_CLP_PER_CNY)} / 包；跨境履约 {unit(freight)} / 包。{"目标贡献率 20% 的可询价上限约 "+unit(max(0,cap))+" / 包（仍须有正压力贡献）。" if cap>0 and not brand else "当前门槛下不建议据此询购。"}</p></div><div><b>主要风险</b><p>{escape(risk)}。促销、商标授权、体积重、妥投时限和逆向退货仍需校验。</p></div></div>
<div class="cost-grid">{costs}</div></div></details>'''))
cards.sort(key=lambda x:(x[0],-x[1],-x[2]))
css=(d/'ui.css').read_text()
css+='''
.showcase{max-width:1300px;margin:auto;padding:24px 25px 52px}.showcase .mast{padding-bottom:16px}.status{font-size:.75rem;letter-spacing:.06em;font-weight:700;color:#32566b}.opening{display:flex;justify-content:space-between;align-items:end;gap:18px;margin:20px 0 11px}.opening h1{font-size:clamp(1.55rem,3vw,2.8rem);margin:2px 0;color:#142a3d}.opening p{margin:3px 0;font-size:.84rem;color:#3c5264}.numbers{display:flex;gap:5px;align-items:center}.numbers span{border-left:1px solid #93a8bc;padding:0 12px;text-align:left}.numbers b{display:block;font-size:1.45rem}.numbers small{color:#344e62;white-space:nowrap}.filters{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px;padding:7px 9px;border-radius:17px;margin-bottom:10px}.cluster{display:flex;gap:5px;flex-wrap:wrap;align-items:center}.filters button{min-height:34px;padding:4px 10px;border-color:transparent;background:transparent}.filters button[aria-pressed=true]{background:#f8fbfff0;border-color:#fff;box-shadow:0 2px 7px #344c642c;font-weight:670}.filters input{min-height:34px;max-width:220px}.notice{margin:0 0 10px;padding:8px 12px;border-radius:13px;background:#e7edf3e8;color:#30495d;font-size:.78rem;line-height:1.55}.listing{border-radius:18px;overflow:hidden;background:#edf2f6;box-shadow:0 10px 40px #273b4f22;border:1px solid #a4b6c5}.rows{display:grid;grid-template-columns:minmax(190px,1.65fr) minmax(90px,.65fr) minmax(94px,.78fr) minmax(103px,.83fr) minmax(130px,1.02fr) 15px;align-items:center;gap:10px;padding:8px 12px}.thead{font-size:.75rem;font-weight:700;color:#324e64;border-bottom:1px solid #bac8d5;background:#dce6ee}.identity{display:flex;gap:8px;align-items:center;min-width:0}.identity strong{font-size:.9rem}.rows strong{display:block;overflow-wrap:anywhere}.rows small{display:block;color:#425a6d;font-size:.69rem;margin-top:2px;overflow-wrap:anywhere}.item{background:#f3f6f9;border-bottom:1px solid #c5d0db}.item:nth-of-type(even){background:#e9eff4}.item:last-child{border:0}.item summary{min-height:57px;cursor:pointer;list-style:none;font-size:.82rem}.item summary::-webkit-details-marker{display:none}.item summary:hover{background:#dce8f0}.item[open] .chevron{transform:rotate(180deg)}.tag{display:inline-block;background:#d8e2eb;color:#2a4359;font-size:.69rem;border-radius:5px;padding:2px 6px;font-weight:700}.tag.pass{background:#c4e2de;color:#124944}.spec-icon{width:43px;min-width:43px;height:44px;border:1px solid #aebecb;color:#315a71;display:grid;place-items:center;border-radius:8px;background:linear-gradient(145deg,#f3fbfb,#c9dbe9);padding:2px}.spec-icon svg{width:26px;height:23px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round}.spec-icon small{font-size:.55rem;margin:0}.item-details{padding:10px 14px 14px;border-top:1px dashed #b3c6d5}.evidence{display:flex;gap:9px 17px;flex-wrap:wrap;font-size:.76rem;color:#405a6e}.why,.cost-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:10px}.why div,.cost-grid div{padding:8px;background:#e3ebf1;border-radius:9px;font-size:.76rem;color:#31495b}.why p{margin:4px 0;line-height:1.5}.cost-grid span,.cost-grid b{display:block}.cost-grid b{margin-top:3px}.mlabel{display:none!important}.stress{display:none}.pressure .base{display:none}.pressure .stress{display:block}.empty-state{padding:12px}.show-foot{margin-top:10px;font-size:.78rem;color:#2f4659}
@media(max-width:720px){.showcase{padding:12px 10px 25px}.opening{display:block;margin:12px 0 8px}.numbers{margin-top:9px}.numbers span:first-child{padding-left:0;border:0}.rows{grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;padding:8px}.thead{display:none}.identity{grid-column:1/-1}.rows>div:nth-child(5){grid-column:1/-1}.chevron{display:none}.mlabel{display:block!important}.why,.cost-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.status{font-size:.62rem}.filters input{max-width:100%;min-width:0}}
'''
css+="""
.customer-layout{display:grid;grid-template-columns:138px minmax(0,1fr);gap:11px}.customer-left{align-self:start;padding:9px;border-radius:14px}.customer-left h2,.customer-inspect h2{font-size:.9rem;margin:0 0 8px}.customer-left button{display:block;width:100%;margin:4px 0;text-align:left;min-height:30px;padding:4px 8px;font-size:.76rem}.customer-left button[aria-pressed=true]{background:white;font-weight:700}.customer-left small{font-size:.69rem;color:#405a6e;display:block;margin:6px 0}.customer-layout.left-closed{grid-template-columns:minmax(0,1fr)}.customer-inspect{position:fixed;z-index:7;right:10px;top:72px;width:min(330px,calc(100vw - 20px));max-height:calc(100vh - 84px);overflow:auto;padding:13px;border-radius:16px;border:1px solid #a7bacb;background:#edf3f7;box-shadow:0 12px 50px #162f5655}.customer-inspect p,.customer-inspect li{margin:5px 0;font-size:.79rem;color:#3c556a}.customer-inspect button{min-height:31px;font-size:.76rem;padding:4px 8px}.customer-inspect .cluster{justify-content:space-between}.customer-inspect .sim{padding:8px;border-radius:9px;background:#dbe9ef;margin-top:8px}.customer-inspect ol{padding-left:20px}.dock-controls{display:flex;gap:6px}
@media(max-width:780px){.customer-layout,.customer-layout.left-closed{display:block}.customer-left{margin-bottom:8px}.customer-left button{display:inline-block;width:auto}.customer-left h2{display:inline-block;margin-right:6px}.customer-left small{display:none}.dock-controls{flex-wrap:wrap}.customer-inspect{top:auto;bottom:8px;max-height:62vh}}
"""
css+="""
@media(min-width:721px){.showcase .rows{grid-template-columns:minmax(152px,1.5fr) minmax(89px,.8fr) minmax(83px,.7fr) minmax(85px,.75fr) minmax(96px,.83fr) minmax(97px,.92fr) 12px}}
@media(max-width:720px){.item .rows>div:nth-child(5){grid-column:auto}.item .rows>div:nth-child(6){grid-column:span 2}}
"""
css+="""
.customer-left .rail-small{display:none}.customer-layout.left-closed{grid-template-columns:52px minmax(0,1fr)}.customer-layout.left-closed .customer-left .rail-small{display:inline}.customer-layout.left-closed .customer-left .rail-text,.customer-layout.left-closed .customer-left h2,.customer-layout.left-closed .customer-left small{display:none}.customer-layout.left-closed .customer-left button{text-align:center}.customer-left #view-left{width:auto;margin-top:0;padding:4px 7px}
@media(max-width:780px){.customer-layout.left-closed{display:block}.customer-layout.left-closed .customer-left .rail-top{display:inline-flex;margin:0 8px 0 0}}
"""
script='''const root=document.querySelector('.showcase'),items=[...document.querySelectorAll('.item')],search=document.getElementById('search');let category='全部',only=false,pagina=0;
function paint(){const text=search.value.trim().toLowerCase(),valid=items.filter(row=>!((category!=='全部'&&row.dataset.cat!==category)||(only&&row.dataset.eligible!=='1')||(text&&!row.dataset.search.includes(text))));const pages=Math.max(1,Math.ceil(valid.length/10));pagina=Math.min(pagina,pages-1);items.forEach(row=>row.hidden=true);valid.slice(pagina*10,pagina*10+10).forEach(row=>row.hidden=false);document.getElementById('shown').textContent=valid.length;document.getElementById('empty').hidden=valid.length!==0;document.getElementById('cpages').hidden=pages<2;document.getElementById('cpage').textContent='第 '+(pagina+1)+' / '+pages+' 页';document.getElementById('cprev').disabled=pagina===0;document.getElementById('cnext').disabled=pagina>=pages-1;}
for(const b of document.querySelectorAll('[data-filter]'))b.onclick=()=>{category=b.dataset.filter;for(const x of document.querySelectorAll('[data-filter]'))x.setAttribute('aria-pressed',x===b);pagina=0;paint();};
document.getElementById('only').onclick=e=>{only=!only;e.currentTarget.setAttribute('aria-pressed',only);pagina=0;paint();};
document.getElementById('cprev').onclick=()=>{pagina=Math.max(0,pagina-1);paint();};
document.getElementById('cnext').onclick=()=>{pagina++;paint();};
document.getElementById('pressure').onclick=e=>{const v=root.classList.toggle('pressure');e.currentTarget.setAttribute('aria-pressed',v);e.currentTarget.textContent=v?'压力情景：开':'压力情景：关';};
search.oninput=()=>{pagina=0;paint();};paint();
const left=document.getElementById('customer-left'),ins=document.getElementById('customer-inspect'),analysis=document.getElementById('selected-item'),steps=document.getElementById('demo-steps'),stageText=document.getElementById('demo-status');let at=-1;
const labels=['市场量证已核对','1688 同款与报价已核对','人工下单已登记','已交承运商','在途','妥投完成'];
function right(open){ins.hidden=!open;document.getElementById('view-right').setAttribute('aria-expanded',open);}
document.getElementById('view-left').onclick=(e)=>{const off=document.querySelector('.customer-layout').classList.toggle('left-closed');e.currentTarget.setAttribute('aria-expanded',!off);e.currentTarget.setAttribute('aria-label',off?'展开侧栏':'收起侧栏');};
document.getElementById('view-right').onclick=()=>right(ins.hidden);document.getElementById('close-right').onclick=()=>right(false);
for(const row of items)row.addEventListener('toggle',()=>{if(row.open){const name=row.querySelector('.identity strong').textContent;analysis.textContent=name+'：仅有公开挂牌，近30天成交量和1688成交报价未验。';right(true);}});
document.getElementById('next-stage').onclick=()=>{at=(at+1)%labels.length;stageText.textContent=labels[at]+'（模拟）';steps.hidden=false;};
'''
def h(s):return base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()
policy=f"default-src 'none'; style-src 'sha256-{h(css)}'; script-src 'sha256-{h(script)}'; img-src 'none'; base-uri 'none'; form-action 'none'"
buttons=''.join(f'<button type="button" data-filter="{c}" aria-label="{c}" title="{c}" aria-pressed="{str(c=="全部").lower()}"><span class="rail-small" aria-hidden="true">{dict(zip(["全部","理线","旅行收纳","家具防护","家居收纳"],["◈","⌁","▣","⬡","▤"]))[c]}</span><span class="rail-text">{c}</span></button>' for c in ['全部','理线','旅行收纳','家具防护','家居收纳'])
page=f'''<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="{policy}"><meta name="referrer" content="no-referrer"><title>智利选品台 · 客户展示版</title><style>{css}</style></head>
<body><main class="showcase"><header class="mast"><div class="mark"><span class="logo" aria-hidden="true">◈</span><div><b>全球选品台</b><small>MARKET INTELLIGENCE / CHILE</small></div></div><span class="status">客户展示 · 非实时 · 2026.12.12</span></header>
<div class="opening"><div><div class="eyebrow">智利站 / 中国直发试算</div><h1>轻小件选品清单</h1><p>公开价格做筛选，成本用情景测算；点击任一商品可看来源、成本与风险。</p></div><div class="numbers"><span><b>{len(samples)}</b><small>挂牌样本</small></span><span><b>{len(volumes)}</b><small>有公开已售量</small></span><span><b>{picks}</b><small>情景下可询价</small></span><span><b>0</b><small>已核实可采购</small></span></div></div>
<div class="filters glass"><div class="cluster"><button id="only" aria-pressed="false">只看可询价</button></div><div class="cluster"><input id="search" type="search" aria-label="搜索商品" placeholder="搜索品类 / 商品"><button id="view-right" aria-expanded="false">履约演示</button><button id="pressure" aria-pressed="false">压力情景：关</button></div></div>
<p class="notice"><b>稳健门槛：</b>挂牌价 ≥ {unit(11000)}，基准单包贡献率 ≥ 20%，压力情景贡献大于零。运费 +20%、扣费后收入 −5%。1 元人民币 ≈ 154 CLP，非实时汇率。图片位为品类示意，非商品照片。</p>
<div class="customer-layout"><aside id="customer-left" class="customer-left glass"><div class="rail-top"><h2>区域与类目</h2><button id="view-left" type="button" aria-label="收起侧栏" title="收起侧栏" aria-expanded="true">▥</button></div><small>智利 · 中国直发 · 稳健筛选</small>{buttons}</aside><section class="listing" aria-label="商品清单"><div class="rows thead" aria-hidden="true"><span>商品 / 公开来源</span><span>成交量线索</span><span>挂牌价</span><span>采购量</span><span>情景贡献 / 包</span><span>风险与建议</span><span></span></div>{''.join(c[3] for c in cards)}<div id="empty" class="empty-state" hidden>没有符合筛选条件的商品。</div></section></div>
<aside id="customer-inspect" class="customer-inspect" hidden><div class="cluster"><h2>单品分析</h2><button id="close-right">收起</button></div><p id="selected-item">展开任一商品查看量证与核价提示。</p><div class="sim"><b>履约演示 · 合成数据</b><p>模拟需求 10 包、可供 8 包、物流容量 12 包时，可承接 8 包。示例不关联上面的公开商品。</p><button id="next-stage">演示下一步</button><div id="demo-steps" hidden><p id="demo-status" role="status"></p></div></div></aside>
<div id="cpages" class="page-strip" hidden><button id="cprev">上一页</button><span id="cpage"></span><button id="cnext">下一页</button></div><p class="show-foot" role="status">当前符合 <span id="shown">30</span> 个挂牌样本。基准/压力测算均未经过真实报价、税务或运费验证，不是采购指令或会计净利润。</p>
</main><script>{script}</script></body></html>'''
(d/'智利选品台-客户展示版.html').write_text(page)
print(len(samples),picks,len(page.encode()))
