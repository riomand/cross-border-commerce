#!/usr/bin/env python3
import csv, datetime, hashlib, hmac, io, json, os, re, secrets, sys, threading, time
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

ROOT=Path(__file__).resolve().parent
PORT=int(os.environ.get("MELI_LOCAL_PORT","8764"))
HOST=f"127.0.0.1:{PORT}"
PROOF=secrets.token_urlsafe(32)
COST={
 "buy_cny":"国内单件采购（CNY）","cn_cny":"境内运费（CNY）","ship":"跨境运费（CLP）",
 "pack":"包装（CLP）","fx":"汇兑预留（CLP）","returns":"退货预留（CLP）","other":"其他未扣成本（CLP）"}
SAMPLES=[
 ("MLC2037258334","12 Piezas Organizador De Cables Silicona Ajustable","https://www.mercadolibre.cl/12-piezas-organizador-de-cables-silicona-ajustable/p/MLC2037258334"),
 ("MLCU5295472948","12 Organizadores De Cables, Clips De Cable Autoadhesivos","https://www.mercadolibre.cl/12-organizadores-de-cables-clips-de-cable-autoadhesivos/up/MLCU5295472948"),
 ("MLC2076698203","Organizador De Cables De Silicona Reutilizable, 12 Piezas","https://www.mercadolibre.cl/organizador-de-cables-de-silicona-reutilizable-12-piezas-12/p/MLC2076698203")]
class Issue(Exception):
    def __init__(self,msg,status=400): super().__init__(msg); self.status=status
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*_args,**_kwargs): return None

def link(value,domain):
    if not isinstance(value,str) or not value or any(ord(c)<33 for c in value) or "\\" in value: return ""
    try:
        u=urlsplit(value)
        h=u.hostname or ""
        if u.scheme=="https" and (h==domain or h.endswith("."+domain)) and not u.username and not u.password and u.port in (None,443):
            return value
    except ValueError: pass
    return ""

def txt(x,n=180):
    return str(x or "")[:n].strip()
def val(o,k,n=180):
    return txt(o.get(k),n) if isinstance(o,dict) else ""
def call(req,timeout=12):
    try:
        with build_opener(NoRedirect()).open(req,timeout=timeout) as r:
            b=r.read(2000001)
            if len(b)>2000000: raise Issue("接口响应体超出限制",502)
            return json.loads(b)
    except HTTPError as e:
        if e.code in (401,403): raise Issue(f"平台拒绝读取（HTTP {e.code}）：核对授权范围或刷新令牌。",e.code)
        if e.code==429: raise Issue("平台限流（429），本次停止，不自动重试。",429)
        raise Issue(f"平台请求失败（HTTP {e.code}）。",502)
    except (OSError,ValueError): raise Issue("平台网络或响应格式异常。",502)

def thumbnail(value):
    # Only allow the official media host/path; never upgrade or forward an arbitrary URL.
    u=link(value,"mlstatic.com")
    if not u: return ""
    x=urlsplit(u)
    return u if x.hostname=="http2.mlstatic.com" and re.fullmatch(r"/[A-Za-z0-9_.-]{1,240}\.(?:webp|jpg|jpeg|png)",x.path,re.I) and not x.query and not x.fragment else ""

def market(q,token):
    if not token: raise Issue("还没有美客多只读 Access Token。可以先查看公开样本。",401)
    if not q: raise Issue("请输入西语商品关键词。")
    req=Request("https://api.mercadolibre.com/sites/MLC/search?"+urlencode({"q":q,"limit":20}),
                headers={"Authorization":"Bearer "+token,"Accept":"application/json","User-Agent":"MLC-Workbench/0.2"})
    raw=call(req)
    if not isinstance(raw,dict) or not isinstance(raw.get("results"),list):
        raise Issue("没有收到可识别的在售商品数据。",502)
    items=[]
    for item in raw["results"][:20]:
        if not isinstance(item,dict): continue
        url=link(item.get("permalink"),"mercadolibre.cl")
        ident=val(item,"id",40)
        if not url or not re.fullmatch(r"MLC\d+",ident) or item.get("currency_id")!="CLP": continue
        price=item.get("price")
        if isinstance(price,bool) or not isinstance(price,(int,float)) or not 0 < price < 10**10: continue
        items.append({"id":ident,"title":val(item,"title",200),"price":price,"url":url,"kind":"美客多 API","thumbnail":thumbnail(item.get("secure_thumbnail")) or thumbnail(item.get("thumbnail")),
                      "observed":datetime.date.today().isoformat(),"category":val(item,"category_id",30),"sold_quantity":item.get("sold_quantity") if type(item.get("sold_quantity")) is int and 0<=item["sold_quantity"]<=99999999 else None,"signals": [str(x.get("value_name",""))[:70] for x in (item.get("attributes") or []) if isinstance(x,dict) and x.get("id") in {"MATERIAL","UNITS_PER_PACKAGE","PACK_QUANTITY"}][:6]})
    return items

