import frappe
from hasaki_social_inbox import social_roles

STAFF = {"Sales User", "Sales Manager", "CSKH Hasaki", "System Manager", "HSK CRM02 Marketing", "HSK CRM02 Warehouse", "HSK CRM02 Cashier"}
MANAGERS = {"Sales Manager", "System Manager"}

def manager(user=None):
    user = user or frappe.session.user
    return user == "Administrator" or bool(MANAGERS.intersection(frappe.get_roles(user)))

def app_permission(user=None):
    user = user or frappe.session.user
    from hasaki_social_inbox import business_policy as policy
    if policy.permissions_enabled():
        return bool(policy.persona(user))
    return user != "Guest" and (manager(user) or bool(STAFF.intersection(frappe.get_roles(user))))

def require_staff():
    if not app_permission():
        frappe.throw("Social Inbox access denied", frappe.PermissionError)

def conversation_query(user=None):
    user = user or frappe.session.user
    if social_roles.enabled():
        condition = social_roles.conversation_condition(user)
        if condition is not None: return condition
    from hasaki_social_inbox import business_policy as policy
    if policy.permissions_enabled():
        return policy.conversation_condition(user)
    if not app_permission(user):
        return "1=0"
    if manager(user):
        return ""
    assigned="`tabHSK Social Conversation`.assigned_to = " + frappe.db.escape(user)
    if 'HSK CRM02 Marketing' in frappe.get_roles(user):
        return '('+assigned+" OR (`tabHSK Social Conversation`.assigned_to IS NULL AND `tabHSK Social Conversation`.status='New'))"
    if 'HSK CRM02 Cashier' in frappe.get_roles(user):
        finance = ("`tabHSK Social Conversation`.name in (select substring_index(substring_index(o.integration_key, ':', 3), ':', -1) "
            "from `tabHSK Order` o join `tabToDo` t on t.reference_type='HSK Order' and t.reference_name=o.name "
            "where o.source_channel='Manual' and o.integration_key like 'social:%%' and t.status in ('Open','Closed') and t.allocated_to=" + frappe.db.escape(user) + ")")
        return '(' + assigned + ' OR ' + finance + ')'
    return assigned

def message_query(user=None):
    condition = conversation_query(user)
    from hasaki_social_inbox import business_policy as policy
    if policy.permissions_enabled():
        base="`tabHSK Message Log`.conversation in (select name from `tabHSK Social Conversation` where "+(condition or '1=1')+")"
        extra=policy.message_condition(user)
        return base+(' AND '+extra if extra else '')
    if not condition:
        return ""
    return "`tabHSK Message Log`.conversation in (select name from `tabHSK Social Conversation` where " + condition + ")"

def has_permission(doc, user=None, permission_type=None, ptype=None):
    user = user or frappe.session.user
    if social_roles.enabled():
        result = social_roles.document_permission(doc, user, permission_type or ptype or "read")
        if result is not None: return result
    from hasaki_social_inbox import business_policy as policy
    if policy.permissions_enabled():
        action = permission_type or ptype or "read"
        if doc.doctype == "HSK Message Log":
            return action in ("read", "print") and policy.message_allowed(doc, user)
        return action in ("read", "write", "print") and policy.conversation_allowed(doc, user, action == "write")
    if not app_permission(user):
        return False
    if permission_type in ("create", "delete", "submit", "cancel", "share"):
        return False
    if manager(user):
        return True
    if doc.doctype == "HSK Message Log":
        return has_permission(frappe.get_doc('HSK Social Conversation', doc.conversation), user, 'read')
    if doc.assigned_to == user:
        return True
    from hasaki_social_inbox.crm02 import cashier_access
    if cashier_access(doc.name, user, permission_type not in (None, 'read', 'print')):
        return True
    return 'HSK CRM02 Marketing' in frappe.get_roles(user) and not doc.assigned_to and doc.status=='New'
