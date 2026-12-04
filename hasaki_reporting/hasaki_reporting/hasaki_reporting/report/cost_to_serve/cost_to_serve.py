import frappe
from frappe import _
from frappe.utils import flt

from hasaki_reporting.hasaki_reporting.costing import activity_costs, order_conditions, total_orders


def execute(filters=None):
	f = frappe._dict(filters or {})
	cur = "VND"
	columns = [
		{"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Contact", "width": 170},
		{"label": _("Orders"), "fieldname": "orders", "fieldtype": "Int", "width": 80},
		{"label": _("Revenue (Paid)"), "fieldname": "revenue", "fieldtype": "Currency", "options": cur, "width": 140},
		{"label": _("Gross Profit (Paid)"), "fieldname": "gross_profit", "fieldtype": "Currency", "options": cur, "width": 150},
		{"label": _("Cost to Serve"), "fieldname": "cts", "fieldtype": "Currency", "options": cur, "width": 140},
		{"label": _("Net Profit"), "fieldname": "net_profit", "fieldtype": "Currency", "options": cur, "width": 140},
		{"label": _("CTS % of Revenue"), "fieldname": "cts_pct", "fieldtype": "Percent", "width": 130},
	]

	# ABC: operations cost per order = total operations cost / all non-cancelled orders in period.
	ops_total = sum(flt(r.amount) for r in activity_costs(f, "Operations"))
	n_orders = total_orders(f)
	rate = ops_total / n_orders if n_orders else 0

	cond, vals = order_conditions(f, require_customer=True)
	rows = frappe.db.sql(
		f"""SELECT o.customer,
			COUNT(DISTINCT o.name) AS orders,
			SUM(CASE WHEN o.payment_status = 'Paid' THEN i.line_total ELSE 0 END) AS revenue,
			SUM(CASE WHEN o.payment_status = 'Paid' THEN i.qty * i.cost_price ELSE 0 END) AS cogs
		FROM `tabHSK Order` o
		LEFT JOIN `tabHSK Order Item` i ON i.parent = o.name AND i.parenttype = 'HSK Order'
		WHERE {cond}
		GROUP BY o.customer""",
		vals,
		as_dict=True,
	)

	data = []
	for r in rows:
		revenue, cogs = flt(r.revenue), flt(r.cogs)
		gp = revenue - cogs
		cts = rate * r.orders
		data.append({
			"customer": r.customer, "orders": r.orders, "revenue": revenue,
			"gross_profit": gp, "cts": cts, "net_profit": gp - cts,
			"cts_pct": cts / revenue * 100 if revenue else None,
		})
	data.sort(key=lambda d: d["net_profit"], reverse=True)

	top = data[:10]
	chart = {
		"data": {
			"labels": [d["customer"] for d in top],
			"datasets": [
				{"name": _("Gross Profit"), "values": [d["gross_profit"] for d in top]},
				{"name": _("Cost to Serve"), "values": [d["cts"] for d in top]},
			],
		},
		"type": "bar",
	} if top else None
	return columns, data, None, chart
