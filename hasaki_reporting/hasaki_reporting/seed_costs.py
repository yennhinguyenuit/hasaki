"""Seed SIMULATED cost entries (is_demo=1). Run once:
bench --site crm.localhost execute hasaki_reporting.seed_costs.seed
Assumptions are placeholders until the team provides real cost data."""
import random
from datetime import timedelta

import frappe
from frappe.utils import getdate

ASSUMPTIONS = {
	"Advertising WooCommerce / week (VND)": 6_000_000,
	"Promotion POS / week (VND)": 2_000_000,
	"Order Processing per order (VND)": 15_000,
	"Shipping per WooCommerce order (VND)": 30_000,
	"Payment Processing per order (VND)": 5_000,
	"Customer Support / week (VND)": 1_000_000,
}
NOTE = "DEMO - gia lap theo gia dinh, khong phai chi phi that"


def seed():
	if frappe.db.exists("HSK Cost Entry", {"is_demo": 1}):
		return {"skipped": True, "reason": "demo cost entries already exist"}

	rows = frappe.db.sql(
		"""SELECT DATE(order_date) AS d, source_channel AS ch, COUNT(*) AS n
		FROM `tabHSK Order` WHERE status != 'Cancelled' GROUP BY d, ch""",
		as_dict=True,
	)
	if not rows:
		return {"skipped": True, "reason": "no orders"}

	weeks = {}
	for r in rows:
		d = getdate(r.d)
		w = d - timedelta(days=d.weekday())
		bucket = weeks.setdefault(w, {"all": 0, "woo": 0})
		bucket["all"] += r.n
		if r.ch == "WooCommerce":
			bucket["woo"] += r.n

	rnd = random.Random(20261127)
	count = 0
	total = {"Marketing": 0, "Operations": 0}

	def add(w, cost_type, activity, channel, amount):
		nonlocal count
		frappe.get_doc({
			"doctype": "HSK Cost Entry", "posting_date": w, "cost_type": cost_type,
			"activity": activity, "channel": channel, "amount": round(amount),
			"is_demo": 1, "description": NOTE,
		}).insert(ignore_permissions=True)
		count += 1
		total[cost_type] += round(amount)

	for w in sorted(weeks):
		b = weeks[w]
		add(w, "Marketing", "Advertising", "WooCommerce", 6_000_000 * (0.8 + 0.4 * rnd.random()))
		add(w, "Marketing", "Promotion", "POS", 2_000_000 * (0.8 + 0.4 * rnd.random()))
		add(w, "Operations", "Order Processing", "", 15_000 * b["all"])
		add(w, "Operations", "Shipping", "", 30_000 * b["woo"])
		add(w, "Operations", "Payment Processing", "", 5_000 * b["all"])
		add(w, "Operations", "Customer Support", "", 1_000_000 * (0.9 + 0.2 * rnd.random()))

	frappe.db.commit()
	return {"entries": count, "weeks": len(weeks), "totals": total}
