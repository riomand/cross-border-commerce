"""Market/supplier matching and conservative screening; never places orders."""
import datetime as dt
from decimal import Decimal as D, InvalidOperation, ROUND_HALF_UP
import re, json
from pathlib import Path

FX_CLP_PER_CNY=154

POLICIES={
 "steady": {"name":"稳健优先","ticket":11000,"margin":20,"freight":3000,"returns":".08","match":75},
 "balanced":{"name":"均衡筛选","ticket":9500,"margin":18,"freight":2500,"returns":".06","match":75},
 "bundle":{"name":"组合装","ticket":12000,"margin":22,"freight":3200,"returns":".07","match":80}}
SEARCH=[
 ("束线带","bridas de silicona reutilizables organizador cables","可重复硅胶束线带 理线 12件"),
 ("自粘线夹","clips autoadhesivos organizador cables silicona","硅胶自粘理线夹 固定 12件")]
RISK=re.compile(r"bater[ií]a|battery|aerosol|medical|m[eé]dic[oa]|cosm[eé]tic|insecticida|juguete|infantil|réplica|replica|imitación|武器|刀具|电池|带电|化妆品|药品|儿童|仿牌|食品|侵权",re.I)
BRANDS=re.compile(r"apple|airpods|disney|lego|nintendo|samsung|mi\s+home|3m|小米|苹果|迪士尼",re.I)
GENERAL=re.compile(r"generic|general|gen[eé]ric|sin marca|无品牌",re.I)
CLIPS=re.compile(r"clip|pinza|autoadhesiv|fijaci[oó]n|粘|固定夹|线夹",re.I)
TIES=re.compile(r"brida|reutiliz|atadura|束线带|扎带|绑带|硅胶带",re.I)
SILICONE=re.compile(r"silicon[ae]?|硅胶",re.I)
PLASTIC=re.compile(r"pl[aá]stic|\babs\b|塑料|尼龙",re.I)

def dec(x,high=10**8):
    if x is None or x=="" or isinstance(x,bool): return None
    try: n=D(str(x))
    except (InvalidOperation,ValueError): return None
    return n if n.is_finite() and 0<n<=high else None
def pack(value):
    found=set()
    for pattern in (r"\b(\d{1,3})\s*(?:piezas?|pcs|unidades|unid\b)",r"(\d{1,3})\s*(?:件|条|只|个)[装套包]?",r"(?:paquete|pack)\s+de\s+(\d{1,3})"):
        found.update(int(x) for x in re.findall(pattern,value,re.I) if int(x)>0)
    return next(iter(found)) if len(found)==1 else None

def signature(item):
    title=str(item.get("title",""))
    text=title+" "+" ".join(str(x) for x in item.get("signals",[]))
    kinds=[n for n,p in (("clip",CLIPS),("tie",TIES)) if p.search(text)]
    materials=[n for n,p in (("silicone",SILICONE),("plastic",PLASTIC)) if p.search(text)]
    return {"text":text,"kind":kinds[0] if len(kinds)==1 else None,
            "mat":materials[0] if len(materials)==1 else None,"pack":pack(title),
            "risk":bool(RISK.search(text) or BRANDS.search(text))}

def match(m,s):
    a,b=signature(m),signature(s)
    if a["risk"] or b["risk"] or a["kind"] is None or a["kind"]!=b["kind"]: return None
    if a["mat"] and b["mat"] and a["mat"]!=b["mat"]: return None
    if a["pack"] and b["pack"] and a["pack"]!=b["pack"]: return None
    score=45+25*(bool(a["mat"]) and a["mat"]==b["mat"])+30*(bool(a["pack"]) and a["pack"]==b["pack"])
    notes=["用途一致"]
    if a["mat"] and a["mat"]==b["mat"]: notes.append("材质词一致")
    if a["pack"] and a["pack"]==b["pack"]: notes.append(f"数量词均为 {a['pack']} 件")
    else: notes.append("包装数量未证实")
    return score,notes
def fmt(d):
    return float(d.quantize(D(".01"),rounding=ROUND_HALF_UP))
