import frappe
from hasaki_social_inbox.permissions import app_permission

def require_internal(doc):
    if not doc.flags.get("social_service"):
        frappe.throw("Use the channel-specific Social Inbox API", frappe.PermissionError)

def validate_document(doc):
    require_internal(doc)
    if doc.doctype == "HSK Social Conversation":
        if doc.platform == "Demo":
            if doc.demo_channel not in ("Facebook", "Zalo") or doc.provider_account_id != "demo-" + doc.demo_channel.lower():
                frappe.throw("Invalid demo channel/account")
        elif doc.demo_channel:
            frappe.throw("Live conversations cannot have a demo channel")
        if doc.assigned_to and (not frappe.db.get_value("User", doc.assigned_to, "enabled") or not app_permission(doc.assigned_to)):
            frappe.throw("Assignee must be an enabled Social Inbox staff user")
        old = doc.get_doc_before_save()
        if old:
            for field in ("platform", "demo_channel", "provider_account_id", "external_user_id", "external_conversation_id", "conversation_key"):
                if old.get(field) != doc.get(field):
                    frappe.throw("Provider identity is immutable")
    elif not doc.is_new():
        old = doc.get_doc_before_save()
        for field in ("conversation", "external_message_id", "message_key", "direction", "sender", "message_content", "sent_at"):
            if old.get(field) != doc.get(field):
                frappe.throw("Message history is immutable")
