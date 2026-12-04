import frappe
from hasaki_reporting.hasaki_reporting.report.customer_clv.customer_clv import execute as run_clv
from hasaki_reporting.hasaki_reporting.report.cac_by_channel.cac_by_channel import execute as run_cac
from hasaki_reporting.hasaki_reporting.report.cost_to_serve.cost_to_serve import execute as run_cts
from hasaki_reporting.hasaki_reporting.report.abc_activity_cost.abc_activity_cost import execute as run_abc

def _safe_rows(fn, filters):
    try:
        res = fn(frappe._dict(filters))
        if isinstance(res, (list, tuple)) and len(res) >= 2 and isinstance(res[1], list):
            return res[1]
    except Exception:
        pass
    return []

def _safe_count(doctype):
    try:
        if frappe.db.exists("DocType", doctype):
            return frappe.db.count(doctype)
    except Exception:
        pass
    return 0

@frappe.whitelist()
def get_cost_analytics(filters=None):
    raw = frappe.parse_json(filters) if filters else {}
    f = frappe._dict()
    if raw.get("from_date"): f["from_date"] = raw["from_date"]
    if raw.get("to_date"): f["to_date"] = raw["to_date"]
    if raw.get("channel"):
        f["channel"] = raw["channel"]
        f["source_channel"] = raw["channel"]
    if raw.get("payment_status") and raw.get("payment_status") != "All":
        f["payment_status"] = raw["payment_status"]
    f["lifetime_months"] = int(raw.get("lifetime_months") or 12)

    clv_rows = _safe_rows(run_clv, f)
    cac_rows = _safe_rows(run_cac, f)
    cts_rows = _safe_rows(run_cts, f)
    abc_rows = _safe_rows(run_abc, f)

    cts_map = {r.get("customer"): r for r in cts_rows if r.get("customer")}
    merged_customers = []
    for r in clv_rows:
        cust = r.get("customer")
        cts_info = cts_map.get(cust, {})
        merged_customers.append({
            "customer": cust,
            "orders": r.get("orders") or 0,
            "revenue": r.get("revenue") or 0,
            "cogs": r.get("cogs") or 0,
            "gross_profit": r.get("gross_profit") or 0,
            "aov": r.get("aov") or 0,
            "first_order": str(r.get("first_order") or ""),
            "last_order": str(r.get("last_order") or ""),
            "freq": r.get("freq") or 0,
            "clv_hist": r.get("clv_hist") or 0,
            "clv_pred": r.get("clv_pred") or 0,
            "cts": cts_info.get("cts") or 0,
            "net_profit": cts_info.get("net_profit") if "net_profit" in cts_info else (r.get("gross_profit") or 0),
            "cts_pct": cts_info.get("cts_pct") or 0,
        })

    conds, vals = ["posting_date IS NOT NULL"], {}
    if f.get("from_date"): conds.append("posting_date >= %(from_date)s"); vals["from_date"] = f["from_date"]
    if f.get("to_date"): conds.append("posting_date <= %(to_date)s"); vals["to_date"] = f["to_date"]
    if f.get("channel"): conds.append("channel = %(channel)s"); vals["channel"] = f["channel"]

    monthly_raw = frappe.db.sql(f"""
        SELECT LEFT(posting_date, 7) AS month, cost_type, SUM(amount) AS total
        FROM `tabHSK Cost Entry`
        WHERE {" AND ".join(conds)}
        GROUP BY LEFT(posting_date, 7), cost_type
        ORDER BY month ASC
    """, vals, as_dict=True)

    month_bucket = {}
    for row in monthly_raw:
        m = row["month"]
        if m not in month_bucket: month_bucket[m] = {"month": m, "Marketing": 0, "Operations": 0}
        if row["cost_type"] in ("Marketing", "Operations"):
            month_bucket[m][row["cost_type"]] = float(row["total"] or 0)
    monthly_trend = [month_bucket[k] for k in sorted(month_bucket.keys())]

    cost_entries = frappe.get_all(
        "HSK Cost Entry",
        filters={"channel": f["channel"]} if f.get("channel") else {},
        fields=["name", "posting_date", "cost_type", "activity", "channel", "amount", "description"],
        order_by="posting_date desc, modified desc",
        limit=100
    )

    total_rev = sum((r.get("revenue") or 0) for r in clv_rows)
    total_cogs = sum((r.get("cogs") or 0) for r in clv_rows)
    total_gp = sum((r.get("gross_profit") or 0) for r in clv_rows)
    total_mkt = sum((r.get("marketing_cost") or 0) for r in cac_rows)
    total_new = sum((r.get("new_customers") or 0) for r in cac_rows)
    total_abc = sum((r.get("total_cost") or 0) for r in abc_rows)
    total_cts = sum((r.get("cts") or 0) for r in cts_rows)
    total_net = sum((r.get("net_profit") or 0) for r in cts_rows)

    return {
        "kpis": {
            "total_revenue": total_rev,
            "total_cogs": total_cogs,
            "total_gross_profit": total_gp,
            "total_marketing": total_mkt,
            "total_abc": total_abc,
            "total_cts": total_cts,
            "total_net_profit": total_net,
            "avg_cac": (total_mkt / total_new) if total_new else 0,
            "customer_count": len(clv_rows),
            "gross_margin_pct": (total_gp / total_rev * 100) if total_rev else 0,
            "net_margin_pct": (total_net / total_rev * 100) if total_rev else 0,
        },
        "crm_stats": {
            "leads": _safe_count("CRM Lead"),
            "deals": _safe_count("CRM Deal"),
            "contacts": _safe_count("Contact"),
            "tasks": _safe_count("CRM Task"),
        },
        "abc": abc_rows,
        "cac": cac_rows,
        "cts": cts_rows,
        "clv": clv_rows,
        "customers": merged_customers,
        "monthly_trend": monthly_trend,
        "cost_entries": cost_entries,
    }

@frappe.whitelist()
def create_cost_entry(posting_date, cost_type, activity, channel="", amount=0, description=""):
    doc = frappe.get_doc({
        "doctype": "HSK Cost Entry",
        "posting_date": posting_date,
        "cost_type": cost_type,
        "activity": activity,
        "channel": channel or "",
        "amount": float(amount or 0),
        "description": description or "",
        "is_demo": 0,
    })
    doc.insert()
    frappe.db.commit()
    return doc.as_dict()
