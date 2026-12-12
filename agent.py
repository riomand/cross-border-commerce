import concurrent.futures as cf
import datetime as dt
from http.server import ThreadingHTTPServer
import json, os, secrets, statistics, sys, threading, time
from pathlib import Path
import engine, providers as p
from local_review import model_note
import connections

PORT=int(os.getenv("MELI_AGENT_PORT","8766"))
p.HOST=f"127.0.0.1:{PORT}"
ROOT=Path(__file__).resolve().parent
p.ROOT=ROOT
lock=threading.Lock()
run_epoch=0
session={}
state={"running":False,"last_at":None,"next_at":None,"data":None,"issues":{},"auto":False}
INTERVAL=4*3600
def iso(t):
    return dt.datetime.fromtimestamp(t).astimezone().isoformat(timespec="seconds")
def policy(value):
    if value not in engine.POLICIES: raise p.Issue("请选择有效策略")
    return value
def cooked(m,s,spec,mode):
    return {"rows":engine.shortlist(m,s,spec,mode),"policy":engine.POLICIES[spec],
            "strategy":spec,"mode":mode,"scanned":len(m),"sources":len(s),"as_of":iso(time.time()),"fx":{"clp_per_cny":engine.FX_CLP_PER_CNY,"kind":"screening_assumption"}}
def spot(market_token,key,secret,token):
    market={}; suppliers={}; failures={}
    with cf.ThreadPoolExecutor(max_workers=2) as pool:
        for name,es,zh in engine.SEARCH:
            jobs={"美客多":pool.submit(p.market,es,market_token),
                  "1688":pool.submit(p.supply,zh,key,secret,token)}
            stop=False
            for label,job in jobs.items():
                try: data=job.result()
                except p.Issue as e:
                    failures[label]=str(e)
                    if e.status in (401,403,429):stop=True
                    continue
                except Exception:
                    failures[label]="接口暂时不可用。";continue
                target=market if label=="美客多" else suppliers
                for x in data:
                    target[x["id"]]=x
            if stop: break
    return list(market.values()),list(suppliers.values()),failures
def market_only(token):
    market={}
    for _,es,_ in engine.SEARCH:
        for row in p.market(es,token):
            market[row["id"]]=row
    return list(market.values())

def worker_market(cfg,epoch):
    issues={}; result=None; ok=False
    try:
        m=market_only(cfg["mt"])
        result=cooked(m,[],cfg["strategy"],"market")
        vals=[x["price"] for x in m]
        result["price_band"]={"low":min(vals),"median":statistics.median(vals),"high":max(vals)} if vals else None
        ok=True
    except p.Issue as e:
        issues={"美客多":str(e)}
    except Exception:
        issues={"美客多":"行情读取未完成，请稍后重试。"}
    soon=bool(ok and cfg["auto"])
    with lock:
        if epoch!=run_epoch: return
        state.update(running=False,last_at=iso(time.time()),issues=issues,data=result,
                     auto=soon,verified=ok,scan_scope="market",
                     next_at=iso(time.time()+INTERVAL) if soon else None)
        session["due"]=time.time()+INTERVAL if soon else None

def worker(cfg,epoch):
    if cfg.get("scan_scope")=="market":
        return worker_market(cfg,epoch)
    try:
        m,s,issues=spot(cfg["mt"],cfg["key"],cfg["secret"],cfg["token"])
        both_ok=not issues and bool(m) and bool(s)
        if not both_ok and not issues: issues={"数据":"两端查询已完成，但至少一端无可用记录。"}
        result=cooked(m,s,cfg["strategy"],"live" if both_ok else "partial")
    except Exception:
        issues={"数据":"分析没有完成，请稍后重试。"}
        result=None; both_ok=False
    with lock:
        if epoch!=run_epoch: return
        state.update(running=False,last_at=iso(time.time()),issues=issues,data=result,
                     auto=bool(cfg["auto"] and both_ok),verified=both_ok,
                     next_at=iso(time.time()+INTERVAL) if cfg["auto"] and both_ok else None)
        session["due"]=time.time()+INTERVAL if cfg["auto"] and both_ok else None
def queue_locked(cfg):
    global run_epoch
    run_epoch+=1
    state.update(running=True,issues={},auto=cfg["auto"],verified=False,next_at=None,scan_scope=cfg.get("scan_scope","dual"))
    session.update(credentials=cfg,due=None)
    threading.Thread(target=worker,args=(cfg,run_epoch),daemon=True).start()
def timer():
    while True:
        with lock:
            if session.get("due") and session["due"]<=time.time() and not state["running"]:
                queue_locked(session["credentials"])
        time.sleep(15)
