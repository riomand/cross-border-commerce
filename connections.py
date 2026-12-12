"""Bounded network reachability probes. Never use browser cookies or credentials."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Lock
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import HTTPError, URLError
from providers import NoRedirect

probe_lock = Lock()

CHANNELS = (
    ("meli", "美客多", "https://api.mercadolibre.com/sites/MLC/search?q=organizador%20de%20cables&limit=1"),
    ("ali", "1688", "https://gw.open.1688.com/openapi/"),
)
def probe(channel):
    key, name, url = channel
    result = {"key":key,"name":name,"http":None}
    try:
        req = Request(url, headers={"User-Agent":"NidoLindo-Workbench/0.4","Accept":"application/json"})
        with build_opener(ProxyHandler({}),NoRedirect()).open(req, timeout=5) as res:
            result.update(http=res.status, network="reachable")
    except HTTPError as e:
        result.update(http=e.code, network="reachable")
        e.close()
    except (OSError, URLError, ValueError):
        result["network"]="unreachable"
    return result

def check(state):
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(probe, CHANNELS))
    data=state.get("data") or {}
    issues=state.get("issues") or {}
    for row,key,count in zip(rows,("美客多","1688"),("scanned","sources")):
        value=data.get(count)
        if not state.get("running") and state.get("last_at") and key not in issues and type(value) is int and value>0 and data.get("mode") in ("live","market","partial"):
            row.update(data="verified",count=value,data_at=state["last_at"])
        else:
            row["data"]="unverified"
    rows.append({"key":"partner","name":"南鲸信息网","network":"unknown_host","data":"import_only"})
    return {"sources":rows,"checked_at":datetime.now().astimezone().isoformat(timespec="seconds")}
