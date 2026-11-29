"""Retired route: preserve a deterministic 404 for old bookmarks."""
import frappe
no_cache = 1
def get_context(context):
    raise frappe.DoesNotExistError
