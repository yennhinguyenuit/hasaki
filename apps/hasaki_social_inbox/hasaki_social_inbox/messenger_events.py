"""Verified Page events only. No automatic CRM lead/order writes or media fetches.

Subscription field names differ from keys inside entry.messaging. Both Messenger
envelopes and documented Page changes[].value envelopes are normalized here.
"""
import base64
import hashlib
import hmac
import json
import re
import time
from urllib.parse import urlsplit

import frappe
from frappe.utils import cint
from hasaki_social_inbox import services as s

EVENT = "HSK Messenger Event"
WIRE = {"message": "messages", "delivery": "message_deliveries", "read": "message_reads",
        "message_edit": "message_edits", "reaction": "message_reactions",
        "postback": "messaging_postbacks", "referral": "messaging_referrals", "response_feedback": "response_feedback"}
DEFERRED = {"leadgen", "messaging_in_thread_lead_form_submit", "messaging_feedback", "postback_user_ref"}
RANK = {"Failed": 0, "Pending": 1, "Sent": 2, "Delivered": 3, "Read": 4}


class InvalidEvent(ValueError):
    pass


def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(dump(value).encode()).hexdigest()


def string(value, limit=255, empty=False):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        raise InvalidEvent()
    value = str(value)
    if (not value and not empty) or len(value) > limit or "\x00" in value:
        raise InvalidEvent()
    return value


def milliseconds(value, optional=False):
    if value is None and optional:
        return 0
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]{1,16}", str(value)):
        raise InvalidEvent()
    result = int(value)
    if not 0 <= result <= 253402300799999:
        raise InvalidEvent()
    return result


def media_url(value):
    # Retain only Meta CDN HTTPS capability URLs. Never fetch on the server and
    # never render inline; a staff member must explicitly open the external file.
    if not isinstance(value, str) or len(value) > 8192 or any(ord(c) < 33 for c in value):
        return ""
    try:
        parsed = urlsplit(value)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https" or parsed.username or parsed.password or parsed.port not in (None, 443):
            return ""
        if not any(host == x or host.endswith("." + x) for x in ("fbcdn.net", "fbsbx.com")):
            return ""
        if re.search(r"(?:access_token|appsecret_proof|verify_token)=", parsed.query, re.I):
            return ""
        return value
    except ValueError:
        return ""


def attachments(values):
    if not isinstance(values, list) or len(values) > 50:
        raise InvalidEvent()
    result = []
    for item in values:
        if not isinstance(item, dict):
            raise InvalidEvent()
        kind = item.get("type")
        kind = kind if kind in ("image", "video", "audio", "file", "sticker", "reel", "ig_reel", "post", "ig_post", "appointment_booking", "location", "fallback", "template") else "unsupported"
        payload = item.get("payload") or {}
        if not isinstance(payload, dict):
            raise InvalidEvent()
        result.append({"type": kind, "url": media_url(payload.get("url"))})
    return result


def referral_data(value):
    if not isinstance(value, dict):
        raise InvalidEvent()
    # Free-form ref/referer_uri/ad title may contain personal data. Keep only a
    # hash of ref and the enumerated source/type plus numeric campaign IDs.
    result = {k: value[k] for k, allowed in (("source", ("ADS", "SHORTLINK")), ("type", ("OPEN_THREAD",)))
              if value.get(k) in allowed}
    if isinstance(value.get("ref"), str):
        result["ref_hash"] = digest(value["ref"])
    if re.fullmatch(r"[0-9]{1,50}", str(value.get("ad_id", ""))):
        result["ad_id"] = str(value["ad_id"])
    return result


