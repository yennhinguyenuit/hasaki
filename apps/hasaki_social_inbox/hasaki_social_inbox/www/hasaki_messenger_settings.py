import frappe
from hasaki_social_inbox.messenger_settings import require_admin
no_cache=1
def get_context(context):
    require_admin()
    context.no_cache=1
    context.csrf_token=frappe.sessions.get_csrf_token()
    context.title="Cài đặt Messenger"
    return context
