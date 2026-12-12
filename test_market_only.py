import unittest
from unittest.mock import patch
import agent as a
import engine as e
import providers as p

class MarketOnly(unittest.TestCase):
    def run_market(self, response):
        cfg=dict(mt="FAKE",strategy="steady",scan_scope="market",auto=False)
        saved=a.state.copy()
        try:
            with patch("providers.market",side_effect=response) as market, patch("providers.supply") as supply:
                a.worker(cfg,a.run_epoch)
                supply.assert_not_called()
                return a.state.copy(),market.call_count
        finally:
            a.state.clear()
            a.state.update(saved)
    def test_deduped_market_and_prices_no_profit(self):
        sample=e.public()[0]
        r,calls=self.run_market([sample,sample])
        self.assertTrue(r["verified"])
        self.assertEqual(calls,2)
        data=r["data"]
        self.assertEqual(data["scanned"],len(sample))
        self.assertEqual(data["price_band"]["median"],7720)
        self.assertEqual(data["mode"],"market")
        self.assertTrue(all(x["economy"] is None for x in data["rows"]))
    def test_403_stops_without_demo(self):
        r,calls=self.run_market(p.Issue("denied",403))
        self.assertFalse(r["verified"])
        self.assertEqual(calls,1)
        self.assertIsNone(r["data"])
        self.assertFalse(r["auto"])
    def test_empty_is_no_claim(self):
        r,_=self.run_market([[],[]])
        self.assertTrue(r["verified"])
        self.assertIsNone(r["data"]["price_band"])