def decode_event(event, account, field=None):
    if not isinstance(event, dict):
        raise InvalidEvent()
    kind = field or "unsupported"
    if field is None:
        keys = [k for k in WIRE if k in event]
        if len(keys) > 1:
            # Referral can legitimately accompany a message or postback.
            keys = [k for k in keys if k != "referral"]
        if len(keys) == 1:
            kind = WIRE[keys[0]]
        elif len(keys) > 1:
            raise InvalidEvent()
        else:
            kind = next((x for x in DEFERRED if x in event), "unsupported")
    message = event.get("message") or {}
    if kind in ("messages", "message_echoes") and isinstance(message, dict) and message.get("is_echo") is True:
        kind = "message_echoes"
    known = kind in set(WIRE.values()) | {"message_echoes"}
    if not known:
        # Unknown/conditional events retain no values, IDs, form responses or text.
        data = {}
        if kind == "leadgen":
            if event.get("page_id") is not None and str(event["page_id"]) != account:
                raise InvalidEvent()
            for key in ("leadgen_id", "form_id", "ad_id"):
                if re.fullmatch(r"[0-9]{1,50}", str(event.get(key, ""))):
                    data[key] = str(event[key])
        return kind if kind in DEFERRED else "unsupported", "", 0, data
    sender_value = event.get("sender") or {}
    if kind == "messaging_postbacks" and not sender_value.get("id") and sender_value.get("user_ref"):
        # A Chat Plugin reference is NOT a PSID. Keep a technical fingerprint;
        # do not create a customer thread or confirm orders against this value.
        if str((event.get("recipient") or {}).get("id")) != account:
            raise InvalidEvent()
        return "postback_user_ref", "", 0, {"user_ref_hash": digest(sender_value["user_ref"])}
    sender = string(sender_value.get("id"), 140)
    recipient = string((event.get("recipient") or {}).get("id"), 140)
    if account not in (sender, recipient) or sender == recipient:
        raise InvalidEvent()
    peer = recipient if sender == account else sender
    stamp = milliseconds(event.get("timestamp"), optional=kind == "message_deliveries")
    if kind == "messaging_postbacks" and 1000000000 <= stamp < 100000000000:
        stamp *= 1000  # Meta's postback reference also documents Unix seconds.
    if kind == "message_echoes" and sender != account:
        raise InvalidEvent()
    if kind in ("messages", "message_deliveries", "message_reads", "messaging_postbacks", "messaging_referrals", "response_feedback") and recipient != account:
        raise InvalidEvent()
    data = {}
    if kind in ("messages", "message_echoes"):
        if not isinstance(message, dict) or not message:
            raise InvalidEvent()
        if not message.get("mid") and "admin_text" in message:
            # Meta handoff context is not a user message, nor proof of payment.
            return "unsupported", "", 0, {}
        data["mid"] = string(message.get("mid"))
        value = message.get("text", "")
        if not isinstance(value, str) or len(value) > 20000 or "\x00" in value:
            raise InvalidEvent()
        data["text"] = value
        data["attachments"] = attachments(message.get("attachments", []))
        if not value and not data["attachments"]:
            data["attachments"] = [{"type": "unsupported", "url": ""}]
        if kind == "message_echoes" and isinstance(message.get("metadata"), str):
            data["metadata"] = message["metadata"][:512]
        if "referral" in event:
            data["referral"] = referral_data(event["referral"])
        elif "referral" in message:
            data["referral"] = referral_data(message["referral"])
    elif kind == "message_deliveries":
        value = event.get("delivery")
        if not isinstance(value, dict):
            raise InvalidEvent()
        mids = value.get("mids", [])
        if not isinstance(mids, list) or len(mids) > 1000:
            raise InvalidEvent()
        data = {"mids": sorted(set(string(mid) for mid in mids)), "watermark": milliseconds(value.get("watermark"), True)}
        if not data["mids"] and not data["watermark"]:
            raise InvalidEvent()
        if not stamp:
            stamp = data["watermark"]
    elif kind == "message_reads":
        data = {"watermark": milliseconds((event.get("read") or {}).get("watermark"))}
    elif kind == "message_edits":
        value = event.get("message_edit") or {}
        data = {"mid": string(value.get("mid")), "text": string(value.get("text"), 20000, True),
                "version": milliseconds(value.get("num_edit")), "actor_page": sender == account}
        if not 1 <= data["version"] <= 2147483647:
            raise InvalidEvent()
    elif kind == "message_reactions":
        value = event.get("reaction") or {}
        if value.get("action") not in ("react", "unreact"):
            raise InvalidEvent()
        data = {"mid": string(value.get("mid")), "action": value["action"], "actor": "Page" if sender == account else "Customer",
                "emoji": string(value.get("emoji") or value.get("reaction") or "", 64, True)}
    elif kind == "messaging_postbacks":
        value = event.get("postback") or {}
        payload = string(value.get("payload", ""), 1000, True)
        data = {"payload_hash": digest(payload), "intent": "button"}
        order = verify_order_payload(payload, account, peer)
        if order:
            data.update(intent="order_confirmation", order=order)
        if "referral" in value:
            data["referral"] = referral_data(value["referral"])
    elif kind == "messaging_referrals":
        data = referral_data(event.get("referral"))
    elif kind == "response_feedback":
        value = event.get("response_feedback") or {}
        if value.get("feedback") not in ("Good response", "Bad response"):
            raise InvalidEvent()
        data = {"mid": string(value.get("mid")), "feedback": value["feedback"]}
    return kind, peer, stamp, data