def sign(path,params,secret):
    msg=path+"".join(k+params[k] for k in sorted(params))
    return hmac.new(secret.encode(),msg.encode(),hashlib.sha1).hexdigest().upper()

def supply(q,key,secret,token):
    if not (key and secret and token): raise Issue("1688 搜索需已开通接口及 AppKey、AppSecret、Access Token。",401)
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",key): raise Issue("1688 AppKey 格式不正确。")
    if not q: raise Issue("请输入中文寻源词。")
    path=f"param2/1/com.alibaba.fenxiao.crossborder/product.search.keywordQuery/{key}"
    params={"access_token":token,"searchParams":json.dumps({"keyword":q,"country":"en","pageNo":1,"pageSize":12},ensure_ascii=False,separators=(",",":"))}
    params["_aop_signature"]=sign(path,params,secret)
    req=Request("https://gw.open.1688.com/openapi/"+path,data=urlencode(params).encode(),
                headers={"Content-Type":"application/x-www-form-urlencoded","Accept":"application/json"},method="POST")
    raw=call(req)
    if not isinstance(raw,dict) or raw.get("error") or raw.get("errorCode") or raw.get("error_code"):
        raise Issue("1688 未返回搜索结果，请核对商品搜索权限、签名及令牌。",502)
    container=raw.get("result",raw)
    if isinstance(container,dict) and str(container.get("success","true")).lower() not in {"true","1"}:
        raise Issue("1688 搜索未成功，请核对接口权限。",502)
    rows=container if isinstance(container,list) else next((container[k] for k in ("result","offers","products","data","list") if isinstance(container,dict) and isinstance(container.get(k),list)),None)
    if isinstance(container,dict) and rows is None and isinstance(container.get("result"),dict):
        obj=container["result"]; rows=next((obj[k] for k in ("result","offers","products","data","list") if isinstance(obj.get(k),list)),None)
    if rows is None: raise Issue("1688 返回结构未识别；未生成货源。",502)
    out=[]
    for r in rows[:12]:
        oid=val(r,"offerId",40)
        if not re.fullmatch(r"[0-9]{4,30}",oid): continue
        p=r.get("priceInfo")
        out.append({"id":oid,"title":val(r,"subject",200) or val(r,"subjectTrans",200),"url":"https://detail.1688.com/offer/"+oid+".html",
                    "price":val(p,"price",30),"drop_price":val(p,"consignPrice",30),"ship_hint":val(r.get("productSimpleShippingInfo"),"shippingTimeGuarantee",40),"moq":val(r,"minOrderQuantity",30),
                    "seller":val(r,"sellerOpenId",100) or val(r.get("sellerDataInfo"),"sellerOpenId",100),
                    "dropship":r.get("isOnePsale") in (True,"true"),"kind":"1688 API 候选 · 非确认报价"})
    return out

def money(x,allow_zero=True):
    if x is None or x=="" or isinstance(x,bool): raise ValueError
    try: d=Decimal(str(x))
    except InvalidOperation: raise ValueError from None
    if not d.is_finite() or d>10**10 or d<0 or (not allow_zero and not d): raise ValueError
    return d

