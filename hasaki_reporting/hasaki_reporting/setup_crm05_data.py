"""Add Contact fields needed for CRM05 and fill SIMULATED profile data (run once):
bench --site crm.localhost execute hasaki_reporting.setup_crm05_data.run"""
import random
from datetime import date, timedelta

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import getdate, today

FIELDS = [
	dict(fieldname="custom_date_of_birth", label="Date of Birth", fieldtype="Date", insert_after="last_name"),
	dict(fieldname="custom_is_member", label="Loyalty Member", fieldtype="Check", default="0",
		insert_after="custom_date_of_birth"),
	dict(fieldname="custom_member_since", label="Member Since", fieldtype="Date",
		insert_after="custom_is_member", depends_on="custom_is_member"),
]
MARKER = "hasaki_crm05_profiles_seeded"


def add_fields():
	meta = frappe.get_meta("Contact")
	missing = [f for f in FIELDS if not meta.has_field(f["fieldname"])]
	if missing:
		create_custom_fields({"Contact": missing})
		frappe.clear_cache(doctype="Contact")
	return [f["fieldname"] for f in missing]


def _safe_date(y, m, d):
	try:
		return date(y, m, d)
	except ValueError:
		return date(y, m, 28)


def seed_profiles():
	if frappe.db.get_global(MARKER):
		return {"skipped": True, "reason": "profiles already seeded"}
	customers = sorted(frappe.db.sql_list(
		"SELECT DISTINCT customer FROM `tabHSK Order` WHERE IFNULL(customer,'') != ''"))
	rnd = random.Random(20261127)
	rnd.shuffle(customers)
	t = getdate(today())

	# first 3: birthday today (2 members, 1 non-member); next 5: birthday in 1-7 days (members);
	# next 10: no date of birth at all; rest: random, ~60% members
	plan = [("today", True), ("today", True), ("today", False)] + [("soon", True)] * 5 + [("nodob", None)] * 10
	res = {"birthday_today": [], "birthday_next_7_days": [], "no_dob": 0, "seeded": 0, "kept_existing": 0}

	for i, name in enumerate(customers):
		cur = frappe.db.get_value("Contact", name, ["custom_date_of_birth", "custom_is_member"], as_dict=True)
		if cur.custom_date_of_birth:
			res["kept_existing"] += 1
			continue
		kind, member = plan[i] if i < len(plan) else ("random", rnd.random() < 0.6)
		age = rnd.randint(20, 45)
		values = {}
		if kind == "nodob":
			member = rnd.random() < 0.6
			res["no_dob"] += 1
		elif kind == "today":
			values["custom_date_of_birth"] = _safe_date(t.year - age, t.month, t.day)
			res["birthday_today"].append({"contact": name, "member": bool(member)})
		elif kind == "soon":
			d = t + timedelta(days=rnd.randint(1, 7))
			values["custom_date_of_birth"] = _safe_date(d.year - age, d.month, d.day)
			res["birthday_next_7_days"].append(name)
		else:
			while True:
				m, dd = rnd.randint(1, 12), rnd.randint(1, 28)
				delta = (date(t.year, m, dd) - t).days
				if not (0 <= delta <= 7 or 0 <= delta + 365 <= 7):
					break
			values["custom_date_of_birth"] = date(t.year - age, m, dd)
		if not cur.custom_is_member:
			values["custom_is_member"] = 1 if member else 0
			if member:
				values["custom_member_since"] = t - timedelta(days=rnd.randint(30, 500))
		frappe.db.set_value("Contact", name, values, update_modified=False)
		res["seeded"] += 1

	frappe.db.set_global(MARKER, "1")
	frappe.db.commit()
	return res


def run():
	added = add_fields()
	frappe.db.commit()
	return {"fields_added": added, "profiles": seed_profiles()}
