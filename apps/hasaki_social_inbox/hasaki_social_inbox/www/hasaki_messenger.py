import frappe


def get_context(context):
    # Old bookmarks keep working; the workspace itself uses native CRM routes.
    frappe.local.flags.redirect_location = '/crm/messenger'
    raise frappe.Redirect
