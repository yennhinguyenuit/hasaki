"""Channel checks live here, including for every Demo API call."""
import hashlib
import json
import re
from contextlib import contextmanager
import frappe
from frappe.utils import now_datetime, get_datetime, cint
from hasaki_social_inbox.permissions import require_staff, manager, app_permission

CONVERSATION = "HSK Social Conversation"
MESSAGE = "HSK Message Log"
CHANNELS = ("Facebook",)

def key(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()

def check_channel(channel):
    if channel == "Zalo":
        frappe.throw("Zalo integration has been removed", frappe.PermissionError)
    if channel not in CHANNELS:
        frappe.throw("Invalid channel")

def enabled_demo():
    if not cint(frappe.conf.get("hasaki_social_demo_enabled", 0)):
        frappe.throw("Social Inbox demo mode is disabled", frappe.PermissionError)

def internal(doc):
    doc.flags.social_service = True
    return doc

def text(value, maximum=2000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        frappe.throw("Text must be nonempty and within the length limit")
    return value

def identity(value):
    return text(value, 140).strip()

@contextmanager
def inbound_transaction(channel):
    check_channel(channel)
    # HTTP entry-point boundary only. Refresh MariaDB's snapshot AFTER obtaining
    # the distributed account lock; commit before releasing it to other workers.
    if frappe.local.flags.get('hsk_inbound_channel') == channel:
        yield
        return
    with frappe.cache.lock("social-inbound-" + channel, timeout=45, blocking_timeout=10):
        frappe.db.rollback()
        frappe.local.flags.hsk_inbound_channel = channel
        try:
            yield
            frappe.db.commit()
        except Exception:
            frappe.db.rollback()
            raise
        finally:
            frappe.local.flags.hsk_inbound_channel = None

def get_conversation(channel, name):
    require_staff()
    check_channel(channel)
    doc = frappe.get_doc(CONVERSATION, name)
    actual = doc.demo_channel if doc.platform == "Demo" else doc.platform
    if actual != channel:
        frappe.throw("Conversation belongs to another channel", frappe.PermissionError)
    doc.check_permission("read")
    return doc

def mode_filters(channel, mode):
    check_channel(channel)
    if mode == "Demo":
        enabled_demo()
        return {"platform": "Demo", "demo_channel": channel}
    if mode != "Live":
        frappe.throw("Mode must be Demo or Live")
    return {"platform": channel}

def list_conversations(channel, mode="Demo", search="", status=None):
    from hasaki_social_inbox.social_roles import require_chat
    require_chat()
    require_staff()
    filters = mode_filters(channel, mode)
    if status:
        if status not in ("New", "Open", "Pending", "Resolved", "Closed"):
            frappe.throw("Invalid status")
        filters["status"] = status
    if search:
        filters["external_user_id"] = ["like", "%" + text(search, 100) + "%"]
    return frappe.get_list(CONVERSATION, filters=filters,
        fields=["name", "external_user_id", "platform", "demo_channel", "status", "assigned_to", "last_message_at", "customer", "lead", "deal"],
        order_by="last_message_at desc", page_length=100)

def history(channel, conversation):
    from hasaki_social_inbox.social_roles import require_chat
    require_chat()
    doc = get_conversation(channel, conversation)
    messages = frappe.get_list(MESSAGE, filters={"conversation": doc.name},
        fields=["name", "direction", "message_content", "sent_at", "delivery_status", "error_code", "attachments_json", "feedback_json", "edited_content", "edit_version", "reactions_json", "message_origin", "delivered_at_ms", "read_at_ms"],
        order_by="sent_at desc, creation desc", page_length=500)
    messages.reverse()
    return {"conversation": doc.as_dict(), "messages": messages}

def insert_once(doc):
    # Deterministic PK plus unique digest enforce dedup even across concurrent transactions.
    frappe.db.savepoint("social_insert")
    try:
        internal(doc).insert(ignore_permissions=True)
        return doc, True
    except (frappe.DuplicateEntryError, frappe.UniqueValidationError):
        frappe.db.rollback(save_point="social_insert")
        digest = doc.get("conversation_key") or doc.get("message_key")
        return frappe.get_doc(doc.doctype, digest, for_update=True), False

def ingest(channel, account, external_user, external_conversation, message_id, content, sent_at=None, demo=False):
    check_channel(channel)
    account, external_user, external_conversation, message_id = map(identity, (account, external_user, external_conversation, message_id))
    content = text(content)
    platform = "Demo" if demo else channel
    ckey = key(platform, account, external_conversation)
    conversation = frappe.get_doc({"doctype": CONVERSATION, "name": ckey, "conversation_key": ckey,
        "platform": platform, "demo_channel": channel if demo else "", "provider_account_id": account,
        "external_user_id": external_user, "external_conversation_id": external_conversation, "status": "New"})
    # Set explicit name: autoname(hash) otherwise discards supplied names on insert.
    conversation.flags.name_set = True
    conversation, created = insert_once(conversation)
    if conversation.external_user_id != external_user:
        frappe.throw("Conversation identity mismatch")
    mkey = key(platform, account, "Inbound", message_id)
    message = frappe.get_doc({"doctype": MESSAGE, "name": mkey, "message_key": mkey,
        "conversation": conversation.name, "external_message_id": message_id, "direction": "Inbound",
        "sender": external_user, "message_content": content, "sent_at": get_datetime(sent_at) if sent_at else now_datetime(),
        "delivery_status": "Received"})
    message.flags.name_set = True
    message, inserted = insert_once(message)
    if message.conversation != conversation.name or message.message_content != content:
        frappe.throw("Message identity conflict")
    if inserted:
        frappe.db.sql("UPDATE `tabHSK Social Conversation` SET last_message_at = CASE WHEN last_message_at IS NULL OR last_message_at < %s THEN %s ELSE last_message_at END WHERE name=%s", (message.sent_at, message.sent_at, conversation.name))
    return {"conversation": conversation.name, "message": message.name, "created": inserted}

def demo_receive(channel, external_user, message_content, event_id):
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled() and not policy.technical(): frappe.throw('Công cụ mô phỏng chỉ dành cho quản trị viên.',frappe.PermissionError)
    require_staff(); enabled_demo(); check_channel(channel)
    # A staff member may only create a demo; cannot inject into another assignee's thread.
    account = "demo-" + channel.lower()
    name = key("Demo", account, identity(external_user))
    if frappe.db.exists(CONVERSATION, name):
        get_conversation(channel, name)
    result = ingest(channel, account, external_user, external_user, event_id, message_content, demo=True)
    doc = frappe.get_doc(CONVERSATION, result["conversation"], for_update=True)
    if doc.assigned_to:
        doc.check_permission("read")
    if not doc.assigned_to:
        internal(doc).assigned_to = frappe.session.user
        internal(doc).save(ignore_permissions=True)
    return result

def update_conversation(channel, conversation, status=None, assigned_to=None, customer=None, lead=None, deal=None, consultation_request=None):
    doc = get_conversation(channel, conversation)
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled():
        doc.check_permission('write')
        if any(v is not None for v in (customer,lead,deal)):
            frappe.throw('Dùng chức năng xác nhận thông tin khách hàng để thay đổi liên kết.',frappe.PermissionError)
    if assigned_to is not None:
        if not manager():
            frappe.throw("Only managers may assign conversations", frappe.PermissionError)
        if policy.enabled() and doc.lead:
            from hasaki_social_inbox import crm02
            state=crm02.case(doc.lead)
            department={'care':'CSKH','sales':'Sales'}.get(policy.persona(assigned_to)) if assigned_to else None
            if not state or not department:
                frappe.throw('Hồ sơ đã liên kết cần bàn giao đúng bộ phận trong tiến trình; không đổi riêng chủ hội thoại.')
            crm02.handoff(doc.name,department,assigned_to)
            doc.reload()
        else:
            if policy.enabled() and assigned_to and policy.persona(assigned_to)!='marketing':
                frappe.throw('Hội thoại chưa có hồ sơ được tiếp nhận bởi Marketing.')
            doc.assigned_to = assigned_to or None
    if status is not None:
        if status not in ("New", "Open", "Pending", "Resolved", "Closed"):
            frappe.throw("Invalid status")
        doc.status = status
    for field, dt, value in (("customer", "Contact", customer), ("lead", "CRM Lead", lead), ("deal", "CRM Deal", deal), ("consultation_request", "HSK Consultation Request", consultation_request)):
        if value is not None:
            if not doc.meta.has_field(field):
                frappe.throw("Target module is not installed")
            if value:
                frappe.get_doc(dt, value).check_permission("read")
            doc.set(field, value or None)
    internal(doc).save(ignore_permissions=True)
    return {"name": doc.name, "status": doc.status, "assigned_to": doc.assigned_to}

def send(channel, conversation, message_content, request_id):
    from hasaki_social_inbox.social_roles import require_chat
    require_chat()
    doc = get_conversation(channel, conversation)
    doc.check_permission('write')
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled() and policy.persona()=='marketing' and frappe.flags.get('hsk_intake_ack_conversation')!=doc.name:
        frappe.throw('Sử dụng hành động Tiếp nhận yêu cầu để gửi xác nhận.',frappe.PermissionError)
    content = text(message_content)
    request_id = identity(request_id)
    from hasaki_social_inbox.conversation_state import transactional_delivery_allowed
    if doc.status == "Closed" and not transactional_delivery_allowed(doc):
        frappe.throw("Reopen the conversation before sending")
    if doc.platform == "Demo":
        enabled_demo()
    else:
        from hasaki_social_inbox.adapters import configured
        configured(channel, sending=True, account=doc.provider_account_id)
        if channel == "Facebook":
            from hasaki_social_inbox.commerce import require_window
            require_window(doc)
    mkey = key(doc.platform, doc.provider_account_id, "Outbound", doc.name, request_id)
    # Serialize outbound requests; live Pending is durably reserved BEFORE network I/O.
    with frappe.cache.lock("social-send-" + mkey, timeout=45, blocking_timeout=5):
        if frappe.db.get_value(MESSAGE, mkey, "name", for_update=True):
            previous = frappe.get_doc(MESSAGE, mkey, for_update=True)
            if previous.message_content != content:
                frappe.throw("Request ID reused with different text")
            return {"name": previous.name, "delivery_status": previous.delivery_status, "demo": doc.platform == "Demo", "duplicate": True,"error_code":previous.error_code}
        msg = frappe.get_doc({"doctype": MESSAGE, "name": mkey, "message_key": mkey,
            "conversation": doc.name, "external_message_id": request_id, "direction": "Outbound",
            "sender": frappe.session.user, "message_content": content, "sent_at": now_datetime(),
            "delivery_status": "Sent" if doc.platform == "Demo" else "Pending"})
        msg.flags.name_set = True
        internal(msg).insert(ignore_permissions=True)
        if doc.platform != "Demo":
            frappe.db.commit()
            from hasaki_social_inbox.adapters import deliver
            if channel == "Facebook":
                from hasaki_social_inbox.messenger_events import echo_metadata
                result = deliver(channel, doc.external_user_id, content, metadata=echo_metadata(msg.name))
            else:
                result = deliver(channel, doc.external_user_id, content)
            # Echo callbacks may finish before the provider HTTP response. Reload
            # the locked row and never downgrade a delivered/read message.
            msg = frappe.get_doc(MESSAGE, msg.name, for_update=True)
            if channel == "Facebook":
                from hasaki_social_inbox.messenger_events import RANK
                if RANK.get(result["status"],0) > RANK.get(msg.delivery_status,0) or msg.delivery_status == "Pending":
                    msg.delivery_status = result["status"]
            else:
                msg.delivery_status = result["status"]
            msg.provider_message_id = result.get("id") or msg.provider_message_id
            msg.error_code = result.get("error") if msg.delivery_status in ("Pending", "Failed") else None
            internal(msg).save(ignore_permissions=True)
            # Only generic category, never payload, token or provider response.
            if msg.error_code:
                frappe.logger("hasaki_social_inbox").warning("Outbound status: %s", msg.error_code)
        frappe.db.sql("UPDATE `tabHSK Social Conversation` SET last_message_at = CASE WHEN last_message_at IS NULL OR last_message_at < %s THEN %s ELSE last_message_at END WHERE name=%s", (msg.sent_at, msg.sent_at, doc.name))
        if channel == "Facebook" and doc.platform == "Facebook" and msg.provider_message_id:
            from hasaki_social_inbox.messenger_events import replay_pending
            # Receipt replay is serialized with webhook workers in a NEW
            # transaction after the provider ID is durably persisted.
            frappe.db.commit()
            with inbound_transaction("Facebook"):
                replay_pending(doc.provider_account_id, doc.external_user_id)
        if doc.platform != "Demo":
            frappe.db.commit()
        return {"name": msg.name, "delivery_status": msg.delivery_status, "demo": doc.platform == "Demo", "duplicate": False,"error_code":msg.error_code}

def options(channel):
    require_staff(); check_channel(channel)
    from hasaki_social_inbox.adapters import ready
    return {'sales_flow_enabled':bool(frappe.conf.get('hasaki_messenger_sales_flow')),"standalone_demo": bool(frappe.conf.get("hasaki_handoff_demo_site")), "demo_enabled": bool(cint(frappe.conf.get("hasaki_social_demo_enabled"))),
        "live_send_enabled": ready(channel), "can_assign": manager(),
        "can_configure_messenger": frappe.session.user == "Administrator" or "System Manager" in frappe.get_roles(),
        "consultation_available": bool(frappe.db.exists("DocType", "HSK Consultation Request"))}