def signing_key():
    return ("hasaki-messenger-v1:" + frappe.conf.encryption_key).encode()


def echo_metadata(message_key):
    mac = hmac.new(signing_key(), message_key.encode(), hashlib.sha256).hexdigest()
    return "HSK1:" + message_key + ":" + mac


def echo_reservation(metadata):
    if not isinstance(metadata, str) or not re.fullmatch(r"HSK1:[a-f0-9]{64}:[a-f0-9]{64}", metadata):
        return None
    candidate = metadata.split(":")[1]
    return candidate if hmac.compare_digest(metadata, echo_metadata(candidate)) else None


def verify_order_payload(payload, account, peer):
    try:
        if not payload.startswith("HSK_CONFIRM_V1."):
            return None
        _, body, mac = payload.split(".")
        expected = hmac.new(signing_key(), body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, mac):
            return None
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if data["account"] != account or data["peer"] != peer or not int(time.time()) <= data["expires"] <= int(time.time()) + 86400:
            return None
        return string(data["order"], 140)
    except (ValueError, TypeError, KeyError):
        return None


@frappe.whitelist(methods=["POST"])
def order_confirmation_payload(conversation, order):
    """Create a scoped expiring button payload, never send or mutate an order."""
    from hasaki_social_inbox.permissions import manager
    doc = s.get_conversation("Facebook", conversation)
    if not manager() or doc.platform != "Facebook" or not doc.customer:
        frappe.throw("Manager and verified Contact link required", frappe.PermissionError)
    target = frappe.get_doc("HSK Order", order)
    target.check_permission("read")
    if target.customer != doc.customer:
        frappe.throw("Order Contact mismatch", frappe.PermissionError)
    data = {"account": doc.provider_account_id, "peer": doc.external_user_id, "order": target.name, "expires": int(time.time()) + 3600}
    body = base64.urlsafe_b64encode(dump(data).encode()).decode().rstrip("=")
    mac = hmac.new(signing_key(), body.encode(), hashlib.sha256).hexdigest()
    return {"payload": "HSK_CONFIRM_V1." + body + "." + mac, "expires_in": 3600, "changes_order": False}


def conversation(account, peer, create=False):
    name = s.key("Facebook", account, peer)
    if frappe.db.exists(s.CONVERSATION, name):
        return frappe.get_doc(s.CONVERSATION, name, for_update=True)
    if not create:
        return None
    doc = frappe.get_doc({"doctype": s.CONVERSATION, "conversation_key": name,
                          "platform": "Facebook", "provider_account_id": account,
                          "external_user_id": peer, "external_conversation_id": peer, "status": "New"})
    doc.flags.name_set = True
    doc.name = name
    return s.insert_once(doc)[0]


