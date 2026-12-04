import frappe
no_cache = 1

def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/crm_analytics"
        raise frappe.Redirect
    context.csrf_token = frappe.sessions.get_csrf_token()
    context.user_fullname = frappe.utils.get_fullname(frappe.session.user)
    context.user_email = frappe.session.user
