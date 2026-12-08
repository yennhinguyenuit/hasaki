"""Text-only provider transports. Secrets only from private site config."""
import hashlib
import hmac
import re
import requests
import frappe
from frappe.utils import cint

def config(channel):
    from hasaki_social_inbox.services import check_channel
    check_channel(channel)
    name = "hasaki_messenger"
    legacy=frappe.conf.get(name)
    if legacy:
        return legacy
    if channel == "Facebook":
        from hasaki_social_inbox.messenger_settings import private_config
        return private_config()
    return {}

def configured(channel, sending=False, account=None):
    if sending:
        from hasaki_social_inbox.social_roles import require_chat
        require_chat()
    cfg = config(channel)
    required = ("account_id", "app_secret")
    if not cint(cfg.get("enabled")) or not all(cfg.get(k) for k in required):
        frappe.throw("Provider is not configured", frappe.PermissionError)
    if account is not None and str(cfg["account_id"]) != account:
        frappe.throw("Provider account mismatch", frappe.PermissionError)
    if sending:
        if not cint(cfg.get("allow_live_send")) or not cfg.get("access_token"):
            frappe.throw("Live sending is disabled", frappe.PermissionError)
        if channel == "Facebook" and not re.fullmatch(r"v[0-9]+\.[0-9]+", str(cfg.get("graph_version", ""))):
            frappe.throw("Configure a supported Meta Graph API version")
        from hasaki_social_inbox.provider_health import sending_error
        issue=sending_error(cfg)
        if issue:frappe.throw(issue['message'],frappe.PermissionError)
    return cfg

def ready(channel):
    cfg = config(channel)
    from hasaki_social_inbox.provider_health import failure
    return bool(cint(cfg.get("enabled")) and cint(cfg.get("allow_live_send")) and cfg.get("access_token") and not failure(cfg))


def verify_meta(raw, signature, secret):
    from .messenger import verify
    return verify(raw, signature, secret)

def deliver(channel, recipient, content, metadata=None):
    cfg=configured(channel, sending=True)
    from . import messenger
    try:
        return messenger.send(cfg, recipient, content, metadata=metadata)
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        return {"status":"Pending", "error":"delivery_unknown"}
