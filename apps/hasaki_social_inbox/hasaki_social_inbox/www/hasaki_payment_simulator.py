import frappe

def get_context(context):
    from hasaki_social_inbox.social_flow import enabled
    if frappe.session.user!='Administrator' or not enabled() or not frappe.conf.get('hasaki_social_payment_simulation'):
        frappe.throw('Chỉ Administrator trên site thực hành được truy cập.',frappe.PermissionError)
    context.no_cache=1
    context.csrf_token=frappe.sessions.get_csrf_token()
    return context
