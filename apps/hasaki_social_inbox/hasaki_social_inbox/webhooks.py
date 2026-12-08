import json
import hmac
import time
import hashlib
import logging
import re
from functools import wraps
from datetime import datetime, timezone
import frappe
from frappe.utils import cint
from hasaki_social_inbox.adapters import verify_meta, config
from hasaki_social_inbox.services import ingest, inbound_transaction

def transactional(channel):
    def decorate(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            with inbound_transaction(channel):
                return fn(*args, **kwargs)
        return wrapped
    return decorate

def reject():
    frappe.throw("Webhook authentication failed", frappe.AuthenticationError)

def raw_body():
    raw = frappe.request.get_data(cache=True)
    if len(raw) > 262144:
        frappe.throw("Webhook body too large")
    return raw

def timestamp(ms):
    # Store provider UTC instant converted to the site's timezone by Frappe.
    from frappe.utils import convert_utc_to_system_timezone
    try:
        return convert_utc_to_system_timezone(datetime.fromtimestamp(int(ms) / 1000, timezone.utc).replace(tzinfo=None)).replace(tzinfo=None)
    except (ValueError, TypeError, OverflowError):
        frappe.throw("Invalid provider timestamp")


def trace_verification(cfg,args,token_match,response,started):
    if not cint(cfg.get("verify_diagnostics_enabled")):return
    # Deliberately no values, query, headers, IP, auth or token fingerprint.
    body=response.get_data()
    trace=frappe.get_request_header("X-Hasaki-Request-ID") or "direct"
    if len(trace)>64 or not all(c.isalnum() or c in "-_" for c in trace):trace="untrusted"
    record={"trace_id":trace,"token_match":bool(token_match),"mode_subscribe":args.get("hub.mode")=="subscribe",
        "challenge_present":args.get("hub.challenge") is not None,
        "parameter_counts":{k:len(args.getlist(k)) for k in ("hub.mode","hub.verify_token","hub.challenge")},
        "token_header_present":bool(frappe.get_request_header("X-Hasaki-Verify-Token")),
        "site_matches":frappe.local.site=="crm.localhost","status":response.status_code,
        "content_type":response.content_type,"body_bytes":len(body),
        "challenge_body_exact":response.status_code==200 and body==(args.get("hub.challenge") or "").encode(),
        "body_sha256":hashlib.sha256(body).hexdigest(),"elapsed_ms":round((time.monotonic()-started)*1000,2)}
    logger=frappe.logger("hasaki_messenger_verify");logger.setLevel(logging.INFO)
    logger.info(json.dumps(record,separators=(",",":")))


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
def messenger():
    from werkzeug.wrappers import Response
    if frappe.request.method == "GET":
        started=time.monotonic()
        cfg=config("Facebook")
        args=frappe.request.args
        # The local gateway transports the token in a header so the Frappe
        # development access log cannot record the secret query string.
        token=args.get("hub.verify_token")
        if token is None:token=frappe.get_request_header("X-Hasaki-Verify-Token")
        mode=args.get("hub.mode");challenge=args.get("hub.challenge")
        valid=bool(cint(cfg.get("enabled")) and cfg.get("verify_token") and token is not None and
            mode=="subscribe" and challenge is not None and
            all(len(args.getlist(k))<=1 for k in ("hub.mode","hub.verify_token","hub.challenge")))
        token_match=bool(token is not None and cfg.get("verify_token") and hmac.compare_digest(token.encode("utf-8"),str(cfg["verify_token"]).encode("utf-8")))
        valid=valid and token_match
        response=Response(challenge if valid else "Forbidden",status=200 if valid else 403,mimetype="text/plain")
        response.headers["Cache-Control"]="no-store, private"
        response.headers["X-Content-Type-Options"]="nosniff"
        trace_verification(cfg,args,token_match,response,started)
        return response
    # No Frappe exception snapshots: signed bodies can contain customer data.
    started=time.monotonic();counts={};signature_ok=None
    cfg=config("Facebook")
    def respond(body,status=200):
        if cint(cfg.get('webhook_diagnostics_enabled')):
            trace=frappe.get_request_header('X-Hasaki-Request-ID') or 'direct'
            if not re.fullmatch(r'[A-Za-z0-9_-]{1,64}',trace):trace='untrusted'
            record={'trace_id':trace,'status':status,'signature_valid':signature_ok,'elapsed_ms':round((time.monotonic()-started)*1000,2),'counts':counts,'site_matches':frappe.local.site=='crm.localhost'}
            logger=frappe.logger('hasaki_messenger_inbound');logger.setLevel(logging.INFO);logger.info(json.dumps(record,separators=(',',':')))
        response=Response(body,status=status,mimetype='text/plain');response.headers['Cache-Control']='no-store, private';return response
    if not cint(cfg.get("enabled")) or not cfg.get("account_id") or not cfg.get("app_secret"):
        return respond("Provider not configured",503)
    raw=frappe.request.get_data(cache=True)
    if len(raw)>262144:return respond("Body too large",413)
    signature_ok=verify_meta(raw,frappe.get_request_header("X-Hub-Signature-256"),cfg["app_secret"])
    if not signature_ok:return respond("Forbidden",403)
    from hasaki_social_inbox.messenger_events import process, InvalidEvent
    try:
        data=json.loads(raw)
        with inbound_transaction("Facebook"):
            result=process(data,str(cfg["account_id"]))
            counts={"entries":len(data["entry"]),"accepted":result["accepted"],"body_bytes":len(raw)}
    except (ValueError, UnicodeError, InvalidEvent):
        return respond("Invalid envelope",400)
    except Exception:
        # Unexpected infrastructure errors must retry; do not acknowledge a loss.
        frappe.logger("hasaki_social_inbox").error("Messenger processing unavailable")
        return respond("Temporarily unavailable",503)
    return respond("EVENT_RECEIVED")

@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
def zalo():
    # Do not parse, authenticate, retain or process a retired provider payload.
    from werkzeug.wrappers import Response
    response=Response("Endpoint removed",status=410,mimetype="text/plain")
    response.headers['Cache-Control']='no-store, private'
    return response
