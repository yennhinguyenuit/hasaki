"""Optional Sales-led Messenger, with aggregate-only Marketing analytics.

Role names, never login names, determine access. Financial/fulfillment document
permissions remain with the existing CRM02 policy and native Frappe controllers.
"""
import frappe
from frappe.utils import cint


def enabled():
    return cint(frappe.conf.get('hasaki_social_sales_led', 0)) == 1


def persona(user=None):
    user = user or frappe.session.user
    roles = set(frappe.get_roles(user))
    if user == 'Guest': return None
    if user == 'Administrator' or 'System Manager' in roles: return 'admin'
    if 'Sales Manager' in roles: return 'manager'
    for name, role in [('HSK CRM02 Marketing','marketing'), ('HSK CRM02 Warehouse','warehouse'),
                       ('HSK CRM02 Cashier','cashier'), ('CSKH Hasaki','care')]:
        if name in roles: return None if role=='cashier' else role
    return 'sales' if 'Sales User' in roles else None


def chat(user=None):
    return persona(user) in ('admin','manager','sales')


def tracking(user=None):
    return persona(user) in ('admin','manager','marketing')


def require_chat():
    if enabled() and not chat():
        frappe.throw('Messenger do bộ phận Sale phụ trách.', frappe.PermissionError)


def require_tracking():
    if enabled() and not tracking():
        frappe.throw('Social Tracking do bộ phận Marketing phụ trách.', frappe.PermissionError)


def conversation_condition(user=None, alias='`tabHSK Social Conversation`'):
    role = persona(user)
    if role in ('admin','manager','sales'): return ''
    if role == 'marketing': return '1=0'
    return None  # Preserve narrowly scoped order/finance operations for other roles.


def document_permission(doc, user=None, action='read'):
    role = persona(user)
    if role == 'warehouse' and frappe.flags.get('hsk_flow_fulfillment_order'):
        from hasaki_social_inbox import social_flow
        order=frappe.flags.hsk_flow_fulfillment_order;value=social_flow.record(order)
        if value and value['conversation']==doc.name and social_flow.assigned(order,user):return action in ('read','write')
    if role == 'marketing': return False
    if role == 'sales':
        return action in ('read','write','print','select') if doc.doctype == 'HSK Social Conversation' else action in ('read','print','select')
    return None


def projection():
    role = persona()
    return {'enabled': enabled(), 'role': role, 'chat': chat(), 'tracking': tracking(),
            'simulator_allowed': frappe.session.user=='Administrator' and bool(frappe.conf.get('hasaki_messenger_sales_flow')) and bool(frappe.conf.get('hasaki_social_payment_simulation')),
            'aggregate_only': role == 'marketing', 'demo_enabled': bool(cint(frappe.conf.get('hasaki_social_demo_enabled', 0))),
            'landing': '/social-tracking' if role == 'marketing' else '/messenger' if chat() else '/orders'}


def available_sales():
    users = frappe.get_all('User', filters={'enabled':1, 'user_type':'System User',
                                          'crm_availability':'Available'}, pluck='name')
    return sorted(u for u in users if persona(u) == 'sales')


def route_assignment(rule, value, doc):
    """Transient Sales candidates for signed CRM02 only; shared rule unchanged."""
    if not enabled() or not value or doc.get('doctype') != 'CRM Lead': return None
    if not value.get('ack_at') or doc.get('converted') or doc.get('status') != 'New': return False
    if frappe.conf.get('hasaki_crm02_refactor_enabled') and not value.get('intake_accepted'): return False
    users = available_sales()
    requested = value.get('requested_owner')
    if requested: users = [u for u in users if u == requested]
    if not users: return False
    original = rule.users
    try:
        rule.set('users', [{'user': u} for u in users])
        from frappe.automation.doctype.assignment_rule.assignment_rule import AssignmentRule
        return AssignmentRule.apply_assign(rule, doc)
    finally:
        rule.users = original


def chat_owner(conversation):
    if conversation.assigned_to and persona(conversation.assigned_to) == 'sales': return conversation.assigned_to
    if conversation.deal:
        owner=frappe.db.get_value('CRM Deal',conversation.deal,'deal_owner')
        if owner and persona(owner)=='sales':return owner
    users=available_sales()
    return min(users,key=lambda u:(frappe.db.count('ToDo',{'allocated_to':u,'status':'Open'}),u)) if users else None
