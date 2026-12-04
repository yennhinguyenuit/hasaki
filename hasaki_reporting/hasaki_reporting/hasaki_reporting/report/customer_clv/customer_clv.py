import frappe
from frappe import _
from frappe.utils import cint, date_diff, flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	return get_columns(), get_data(filters)


def get_columns():
	cur = "VND"
	return [
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Contact", "width": 170},
		{"label": _("Orders"), "fieldname": "orders", "fieldtype": "Int", "width": 80},
		{"label": _("Revenue"), "fieldname": "revenue", "fieldtype": "Currency", "options": cur, "width": 130},
		{"label": _("COGS"), "fieldname": "cogs", "fieldtype": "Currency", "options": cur, "width": 130},
		{"label": _("Gross Profit"), "fieldname": "gross_profit", "fieldtype": "Currency", "options": cur, "width": 130},
		{"label": _("Avg Order Value"), "fieldname": "aov", "fieldtype": "Currency", "options": cur, "width": 130},
		{"label": _("First Order"), "fieldname": "first_order", "fieldtype": "Date", "width": 100},
		{"label": _("Last Order"), "fieldname": "last_order", "fieldtype": "Date", "width": 100},
		{"label": _("Orders / Month"), "fieldname": "freq", "fieldtype": "Float", "precision": 2, "width": 110},
		{"label": _("CLV (historical)"), "fieldname": "clv_hist", "fieldtype": "Currency", "options": cur, "width": 140},
		{"label": _("CLV (predicted)"), "fieldname": "clv_pred", "fieldtype": "Currency", "options": cur, "width": 140},
	]


def get_data(f):
	cond = ["o.customer IS NOT NULL", "o.customer != ''", "o.status != 'Cancelled'"]
	vals = {}
	if f.get("from_date"):
		cond.append("DATE(o.order_date) >= %(from_date)s")
		vals["from_date"] = f.from_date
	if f.get("to_date"):
		cond.append("DATE(o.order_date) <= %(to_date)s")
		vals["to_date"] = f.to_date
	if f.get("source_channel"):
		cond.append("o.source_channel = %(source_channel)s")
		vals["source_channel"] = f.source_channel
	if f.get("payment_status"):
		cond.append("o.payment_status = %(payment_status)s")
		vals["payment_status"] = f.payment_status

	rows = frappe.db.sql(
		f"""
		SELECT o.customer,
			COUNT(DISTINCT o.name) AS orders,
			MIN(DATE(o.order_date)) AS first_order,
			MAX(DATE(o.order_date)) AS last_order,
			SUM(i.line_total) AS revenue,
			SUM(i.qty * i.cost_price) AS cogs
		FROM `tabHSK Order` o
		LEFT JOIN `tabHSK Order Item` i
			ON i.parent = o.name AND i.parenttype = 'HSK Order'
		WHERE {" AND ".join(cond)}
		GROUP BY o.customer
		ORDER BY revenue DESC
		""",
		vals,
		as_dict=True,
	)

	months = max(cint(f.get("lifetime_months")), 1)
	data = []
	for r in rows:
		revenue, cogs = flt(r.revenue), flt(r.cogs)
		profit = revenue - cogs
		span_months = max(date_diff(getdate(r.last_order), getdate(r.first_order)) / 30.0, 1.0)
		freq = r.orders / span_months
		margin_per_order = profit / r.orders if r.orders else 0
		data.append({
			"customer": r.customer,
			"orders": r.orders,
			"revenue": revenue,
			"cogs": cogs,
			"gross_profit": profit,
			"aov": revenue / r.orders if r.orders else 0,
			"first_order": r.first_order,
			"last_order": r.last_order,
			"freq": freq,
			"clv_hist": profit,
			"clv_pred": margin_per_order * freq * months,
		})
	return data