def economy(p, raw_quote, moq, policy):
    if moq is not None and moq>1:
        return None
    # Stated screening assumption, not a live rate.
    rate=D(FX_CLP_PER_CNY)
    p=D(p)
    costs={"1688货价":D(raw_quote)*rate,"国内转运":D(2)*rate,"跨境履约":D(policy["freight"]),
           "包装":D(250),"汇兑预留":D(150),"售后退货预留":p*D(policy["returns"]),
           "获客与其他预留":p*D(".03")}
    fixed=D(1650) if p<=15650 else D(0)
    optimistic=p
    conservative=p/D("1.19")  # scenario, not a claim about this listing's VAT treatment
    commission=D(".15")       # scenario; seller calculator needed for an account-specific fee
    income=lambda base: base*(1-commission)-fixed
    subtotal=sum(costs.values())
    low,high=income(conservative)-subtotal,income(optimistic)-subtotal
    stress=income(conservative)*D(".95")-subtotal-costs["跨境履约"]*D(".2")
    all_costs={"税费差额预留":p-conservative,"平台佣金（估）":conservative*commission,"低价固定费":fixed,**costs}
    return {"net":fmt(low),"upper":fmt(high),"margin":fmt(low/p*100),"margin_high":fmt(high/p*100),
            "stress":fmt(stress),"stress_margin":fmt(stress/p*100),
            "costs":{k:fmt(v) for k,v in all_costs.items()},"currency":"CLP",
            "scope":"贡献率以买家观察价为分母；未验证本店结算、运费及企业所得税，不是成交利润。"}

def shortlist(markets,source_items,strategy,mode):
    policy=POLICIES[strategy]
    rows=[]
    for m in markets:
        r={k:m.get(k) for k in ("id","title","url","price","kind","observed","thumbnail","sold_quantity","public_volume","public_reference")}
        price=dec(m.get("price")); sig=signature(m)
        r.update(state="待核",economy=None,offers=[],why=[],risks=[])
        if m.get("brand_benchmark"):
            r.update(state="排除",why=["品牌价带参照，不作为采购建议。"])
        elif sig["risk"]:
            r.update(state="排除",why=["命中受限品类、品牌或仿冒关键词；不作为采购建议。"])
        elif price is None:
            r.update(why=["缺少可比售价，暂不计算利润。"])
        elif price<policy["ticket"]:
            r.update(state="排除",why=[f"低于 {policy['ticket']:,} CLP 客单价门槛，固定费和履约成本挤压利润。"])
        elif strategy=="bundle" and (sig["pack"] or 0)<2:
            r.update(state="排除",why=["组合装策略只保留数量明确的多件装。"])
        else:
            pairs=[]
            for s in source_items:
                evidence=match(m,s)
                if not evidence: continue
                score,notes=evidence
                q=dec(s.get("drop_price"),10000) or dec(s.get("price"),10000)
                moq=dec(s.get("moq"),1000)
                pairs.append({"id":s["id"],"title":s["title"],"url":s["url"],"seller":s.get("seller",""),"score":score,
                              "notes":notes,"quote":str(q) if q else None,
                              "quote_kind":"代发参考价" if dec(s.get("drop_price"),10000) else "批发参考价",
                              "moq":int(moq) if moq else None,"dropship":bool(s.get("dropship"))})
            pairs.sort(key=lambda x:(-x["score"],x["quote"] is None,dec(x["quote"]) or D("100000")))
            r["offers"]=pairs[:3]
            eligible=[x for x in pairs if x["score"]>=policy["match"] and x["quote"] and x["moq"]==1 and x["dropship"]]
            if not eligible:
                r["why"]=["达到客单门槛，但缺可核对的匹配规格、单件代发报价或供货证明。"]
            else:
                own=eligible[0]; e=economy(price,dec(own["quote"]),own["moq"],policy)
                r.update(economy=e,primary=own["id"])
                reasons=["关键词匹配不等于同款；国内一件代发不等于能送智利。",
                         "重量、平台面单、3 个工作日交运及退货成本要按实际路线确认。",
                         "未完成目的地准入、商标、产品合规及适用税费核验。"]
                if mode!="live": reasons.insert(0,"本页测算不是实时双平台认证数据。")
                r["risks"]=reasons
                if e["margin"]<policy["margin"] or e["stress"]<=0:
                    r.update(state="不建议买样",why=["保守利润率或压力测试未达当前策略门槛。"])
                else:r.update(state="优先核价",why=["按保守假设通过利润和压力测试；需核实报价与路线，再决定是否买样。"])
        if m.get("public_risk"):
            r["risks"].insert(0,m["public_risk"])
        rows.append(r)
    order={"优先核价":0,"待核":1,"不建议买样":2,"排除":3}
    rows.sort(key=lambda x:(order[x["state"]],-(x.get("economy") or {}).get("stress",0),-(dec(x.get("price")) or 0)))
    return rows

