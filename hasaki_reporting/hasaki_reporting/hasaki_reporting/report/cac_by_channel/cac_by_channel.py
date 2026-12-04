import frappe
from frappe import _
from frappe.utils import flt, getdate

from hasaki_reporting.hasaki_reporting.costing import cost_conditions


def execute(filters=None):
	f = frappe._dict(filters or {})
	columns = [
		{"label": _("Channel"), "fieldname": "channel", "fieldtype": "Data", "width": 150},
		{"label": _("Marketing Cost"), "fieldname": "marketing_cost", "fieldtype": "Currency", "options": "VND", "width": 160},
		{"label": _("New Customers"), "fieldname": "new_customers", "fieldtype": "Int", "width": 130},
		{"label": _("CAC"), "fieldname": "cac", "fieldtype": "Currency", "options": "VND", "width": 150},
	]

	# New customer = customer whose first non-cancelled order falls in the period,
	# attributed to the channel of that first order.
	orders = frappe.db.sql(
		"""SELECT customer, order_date, source_channel FROM `tabHSK Order`
		WHERE status != 'Cancelled' AND customer IS NOT NULL AND customer != ''
		ORDER BY order_date ASC, creation ASC""",
		as_dict=True,
	)
	first = {}
	for o in orders:
		first.setdefault(o.customer, o)

	new_by_channel = {}
	for o in first.values():
		d = getdate(o.order_date)
		if f.get("from_date") and d < getdate(f.from_date):
			continue
		if f.get("to_date") and d > getdate(f.to_date):
			continue
		ch = o.source_channel or "Unknown"
		new_by_channel[ch] = new_by_channel.get(ch, 0) + 1

	cond, vals = cost_conditions(f, "Marketing")
	costs = frappe.db.sql(
		f"""SELECT IFNULL(NULLIF(channel, ''), 'Unallocated') AS ch, SUM(amount) AS amt
		FROM `tabHSK Cost Entry` WHERE {cond} GROUP BY ch""",
		vals,
		as_dict=True,
	)
	cost_by_channel = {c.ch: flt(c.amt) for c in costs}

	data = []
	total_cost = total_new = 0
	for ch in sorted(set(cost_by_channel) | set(new_by_channel)):
		cost = cost_by_channel.get(ch, 0)
		new = new_by_channel.get(ch, 0)
		total_cost += cost
		total_new += new
		data.append({"channel": ch, "marketing_cost": cost, "new_customers": new,
			"cac": cost / new if new else None})
	data.append({"channel": _("Total"), "marketing_cost": total_cost, "new_customers": total_new,
		"cac": total_cost / total_new if total_new else None})

	body = [r for r in data[:-1] if r["cac"] is not None]
	chart = {
		"data": {
			"labels": [r["channel"] for r in body],
			"datasets": [{"name": _("CAC"), "values": [r["cac"] for r in body]}],
		},
		"type": "bar",
	}
	return columns, data, None, chart
