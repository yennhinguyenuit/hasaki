import frappe
from frappe.utils import cint


def order_conditions(f, require_customer=False):
	cond = ["o.status != 'Cancelled'"]
	vals = {}
	if require_customer:
		cond += ["o.customer IS NOT NULL", "o.customer != ''"]
	if f.get("from_date"):
		cond.append("DATE(o.order_date) >= %(from_date)s")
		vals["from_date"] = f.from_date
	if f.get("to_date"):
		cond.append("DATE(o.order_date) <= %(to_date)s")
		vals["to_date"] = f.to_date
	return " AND ".join(cond), vals


def cost_conditions(f, cost_type):
	cond = ["cost_type = %(cost_type)s"]
	vals = {"cost_type": cost_type}
	if f.get("from_date"):
		cond.append("posting_date >= %(from_date)s")
		vals["from_date"] = f.from_date
	if f.get("to_date"):
		cond.append("posting_date <= %(to_date)s")
		vals["to_date"] = f.to_date
	return " AND ".join(cond), vals


def activity_costs(f, cost_type="Operations"):
	cond, vals = cost_conditions(f, cost_type)
	return frappe.db.sql(
		f"""SELECT activity, SUM(amount) AS amount
		FROM `tabHSK Cost Entry` WHERE {cond}
		GROUP BY activity ORDER BY amount DESC""",
		vals,
		as_dict=True,
	)


def total_orders(f):
	cond, vals = order_conditions(f)
	return cint(frappe.db.sql(f"SELECT COUNT(*) FROM `tabHSK Order` o WHERE {cond}", vals)[0][0])