def message_by_mid(doc, mid):
    # Scope by Page AND peer. A mid from another thread must never be altered.
    name = frappe.db.get_value(s.MESSAGE, {"conversation": doc.name, "provider_message_id": mid}, "name")
    if not name:
        # Legacy inbound rows predate provider_message_id. Outbound request IDs
        # are client supplied and are never accepted as provider message IDs.
        name = frappe.db.get_value(s.MESSAGE, {"conversation": doc.name, "external_message_id": mid, "direction": "Inbound"}, "name")
    return frappe.get_doc(s.MESSAGE, name, for_update=True) if name else None


def save(doc, values):
    if all(doc.get(k) == v for k, v in values.items()):
        return
    doc.update(values)
    s.internal(doc).save(ignore_permissions=True)


def status(message, state, stamp):
    if message.direction != "Outbound":
        return
    values = {}
    if RANK.get(state, 0) > RANK.get(message.delivery_status, 0):
        values.update(delivery_status=state, error_code=None)
    field = {"Read": "read_at_ms", "Delivered": "delivered_at_ms"}.get(state)
    if field and int(message.get(field) or 0) < stamp:
        values[field] = str(stamp)
    save(message, values)


def apply_watermarks(doc):
    for row in frappe.get_all(s.MESSAGE, filters={"conversation": doc.name, "direction": "Outbound"}, fields=["name", "provider_sent_ms"]):
        sent = int(row.provider_sent_ms or 0)
        if not sent:
            continue
        message = None
        for field, state in (("delivered_watermark", "Delivered"), ("read_watermark", "Read")):
            watermark = int(doc.get(field) or 0)
            if watermark and sent <= watermark:
                message = message or frappe.get_doc(s.MESSAGE, row.name, for_update=True)
                status(message, state, watermark)


