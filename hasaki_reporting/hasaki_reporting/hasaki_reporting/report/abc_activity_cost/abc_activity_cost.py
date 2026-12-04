import frappe
from frappe import _
from frappe.utils import flt

from hasaki_reporting.hasaki_reporting.costing import activity_costs, total_orders


def execute(filters=None):
	f = frappe._dict(filters or {})
	columns = [
		{"label": _("Activity"), "fieldname": "activity", "fieldtype": "Data", "width": 180},
		{"label": _("Cost Driver"), "fieldname": "driver", "fieldtype": "Data", "width": 160},
		{"label": _("Total Cost"), "fieldname": "total_cost", "fieldtype": "Currency", "options": "VND", "width": 150},
		{"label": _("Driver Volume"), "fieldname": "volume", "fieldtype": "Int", "width": 130},
		{"label": _("Cost per Driver Unit"), "fieldname": "rate", "fieldtype": "Currency", "options": "VND", "width": 170},
		{"label": _("Share %"), "fieldname": "share", "fieldtype": "Percent", "width": 100},
	]
	orders = total_orders(f)
	rows = activity_costs(f, "Operations")
	grand = sum(flt(r.amount) for r in rows)
	data = []
	for r in rows:
		amt = flt(r.amount)
		data.append({
			"activity": r.activity,
			"driver": _("Orders (not cancelled)"),
			"total_cost": amt,
			"volume": orders,
			"rate": amt / orders if orders else None,
			"share": amt / grand * 100 if grand else 0,
		})
	if data:
		data.append({"activity": _("Total"), "driver": "", "total_cost": grand, "volume": orders,
			"rate": grand / orders if orders else None, "share": 100})
	chart = {
		"data": {"labels": [r["activity"] for r in data[:-1]],
			"datasets": [{"name": _("Total Cost"), "values": [r["total_cost"] for r in data[:-1]]}]},
		"type": "donut",
	} if data else None
	return columns, data, None, chart
