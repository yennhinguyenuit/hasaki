"""Offline single-path origin tests. No tunnel, external service or Frappe writes."""
import http.client,threading,unittest
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import parse_qs,urlsplit,urlencode
from messenger_gateway import make_server,PUBLIC_PATH,UPSTREAM_PATH

class Origin(BaseHTTPRequestHandler):
    calls=[]
    def log_message(self,*args):pass
    def do_GET(self):
        Origin.calls.append((self.path,dict(self.headers),None))
        body=parse_qs(urlsplit(self.path).query)["hub.challenge"][0].encode()
        self.send_response(200);self.send_header("Content-Type","text/plain");self.end_headers();self.wfile.write(body)
    def do_POST(self):
        body=self.rfile.read(int(self.headers.get("Content-Length",0)))
        Origin.calls.append((self.path,dict(self.headers),body))
        self.send_response(200);self.send_header("Content-Type","application/json");self.end_headers();self.wfile.write(b'{"message":{"accepted":1}}')

class GatewayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.origin=ThreadingHTTPServer(("127.0.0.1",0),Origin)
        cls.gateway=make_server(0,cls.origin.server_port)
        for server in (cls.origin,cls.gateway):threading.Thread(target=server.serve_forever,daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        for server in (cls.gateway,cls.origin):server.shutdown();server.server_close()
    def setUp(self):Origin.calls=[]
    def request(self,path,method="GET",body=None,headers=None):
        c=http.client.HTTPConnection("127.0.0.1",self.gateway.server_port,timeout=5)
        c.request(method,path,body=body,headers=headers or {});r=c.getresponse();out=(r.status,r.read(),dict(r.headers));c.close();return out
    def verification(self,extra=""):
        return PUBLIC_PATH+"?"+urlencode({"hub.mode":"subscribe","hub.verify_token":"synthetic-verify-token","hub.challenge":"0000123+text"})+extra
    def test_exact_challenge_and_fixed_host(self):
        status,body,headers=self.request(self.verification(),headers={"Host":"attacker.invalid","X-Frappe-Site-Name":"other","Authorization":"synthetic","Cookie":"sid=synthetic"})
        self.assertEqual(status,200);self.assertEqual(body,b"0000123+text")
        path,h,_=Origin.calls[0]
        self.assertTrue(path.startswith(UPSTREAM_PATH));self.assertNotIn("verify_token",path)
        self.assertEqual(h["Host"],"crm.localhost");self.assertEqual(h["X-Frappe-Site-Name"],"crm.localhost")
        self.assertNotIn("Authorization",h);self.assertNotIn("Cookie",h)
        self.assertEqual(h["X-Hasaki-Verify-Token"],"synthetic-verify-token")
    def test_meta_auxiliary_query_fields_are_not_forwarded(self):
        status,body,_=self.request(self.verification("&aux_one=synthetic&aux_two=synthetic&aux_three=synthetic"))
        self.assertEqual(status,200);self.assertEqual(body,b"0000123+text")
        path,headers,_=Origin.calls[0]
        self.assertNotIn("aux_",path)
        self.assertEqual(set(parse_qs(urlsplit(path).query)),{"hub.mode","hub.challenge"})
        self.assertEqual(headers["Host"],"crm.localhost")

    def test_duplicate_verify_token_and_mode_still_rejected(self):
        for key in ("hub.verify_token","hub.mode"):
            self.assertEqual(self.request(self.verification("&"+key+"=synthetic"))[0],400)
        self.assertFalse(Origin.calls)

    def test_blocks_crm_settings_assets_database_paths(self):
        for path in ("/","/crm","/app","/api/resource/User","/api/method/frappe.auth.get_logged_user","/hasaki-messenger-settings","/assets/frappe","/private/site_config.json","/webhooks/zalo","//webhooks/messenger","/webhooks/messenger/","/webhooks%2Fmessenger"):
            self.assertEqual(self.request(path)[0],404,path)
        self.assertFalse(Origin.calls)
    def test_query_method_override_and_duplicates_blocked(self):
        for extra in ("&cmd=frappe.auth.get_logged_user","&hub.challenge=other"):
            self.assertEqual(self.request(self.verification(extra))[0],400)
        self.assertFalse(Origin.calls)
    def test_post_raw_bytes_and_signature_preserved(self):
        raw=b'{ "object": "page", "entry": [] }'
        sig="sha256="+"a"*64
        status,body,_=self.request(PUBLIC_PATH,"POST",raw,{"Content-Type":"application/json","X-Hub-Signature-256":sig})
        self.assertEqual(status,200);self.assertEqual(body,b"EVENT_RECEIVED")
        self.assertEqual(Origin.calls[0][2],raw);self.assertEqual(Origin.calls[0][1]["X-Hub-Signature-256"],sig)
    def test_unsigned_post_rejected_without_forwarding(self):
        self.assertEqual(self.request(PUBLIC_PATH,"POST",b"{}",{"Content-Type":"application/json"})[0],403)
        self.assertFalse(Origin.calls)
    def test_other_methods_and_query_blocked(self):
        for method in ("PUT","PATCH","DELETE","OPTIONS"):
            self.assertEqual(self.request(PUBLIC_PATH,method)[0],405)
        self.assertEqual(self.request(PUBLIC_PATH+"?cmd=other","POST",b"{}",{"Content-Type":"application/json"})[0],400)
        self.assertFalse(Origin.calls)
    def test_loopback_only(self):self.assertEqual(self.gateway.server_address[0],"127.0.0.1")

if __name__=="__main__":unittest.main(verbosity=2)
