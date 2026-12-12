import json,threading,time,unittest
from unittest.mock import patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
import agent as a
import engine as e
import providers as p

class Engine(unittest.TestCase):
    def test_public_gates(self):
        m,s=e.public();x=e.shortlist(m,s,"steady","public")
        self.assertEqual([r["state"] for r in x].count("排除"),3)
        self.assertEqual(sum(len(r["offers"]) for r in x),3)
        self.assertTrue(all(r["economy"] is None for r in x))
    def test_strategies_change_output(self):
        m,s=e.public();x=e.shortlist(m,s,"bundle","public")
        self.assertEqual([r["state"] for r in x].count("排除"),4)
    def test_material_and_quantity_rejection(self):
        m,_=e.demo()
        for t in ("12 件尼龙束线带","20 件硅胶束线带","硅胶自粘固定夹"):
            self.assertIsNone(e.match(m[0],{"title":t}))
        self.assertEqual(e.match(m[0],{"title":"12 件硅胶束线带"})[0],100)
    def test_risk_precedence(self):
        m,s=e.demo(); x=e.shortlist(m,s,"steady","demo")
        self.assertEqual(next(r for r in x if r["id"]=="DEMO-3")["state"],"排除")
    def test_missing_moq_and_quote(self):
        m,s=e.demo();s[0].pop("moq")
        x=e.shortlist(m,s,"steady","demo")
        self.assertEqual(x[0]["state"],"待核");self.assertIsNone(x[0]["economy"])
    def test_margin_total(self):
        m,s=e.demo();x=e.shortlist(m,s,"steady","demo")[0];r=x["economy"]
        self.assertEqual(x["state"],"优先核价")
        self.assertAlmostEqual(x["price"]-sum(r["costs"].values()),r["net"],places=1)
        self.assertLess(r["stress"],r["net"]);self.assertLess(r["margin"],r["margin_high"])
    def test_403_limit_stops_after_one_pair(self):
        with patch("providers.market",side_effect=p.Issue("NO",403)) as m,patch("providers.supply",return_value=[]) as s:
            x=a.spot("t","k","s","t")
            self.assertEqual((m.call_count,s.call_count),(1,1))
            self.assertIn("美客多",x[2])

class Local(unittest.TestCase):
    def test_lifecycle(self):
        s=ThreadingHTTPServer(("127.0.0.1",0),a.Handler)
        host=f"127.0.0.1:{s.server_port}";base="http://"+host
        with patch("providers.HOST",host),patch("agent.spot",return_value=(*e.demo(),{})):
            t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
            try:
                def post(path,body,origin=base):
                    return urlopen(Request(base+path,data=json.dumps(body).encode(),headers={"Origin":origin,"Content-Type":"application/json","X-Local-Proof":p.PROOF}))
                with self.assertRaises(HTTPError) as err:post("/api/scan",{"strategy":"steady"})
                self.assertEqual(err.exception.code,401)
                with self.assertRaises(HTTPError) as err:post("/api/preview",{"kind":"public","strategy":"steady"},"https://bad.invalid")
                self.assertEqual(err.exception.code,403)
                with post("/api/scan",dict(strategy="steady",mt="PLACEHOLDER",key="k",secret="s",token="t",auto=True)) as r:self.assertEqual(r.status,202)
                for _ in range(30):
                    with urlopen(base+"/api/state") as r: out=r.read().decode()
                    state=json.loads(out)
                    if not state["running"]:break
                    time.sleep(.02)
                self.assertTrue(state["verified"]);self.assertTrue(state["next_at"])
                self.assertNotIn("PLACEHOLDER",out)
                with post("/api/disconnect",{}) as r: self.assertFalse(json.load(r)["connected"])
                with urlopen(base+"/api/state") as r: self.assertIsNone(json.load(r)["data"])
            finally:s.shutdown();s.server_close();t.join()
if __name__=="__main__":unittest.main()