def apply(record, data):
    kind, account, peer, stamp = record.event_type, record.provider_account_id, record.external_user_id, int(record.occurred_ms or 0)
    if kind in DEFERRED:
        return "Deferred"
    if kind in ("unsupported", "invalid"):
        return "Ignored"
    doc = conversation(account, peer, create=kind in ("messages", "message_echoes"))
    if not doc:
        return "Pending"
    if kind in ("messages", "message_echoes"):
        message = message_by_mid(doc, data["mid"])
        outbound = kind == "message_echoes"
        if not message and outbound:
            reserved = echo_reservation(data.get("metadata"))
            if reserved and frappe.db.exists(s.MESSAGE, {"name": reserved, "conversation": doc.name, "direction": "Outbound"}):
                message = frappe.get_doc(s.MESSAGE, reserved, for_update=True)
        if message and message.direction != ("Outbound" if outbound else "Inbound"):
            raise InvalidEvent()
        if not message:
            mkey = s.key("Facebook", account, "Outbound" if outbound else "Inbound", data["mid"])
            message = frappe.get_doc({"doctype": s.MESSAGE, "name": mkey, "message_key": mkey,
                "conversation": doc.name, "external_message_id": data["mid"], "provider_message_id": data["mid"],
                "direction": "Outbound" if outbound else "Inbound", "sender": account if outbound else peer,
                "message_content": data["text"] or "[Attachment]", "attachments_json": dump(data["attachments"]),
                "sent_at": provider_time(stamp), "provider_sent_ms": str(stamp),
                "delivery_status": "Sent" if outbound else "Received", "message_origin": "Page echo" if outbound else "Messenger"})
            message.flags.name_set = True
            message = s.insert_once(message)[0]
            if message.conversation != doc.name:
                raise InvalidEvent()
        elif outbound:
            save(message, {"provider_message_id": data["mid"], "provider_sent_ms": str(stamp)})
            status(message, "Sent", stamp)
        # Inbound after_insert may create/link a Lead and save the parent.
        # Re-read that locked row before advancing its timestamp; keep native version checks.
        doc.reload()
        last = provider_time(stamp)
        if not doc.last_message_at or doc.last_message_at < last:
            save(doc, {"last_message_at": last})
        if "referral" in data:
            record_referral(doc, data["referral"], stamp)
        apply_watermarks(doc)
    elif kind in ("message_reads", "message_deliveries"):
        watermark = data.get("watermark", 0)
        field = "read_watermark" if kind == "message_reads" else "delivered_watermark"
        if watermark > int(doc.get(field) or 0):
            save(doc, {field: str(watermark)})
        missing = []
        for mid in data.get("mids", []):
            message = message_by_mid(doc, mid)
            if not message:
                missing.append(mid)
            else:
                status(message, "Delivered", watermark or stamp)
        apply_watermarks(doc)
        if missing:
            data["mids"] = missing
            return "Pending"
    elif kind == "message_edits":
        message = message_by_mid(doc, data["mid"])
        if not message:
            return "Pending"
        if (message.direction == "Outbound") != data["actor_page"]:
            raise InvalidEvent()
        if data["version"] > cint(message.edit_version):
            save(message, {"edited_content": data["text"], "edit_version": data["version"], "edited_at_ms": str(stamp)})
    elif kind == "message_reactions":
        message = message_by_mid(doc, data["mid"])
        if not message:
            return "Pending"
        values = json.loads(message.reactions_json or "{}")
        prior = values.get(data["actor"], {})
        # Same-millisecond conflicts resolve consistently; unreact wins a tie.
        candidate = {"at": stamp, "action": data["action"], "emoji": data["emoji"] if data["action"] == "react" else ""}
        if (stamp, data["action"] == "unreact", data["emoji"]) > (prior.get("at", -1), prior.get("action") == "unreact", prior.get("emoji", "")):
            values[data["actor"]] = candidate
            save(message, {"reactions_json": dump(values)})
    elif kind == "messaging_referrals":
        record_referral(doc, data, stamp)
    elif kind == "response_feedback":
        message = message_by_mid(doc, data["mid"])
        if not message:
            return "Pending"
        if message.direction != "Outbound":
            raise InvalidEvent()
        prior = json.loads(message.feedback_json or "{}")
        if (stamp, data["feedback"] == "Bad response") > (prior.get("at", -1), prior.get("feedback") == "Bad response"):
            save(message, {"feedback_json": dump({"feedback": data["feedback"], "at": stamp})})
    elif kind == "messaging_postbacks":
        if stamp > int(doc.postback_at_ms or 0):
            if data.get("order"):
                customer = frappe.db.get_value("HSK Order", data["order"], "customer")
                if not doc.customer or doc.customer != customer:
                    data = {"intent": "button", "payload_hash": data["payload_hash"]}
            # Captures the authenticated customer's intent for staff review;
            # never changes HSK Order.status/payment or triggers any workflow.
            save(doc, {"last_postback_json": dump(data), "postback_at_ms": str(stamp)})
        if "referral" in data:
            record_referral(doc, data["referral"], stamp)
    return "Applied"


def provider_time(stamp):
    from hasaki_social_inbox.webhooks import timestamp
    return timestamp(stamp)


def record_referral(doc, data, stamp):
    if stamp > int(doc.referral_at_ms or 0):
        save(doc, {"last_referral_json": dump(data), "referral_at_ms": str(stamp)})


def deleted_message_key(account, peer, mid):
    """Private reset tombstone: exact message only; new IDs for the same peer remain valid."""
    return digest(["deleted_message", str(account), str(peer), str(mid)])


