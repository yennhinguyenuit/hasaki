import frappe

STAFF = {"Sales User", "Sales Manager", "CSKH Hasaki", "System Manager"}
MANAGERS = {"Sales Manager", "System Manager"}

def manager(user=None):
    user = user or frappe.session.user
    return user == "Administrator" or bool(MANAGERS.intersection(frappe.get_roles(user)))

def app_permission(user=None):
    user = user or frappe.session.user
    return user != "Guest" and (manager(user) or bool(STAFF.intersection(frappe.get_roles(user))))

def require_staff():
    if not app_permission():
        frappe.throw("Social Inbox access denied", frappe.PermissionError)

def conversation_query(user=None):
    user = user or frappe.session.user
    if not app_permission(user):
        return "1=0"
    if manager(user):
        return ""
    return "`tabHSK Social Conversation`.assigned_to = " + frappe.db.escape(user)

def message_query(user=None):
    condition = conversation_query(user)
    if not condition:
        return ""
    return "`tabHSK Message Log`.conversation in (select name from `tabHSK Social Conversation` where " + condition + ")"

def has_permission(doc, user=None, permission_type=None):
    user = user or frappe.session.user
    if not app_permission(user):
        return False
    if permission_type in ("create", "delete", "submit", "cancel", "share"):
        return False
    if manager(user):
        return True
    if doc.doctype == "HSK Message Log":
        return frappe.db.get_value("HSK Social Conversation", doc.conversation, "assigned_to") == user
    return doc.assigned_to == user