class Handler(p.Handler):
    def do_GET(self):
        if not self.host_ok(): return self.obj({"error":"仅允许本机地址"},403)
        files={"/":("index.html","text/html; charset=utf-8"),"/ui.css":("ui.css","text/css"),"/ui.js":("ui.js","text/javascript"),"/loop.js":("loop.js","text/javascript"),"/connection-status.js":("connection-status.js","text/javascript"),"/customer.html":("智利选品台-客户展示版.html","text/html; charset=utf-8")}
        if self.path in files:
            name,mime=files[self.path];data=(ROOT/name).read_bytes()
            if name=="index.html": data=data.replace(b"__PROOF__",p.PROOF.encode())
            if name=="智利选品台-客户展示版.html":
                self.send_response(200)
                self.send_header("Content-Type",mime)
                self.send_header("X-Content-Type-Options","nosniff")
                self.send_header("Referrer-Policy","no-referrer")
                self.send_header("X-Frame-Options","DENY")
                self.send_header("Cache-Control","no-store")
                self.end_headers(); self.wfile.write(data); return
            return self.emit(200,data,mime)
        if self.path=="/api/health": return self.obj({"app":"meli-agent-04"})
        if self.path=="/api/state":
            with lock: snapshot=state.copy()
            return self.obj(snapshot)
        return self.obj({"error":"未知页面"},404)
    def do_POST(self):
        global run_epoch
        if not self.host_ok() or self.headers.get("Origin")!="http://"+p.HOST or not secrets.compare_digest(self.headers.get("X-Local-Proof",""),p.PROOF):
            return self.obj({"error":"禁止跨站"},403)
        if self.headers.get_content_type()!="application/json": return self.obj({"error":"需要 JSON"},415)
        try:
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<24000: raise p.Issue("请求无效")
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict): raise p.Issue("请求无效")
            if self.path=="/api/preview":
                kind=data.get("kind")
                if kind not in ("public","demo"): raise p.Issue("无效数据模式")
                m,s=engine.public_board() if kind=="public" else engine.demo()
                return self.obj(cooked(m,s,policy(data.get("strategy")),kind))
            if self.path=="/api/connections/check":
                if not connections.probe_lock.acquire(blocking=False): raise p.Issue("已有连接检查在运行，请稍等。",409)
                try:
                    with lock: current=state.copy()
                    return self.obj(connections.check(current))
                finally:
                    connections.probe_lock.release()
            if self.path=="/api/fit-review":
                ident=p.val(data,"id",64); kind=data.get("mode")
                if kind in ("public","demo"):
                    m,s=engine.public_board() if kind=="public" else engine.demo()
                    rows=cooked(m,s,policy(data.get("strategy")),kind)["rows"]
                else:
                    with lock:
                        saved=state.get("data")
                        rows=(saved or {}).get("rows",[])
                row=next((r for r in rows if r.get("id")==ident),None)
                if not row or row.get("state")=="排除":
                    raise p.Issue("当前商品没有可复核的候选证据。",404)
                return self.obj({"note":model_note(row)})
            if self.path=="/api/scan":
                spec=policy(data.get("strategy"))
                with lock:
                    if state["running"]: raise p.Issue("正在扫描，请稍等",409)
                    old=session.get("credentials") or {}
                    cfg={k:(p.val(data,k,4096) or old.get(k,"")) for k in ("mt","key","secret","token")}
                    scope=data.get("scan_scope","dual")
                    if scope not in ("market","dual"): raise p.Issue("无效分析模式")
                    if not cfg["mt"] or (scope=="dual" and not all(cfg.values())):
                        raise p.Issue("请先填写本模式所需的只读凭证。",401)
                    cfg.update(strategy=spec,auto=data.get("auto") is True,scan_scope=scope)
                    queue_locked(cfg)
                return self.obj({"running":True},202)
            if self.path=="/api/disconnect":
                with lock:
                    run_epoch+=1;session.clear()
                    state.update(running=False,auto=False,next_at=None,data=None,issues={},verified=False,last_at=None)
                return self.obj({"connected":False,"pending_note":"已经发出的少量请求可能完成，不再显示或继续刷新。"})
            return self.obj({"error":"接口不存在"},404)
        except p.Issue as e: return self.obj({"error":str(e)},e.status)
        except (ValueError,TypeError,UnicodeError):return self.obj({"error":"无效请求"},400)
def main():
    with ThreadingHTTPServer(("127.0.0.1",PORT),Handler) as server:
        print("美客多选品智能体 http://"+p.HOST,flush=True)
        threading.Thread(target=timer,daemon=True).start()
        if "--open" in sys.argv:
            import subprocess;subprocess.Popen(["/usr/bin/open","http://"+p.HOST])
        server.serve_forever()
if __name__=="__main__":main()