def record_event(account, event, field=None, envelope="messaging"):
    event_key = digest([account, envelope, field, event])
    if frappe.db.exists(EVENT, event_key):
        return False
    try:
        kind, peer, stamp, data = decode_event(event, account, field)
    except (InvalidEvent, TypeError, AttributeError):
        kind, peer, stamp, data = "invalid", "", 0, {}
    # A reset retains only exact Page/peer/Message-ID fingerprints, never a peer block.
    if kind in ("messages", "message_echoes") and frappe.db.exists(EVENT, deleted_message_key(account, peer, data["mid"])):
        return False
    record = frappe.get_doc({"doctype": EVENT, "name": event_key, "event_key": event_key,
        "provider_account_id": account, "event_type": kind, "external_user_id": peer,
        "occurred_ms": str(stamp), "processing_status": "Pending", "event_data": "{}"})
    record.flags.name_set = True
    s.internal(record).insert(ignore_permissions=True)
    frappe.db.savepoint("messenger_apply")
    try:
        state = apply(record, data)
    except InvalidEvent:
        frappe.db.rollback(save_point="messenger_apply")
        state, data = "Ignored", {}
    # Only not-yet-applicable known data is retained for later reconciliation.
    # Applied message content/attachments exist solely in HSK Message Log.
    retain = data if state in ("Pending", "Deferred") else {}
    save(record, {"processing_status": state, "event_data": dump(retain)})
    if kind in ("messages", "message_echoes"):
        replay_pending(account, peer)
    return True


def replay_pending(account, peer):
    for row in frappe.get_all(EVENT, filters={"provider_account_id": account, "external_user_id": peer,
        "processing_status": "Pending"}, fields=["name"], order_by="creation asc"):
        record = frappe.get_doc(EVENT, row.name, for_update=True)
        data = json.loads(record.event_data or "{}")
        frappe.db.savepoint("messenger_replay")
        try:
            state = apply(record, data)
        except InvalidEvent:
            frappe.db.rollback(save_point="messenger_replay")
            state = "Ignored"
        save(record, {"processing_status": state, "event_data": dump(data if state == "Pending" else {})})


def process(data, account):
    if not isinstance(data, dict) or data.get("object") != "page" or not isinstance(data.get("entry"), list):
        raise InvalidEvent()
    entries = data["entry"]
    if len(entries) > 1000:
        raise InvalidEvent()
    # Validate ALL account envelopes before the first write in the batch.
    for entry in entries:
        if not isinstance(entry, dict) or str(entry.get("id")) != account:
            raise InvalidEvent()
        for key in ("messaging", "changes", "standby"):
            if not isinstance(entry.get(key, []), list):
                raise InvalidEvent()
    accepted = 0
    for entry in entries:
        for event in entry.get("messaging", []):
            accepted += record_event(account, event)
        for change in entry.get("changes", []):
            if not isinstance(change, dict):
                accepted += record_event(account, change, "unsupported", "changes")
                continue
            field = change.get("field")
            accepted += record_event(account, change.get("value"), field if isinstance(field, str) else "unsupported", "changes")
        for event in entry.get("standby", []):
            # Echo/receipt feedback is passive synchronization even when another
            # app owns the thread. Never act on standby inbound/postback events.
            passive = isinstance(event, dict) and (
                isinstance(event.get("message"), dict) and event["message"].get("is_echo") is True or
                any(k in event for k in ("delivery", "read", "message_edit", "reaction", "response_feedback")))
            if passive:
                accepted += record_event(account, event, envelope="standby")
            else:
                accepted += record_event(account, event, "unsupported", "standby")
    return {"accepted": accepted}


def event_permission(doc, user=None, permission_type=None):
    user = user or frappe.session.user
    return (user == "Administrator" or "System Manager" in frappe.get_roles(user)) and permission_type in (None, "read", "report", "export", "print")


def event_query(user=None):
    return "" if event_permission(None, user, "read") else "1=0"


def expire_pending(days=30):
    """Explicit admin maintenance; drops content, retains technical fingerprint."""
    from hasaki_social_inbox.messenger_settings import require_admin
    from frappe.utils import add_days, now_datetime
    require_admin()
    cutoff = add_days(now_datetime(), -max(1, cint(days)))
    with s.inbound_transaction("Facebook"):
        rows = frappe.get_all(EVENT, filters={"processing_status": ["in", ["Pending", "Deferred"]], "creation": ["<", cutoff]}, pluck="name")
        for name in rows:
            save(frappe.get_doc(EVENT, name), {"processing_status": "Expired", "event_data": "{}"})
    return {"expired": len(rows)}
