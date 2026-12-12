from unittest import TestCase
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError, URLError
import connections
from io import BytesIO

class Channels(TestCase):
    def test_fixed_unauthenticated_403_not_verified(self):
        err=HTTPError(connections.CHANNELS[0][2],403,"",{},BytesIO())
        with patch("connections.build_opener") as opener:
            opener.return_value.open.side_effect=err
            self.assertEqual(connections.probe(connections.CHANNELS[0]),
              {"key":"meli","name":"美客多","http":403,"network":"reachable"})
            req=opener.return_value.open.call_args.args[0]
            self.assertEqual(req.get_method(),"GET")
            self.assertIsNone(req.get_header("Authorization"))
            self.assertIsNone(req.get_header("Cookie"))
    def test_no_fallback_or_wrong_vendor(self):
        with patch("connections.probe",side_effect=lambda c:{"key":c[0],"name":c[1],"network":"reachable","http":200}) as probe:
            result=connections.check({"data":{"mode":"market","scanned":3,"sources":0},"last_at":"t"})
            self.assertEqual(probe.call_count,2)
            self.assertEqual([r["data"] for r in result["sources"]],["verified","unverified","import_only"])
    def test_no_claim_for_current_running_or_empty(self):
        with patch("connections.probe",side_effect=lambda c:{"key":c[0],"name":c[1],"network":"reachable","http":200}):
            for state in (
                {"running":True,"data":{"mode":"live","scanned":3,"sources":2},"last_at":"t"},
                {"data":{"mode":"market","scanned":0,"sources":0},"last_at":"t"},
                {"data":{"mode":"demo","scanned":3,"sources":2},"last_at":"t"},
                {"data":{"mode":"partial","scanned":3,"sources":2},"last_at":"t","issues":{"美客多":"test","1688":"test"}},
            ):
                self.assertEqual([r["data"] for r in connections.check(state)["sources"]],["unverified","unverified","import_only"])
    def test_network_exception_no_uncaught_error(self):
        with patch("connections.build_opener") as opener:
            opener.return_value.open.side_effect=URLError("test")
            self.assertEqual(connections.probe(connections.CHANNELS[1])["network"],"unreachable")
