"""Read-only audit of what data/fields the site already has.
bench --site crm.localhost execute hasaki_reporting.audit_data.run"""
import json

import frappe


def _one(sql):
	return list(frappe.db.sql(sql)[0])


def run():
	meta = frappe.get_meta("Contact")
	out = {}
	out["contact_fields_present"] = {
		fn: bool(meta.has_field(fn))
		for fn in ("custom_date_of_birth", "custom_is_member", "custom_member_since")
	}
	out["contact_custom_fields"] = frappe.get_all("Custom Field", filters={"dt": "Contact"}, pluck="fieldname")
	out["doctypes_exist"] = {
		dn: bool(frappe.db.exists("DocType", dn))
		for dn in ("HSK Voucher", "HSK Voucher Usage", "HSK Loyalty Account", "HSK Loyalty Transaction", "HSK Cost Entry")
	}
	out["contacts_total"] = frappe.db.count("Contact")
	out["contacts_with_email"] = _one("SELECT COUNT(*) FROM `tabContact` WHERE IFNULL(email_id,'') != ''")[0]
	out["demo_customers_in_orders"] = _one(
		"SELECT COUNT(DISTINCT customer) FROM `tabHSK Order` WHERE IFNULL(customer,'') != ''")[0]
	out["order_items_cost_price_filled_vs_total"] = _one(
		"SELECT SUM(cost_price > 0), COUNT(*) FROM `tabHSK Order Item`")
	out["order_date_min_max"] = _one("SELECT MIN(order_date), MAX(order_date) FROM `tabHSK Order`")
	out["orders_by_channel"] = [list(r) for r in frappe.db.sql(
		"SELECT source_channel, COUNT(*) FROM `tabHSK Order` GROUP BY source_channel")]
	if meta.has_field("custom_date_of_birth"):
		out["contacts_with_dob"] = _one(
			"SELECT COUNT(*) FROM `tabContact` WHERE custom_date_of_birth IS NOT NULL")[0]
	out["email_accounts"] = frappe.db.count("Email Account")
	out["email_templates"] = frappe.db.count("Email Template")
	out["scheduler_enabled"] = frappe.db.get_single_value("System Settings", "enable_scheduler")
	return json.loads(json.dumps(out, default=str))