def assess(payload):
    urls=[link(payload.get(k),"1688.com") for k in ("supplier","backup")]
    ids=[val(payload,k,100).casefold() for k in ("seller","backup_seller")]
    listing=link(payload.get("listing"),"mercadolibre.cl")
    if not listing or not urls[0]:
        raise Issue("请先指定美客多商品和第一家 1688 商品链接。")
    fields={**COST,"rate":"汇率（每 1 CNY 对应多少 CLP）","net":"预计卖家实收（CLP）","listed":"买家售价（CLP）"}
    nums={}; missing=[]
    for k,name in fields.items():
        try: nums[k]=money(payload.get(k),k not in ("rate","net","listed","buy_cny","ship"))
        except (ValueError,ArithmeticError): missing.append(name)
    flags=[]
    offer_ids=[re.search(r"/offer/(\d+)",u) for u in urls]
    distinct=all(urls) and all(ids) and ids[0]!=ids[1] and all(offer_ids) and offer_ids[0].group(1)!=offer_ids[1].group(1)
    if not distinct: flags.append("缺两家不同供应商的商品与商家证明")
    try: backup_price=money(payload.get("backup_cny"),False)
    except (ValueError,ArithmeticError):
        backup_price=None
        flags.append("缺备选货源的单件报价")
    if payload.get("spec_ok") is not True: flags.append("尚未确认为同规格、同包装")
    if payload.get("route_ok") is not True: flags.append("尚未核实单件、面单和交运时效")
    if payload.get("rule_ok") is not True: flags.append("尚未核实类目及品牌合规")
    if not val(payload,"evidence",400): flags.append("缺报价/汇率/费率来源说明")
    if payload.get("tax_ok") is not True: flags.append("尚未核对实收是否已扣平台费和适用税费")
    result={"status":"待核","title":val(payload,"title",200),"listing":listing,"supplier":urls[0],"backup":urls[1],
            "seller":val(payload,"seller",100),"backup_seller":val(payload,"backup_seller",100),
            "missing":missing,"flags":flags,"evidence":val(payload,"evidence",400),"currency":"CLP","checked":datetime.date.today().isoformat()}
    if missing: return result
    if nums["net"]>nums["listed"]: raise Issue("卖家实收不能高于输入的买家售价。")
    fx_rate=nums["rate"]
    local=(nums["buy_cny"]+nums["cn_cny"])*fx_rate
    total=local+sum(nums[k] for k in ("ship","pack","fx","returns","other"))
    profit=nums["net"]-total
    pressure=nums["net"]*Decimal(".95")-total-nums["ship"]*Decimal(".20")
    margin=profit/nums["net"]*100
    def fmt(x): return str(x.quantize(Decimal(".01"),rounding=ROUND_HALF_UP))
    result.update({k:fmt(v) for k,v in nums.items()})
    result.update({k:fmt(v) for k,v in {"total":total,"profit":profit,"margin":margin,"stress":pressure,
                    "break_even":total,"min_net_20":total/Decimal(".80")}.items()})
    if backup_price is not None:
        alt=profit+(nums["buy_cny"]-backup_price)*fx_rate
        result.update(backup_cny=fmt(backup_price),backup_profit=fmt(alt))
    if margin<20 or pressure<=0:
        result["status"]="不建议买样"
    elif not flags:
        result["status"]="建议人工审批买样"
    return result

class Handler(BaseHTTPRequestHandler):
    server_version="LocalWorkbench"
    def log_message(self,*args): pass
    def emit(self,code,body,mime="application/json; charset=utf-8"):
        self.send_response(code); self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer");self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self'; img-src 'self' https://http2.mlstatic.com; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
    def obj(self,result,code=200):
        self.emit(code,json.dumps(result,ensure_ascii=False,allow_nan=False).encode())
    def host_ok(self): return self.headers.get("Host")==HOST
    def do_GET(self):
        if not self.host_ok(): return self.obj({"error":"仅允许本机地址"},403)
        files={"/":("index.html","text/html; charset=utf-8"),"/screen.css":("screen.css","text/css"),"/app.js":("app.js","text/javascript")}
        if self.path in files:
            name,mime=files[self.path]; data=(ROOT/name).read_bytes()
            if name=="index.html": data=data.replace(b"__PROOF__",PROOF.encode())
            return self.emit(200,data,mime)
        if self.path=="/api/public":
            return self.obj([{"id":i,"title":t,"url":u,"kind":"公开网页样本 · 价格须复查","observed":"2026-12-12（检索记录）"} for i,t,u in SAMPLES])
        if self.path=="/api/health": return self.obj({"ready":True,"app":"meli-workbench-02"})
        return self.obj({"error":"页面不存在"},404)
    def do_POST(self):
        if not self.host_ok() or self.headers.get("Origin")!="http://"+HOST or not hmac.compare_digest(self.headers.get("X-Local-Proof",""),PROOF):
            return self.obj({"error":"禁止跨站访问"},403)
        if self.headers.get_content_type()!="application/json": return self.obj({"error":"需要 JSON"},415)
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=64000: raise Issue("请求长度无效")
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict): raise Issue("请求格式不正确")
            if self.path=="/api/market": output=market(val(data,"q",100),val(data,"token",4096))
            elif self.path=="/api/supply": output=supply(val(data,"q",100),val(data,"key",80),val(data,"secret",4096),val(data,"token",4096))
            elif self.path=="/api/assess": output=assess(data)
            else: raise Issue("接口不存在",404)
            return self.obj(output)
        except Issue as e: return self.obj({"error":str(e)},e.status)
        except (TypeError,ValueError,ArithmeticError,UnicodeError): return self.obj({"error":"数据格式异常；未保存凭证。"},400)

def serve():
    server=ThreadingHTTPServer(("127.0.0.1",PORT),Handler)
    print(f"本地选品工作台已启动：http://{HOST}",flush=True)
    if "--open" in sys.argv:
        import subprocess
        subprocess.Popen(["/usr/bin/open","http://"+HOST])
    server.serve_forever()
if __name__=="__main__": serve()