def public():
    data=[
      ("MLCU5295472948","12 件普通自粘理线夹",2625,"https://www.mercadolibre.cl/12-organizadores-de-cables-clips-de-cable-autoadhesivos/up/MLCU5295472948"),
      ("MLC2037258334","12 件可调硅胶理线器",5331,"https://www.mercadolibre.cl/12-piezas-organizador-de-cables-silicona-ajustable/p/MLC2037258334"),
      ("MLC2076698203","12 件长款可重复硅胶理线束线带",7720,"https://www.mercadolibre.cl/organizador-de-cables-de-silicona-reutilizable-12-piezas-12/p/MLC2076698203"),
      ("MLC2029838734","12 件硅胶束线带",11159,"https://www.mercadolibre.cl/paquete-de-12-bridas-de-silicona-para-la-gestion-de-cables-general/p/MLC2029838734"),
      ("MLC2033080664","12 件自粘硅胶固定线夹",12010,"https://www.mercadolibre.cl/paquete-de-12-soportes-de-fijacion-de-cables-autoadhesivos-general/p/MLC2033080664")]
    # URLs are sourcing leads observed through indexed links, not verified quotes.
    leads=[
      {"id":"695024363167","title":"创意硅胶绑带 数据线收纳","url":"https://detail.1688.com/offer/695024363167.html"},
      {"id":"672547004061","title":"可重复硅胶绑带 绕线器","url":"https://detail.1688.com/offer/672547004061.html"},
      {"id":"695233906263","title":"数据线固定夹 无痕粘贴","url":"https://detail.1688.com/offer/695233906263.html"}]
    return [{"id":i,"title":t,"price":p,"url":u,"kind":"公开网页观察价","observed":"2026-12-12（检索记录）"} for i,t,p,u in data],leads

def public_board():
    base,leads=public()
    root=Path(__file__).resolve().parent
    rows=json.loads((root/"customer_samples.json").read_text())
    sold=json.loads((root/"public_volume.json").read_text())
    for key,cat,title,price,pack,_,risk,url,*extra in rows:
        base.append({"id":"PUB-"+key,"title":title,"kind":"公开列表观察价","price":price,
                     "url":url,"observed":"2026-12-12（索引采样）","public_reference":True,
                     "public_volume":sold.get(key),"public_risk":risk,
                     "brand_benchmark":len(extra)>1 and extra[1] is True})
    return base,leads

def demo():
    m=[{"id":"DEMO-1","title":"12 件硅胶束线带","price":20900,"url":"","kind":"模拟（非实价）","observed":dt.date.today().isoformat()},
       {"id":"DEMO-2","title":"12 件自粘硅胶理线夹","price":4200,"url":"","kind":"模拟（非实价）"},
       {"id":"DEMO-3","title":"电池款束线带","price":17000,"url":"","kind":"模拟（非实价）"}]
    s=[{"id":"DEMO-S","title":"12 件可重复硅胶束线带","url":"","price":"8","drop_price":"8","moq":"1","dropship":True},
       {"id":"DEMO-W","title":"12 件尼龙束线带","url":"","price":"4","moq":"1","dropship":True}]
    return m,s
