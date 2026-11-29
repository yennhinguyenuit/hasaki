"""Only /webhooks/messenger is forwarded. Never aim cloudflared at CRM:8000."""
import argparse
import http.client
import re
import json,os,threading,time,uuid
from datetime import datetime,timezone
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs, urlencode

PUBLIC_PATH="/webhooks/messenger"
UPSTREAM_PATH="/api/method/hasaki_social_inbox.webhooks.messenger"
MAX_BODY=262144

class Gateway(BaseHTTPRequestHandler):
    protocol_version="HTTP/1.1"
    server_version="HasakiMessengerGateway"
    sys_version=""

    def log_message(self,*args):
        # Never log request URLs: Meta verification uses a secret query parameter.
        pass

    def setup(self):
        super().setup();self.connection.settimeout(15)

    def diagnostics_enabled(self):
        path=getattr(self.server,"audit_path",None)
        if not path:return False
        try:return json.loads(path.with_name("gateway-diagnostics.json").read_text(encoding="utf-8-sig")).get("enabled") is True
        except (OSError,ValueError,TypeError,AttributeError):return False

    def audit(self,status):
        path=getattr(self.server,"audit_path",None)
        if not path:return
        # No raw URL, query, token, signature, IP, cookies or payload.
        value={"at":datetime.now(timezone.utc).isoformat(),
            "trace_id":getattr(self,"trace_id",None),"protocol":self.request_version,
            "elapsed_ms":round((time.monotonic()-getattr(self,"request_started",time.monotonic()))*1000,2),
            "query_shape_diagnostic":getattr(self,"query_shape_diagnostic",None) if self.diagnostics_enabled() else None,"method":self.command,
            "route":"messenger" if urlsplit(self.path).path==PUBLIC_PATH else "blocked",
            "status":status,"stage":getattr(self,"audit_stage","route"),
            "upstream_status":getattr(self,"upstream_status",None),
            "agent_class":"meta" if "facebook" in self.headers.get("User-Agent","").lower() else "other"}
        try:
            with self.server.audit_lock:
                if path.exists() and path.stat().st_size>1048576:os.replace(path,path.with_suffix(".jsonl.1"))
                with path.open("a",encoding="utf-8") as stream:stream.write(json.dumps(value)+"\n")
        except OSError:pass

    def reply(self,status,body,content_type="text/plain; charset=utf-8"):
        self.audit(status)
        if isinstance(body,str):body=body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type",content_type)
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store, private")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Connection","close")
        self.end_headers();self.close_connection=True
        if self.command!="HEAD":self.wfile.write(body)

    def handle_webhook(self):
        self.request_started=time.monotonic();self.trace_id=uuid.uuid4().hex
        target=self.requestline.split()[1]
        if target.startswith("//"):return self.reply(404,"Not found")
        if len(self.path)>8192 or not self.path.startswith("/"):
            return self.reply(400,"Invalid request")
        parsed=urlsplit(self.path)
        if parsed.path!=PUBLIC_PATH or parsed.fragment:
            return self.reply(404,"Not found")
        if self.command not in ("GET","POST"):
            return self.reply(405,"Method not allowed")
        if self.headers.get("Transfer-Encoding") or self.headers.get("Content-Encoding") not in (None,"identity"):
            return self.reply(400,"Unsupported encoding")
        lengths=self.headers.get_all("Content-Length") or []
        if len(lengths)>1:return self.reply(400,"Invalid content length")
        try:length=int(lengths[0]) if lengths else 0
        except ValueError:return self.reply(400,"Invalid content length")
        if length<0 or length>MAX_BODY:return self.reply(413,"Body too large")
        # No caller Cookie, Authorization, forwarding or site headers survive.
        headers={"Host":self.server.site,"X-Frappe-Site-Name":self.server.site,
            "X-Forwarded-Proto":"https","Connection":"close","X-Hasaki-Request-ID":self.trace_id}
        query="";body=None;challenge=None
        self.audit_stage="query_shape" if self.command=="GET" else "post_shape"
        if self.command=="GET":
            if length:return self.reply(400,"GET body is not allowed")
            try:
                diagnostic=parse_qs(parsed.query,keep_blank_values=True,strict_parsing=False,max_num_fields=32)
                expected=("hub.mode","hub.verify_token","hub.challenge")
                self.query_shape_diagnostic={"query_present":bool(parsed.query),"field_count":sum(len(x) for x in diagnostic.values()),
                    "expected_counts":{key:len(diagnostic.get(key,[])) for key in expected},
                    "unknown_key_count":len(set(diagnostic)-set(expected)),
                    "trailing_ampersand":parsed.query.endswith("&"),"html_ampersand": "&amp;" in parsed.query}
            except (ValueError,UnicodeError):
                self.query_shape_diagnostic={"query_present":bool(parsed.query),"parseable":False}
            try:args=parse_qs(parsed.query,keep_blank_values=True,strict_parsing=True,errors="strict",max_num_fields=322)
            except (ValueError,UnicodeError):return self.reply(400,"Invalid query")
            allowed={"hub.mode","hub.verify_token","hub.challenge"}
            # Meta also sends auxiliary query fields. Never forward any of them;
            # upstream route, Host, site and auth transport remain fixed here.
            if not allowed.issubset(args) or "cmd" in args or any(len(args[k])!=1 for k in allowed):
                return self.reply(400,"Invalid verification query")
            mode=args["hub.mode"][0];challenge=args["hub.challenge"][0]
            if mode!="subscribe" or not args["hub.verify_token"][0] or not challenge:
                return self.reply(403,"Forbidden")
            # Do not forward the token in a URL that Werkzeug access logging stores.
            token=args["hub.verify_token"][0]
            if not token.isascii() or len(token)>512 or any(c.isspace() for c in token):return self.reply(403,"Forbidden")
            headers["X-Hasaki-Verify-Token"]=token
            query="?"+urlencode({"hub.mode":mode,"hub.challenge":challenge})
        else:
            if parsed.query:return self.reply(400,"POST query is not allowed")
            if not self.headers.get("Content-Type","").lower().startswith("application/json"):
                return self.reply(415,"JSON required")
            signature=self.headers.get("X-Hub-Signature-256","")
            if not re.fullmatch(r"sha256=[0-9a-f]{64}",signature):return self.reply(403,"Forbidden")
            body=self.rfile.read(length)
            if len(body)!=length:return self.reply(400,"Incomplete body")
            headers.update({"Content-Type":"application/json","Content-Length":str(length),"X-Hub-Signature-256":signature})
        self.audit_stage="upstream"
        conn=http.client.HTTPConnection("127.0.0.1",self.server.upstream_port,timeout=15)
        try:
            conn.request(self.command,UPSTREAM_PATH+query,body=body,headers=headers)
            response=conn.getresponse();self.upstream_status=response.status;result=response.read(MAX_BODY+1)
            if len(result)>MAX_BODY:return self.reply(502,"Upstream response too large")
            if response.status!=200:
                return self.reply(403 if response.status in (400,401,403,404) else 502,"Webhook rejected")
            if self.command=="GET":
                if not response.getheader("Content-Type","").startswith("text/plain") or result!=challenge.encode("utf-8"):
                    return self.reply(502,"Invalid verification response")
                return self.reply(200,result)
            return self.reply(200,"EVENT_RECEIVED")
        except (OSError,http.client.HTTPException,TimeoutError):
            return self.reply(502,"Upstream unavailable")
        finally:conn.close()

    do_GET=handle_webhook
    do_POST=handle_webhook
    do_HEAD=handle_webhook
    do_OPTIONS=handle_webhook
    do_PUT=handle_webhook
    do_PATCH=handle_webhook
    do_DELETE=handle_webhook

def make_server(port=8787,upstream_port=8000,site="crm.localhost",audit_path=None):
    server=ThreadingHTTPServer(("127.0.0.1",port),Gateway)
    server.upstream_port=upstream_port;server.site=site
    server.audit_path=Path(audit_path) if audit_path else None
    if server.audit_path:server.audit_path.parent.mkdir(parents=True,exist_ok=True)
    server.audit_lock=threading.Lock()
    server.daemon_threads=True
    return server

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8787)
    parser.add_argument("--upstream-port",type=int,default=8000)
    parser.add_argument("--site",default="crm.localhost")
    parser.add_argument("--audit-log")
    args=parser.parse_args()
    server=make_server(args.port,args.upstream_port,args.site,args.audit_log)
    print("Messenger gateway ready on loopback; Internet tunnel is NOT started",flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
