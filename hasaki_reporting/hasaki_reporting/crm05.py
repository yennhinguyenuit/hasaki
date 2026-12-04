"""CRM05 - birthday voucher flow.
Assumed business rules (confirm with the team): members only, 10% off, capped at 100,000 VND,
min order 200,000 VND, valid 30 days from issue, one birthday voucher per customer per year."""
import frappe
from frappe import _
from frappe.utils import add_days, flt, getdate, fmt_money

PERCENT = 10
MAX_DISCOUNT = 100_000
MIN_ORDER = 200_000
VALID_DAYS = 30
TEMPLATE = "HSK Birthday Voucher"
FAKE_EMAIL_SUFFIXES = (".invalid", "@example.com", "@example.org", "@example.net")


# ---------------------------------------------------------------- scheduler jobs
def daily():
	expire_vouchers()
	scan_birthdays()


def expire_vouchers(run_date=None):
	d = getdate(run_date)
	names = frappe.get_all("HSK Voucher", filters={"status": "Active", "valid_until": ["<", d]}, pluck="name")
	for n in names:
		frappe.db.set_value("HSK Voucher", n, "status", "Expired")
	frappe.db.commit()
	return {"expired": len(names), "vouchers": names}


def scan_birthdays(run_date=None, dry_run=False):
	"""Issue birthday vouchers to loyalty members whose birthday is run_date.
	Customers without a date of birth are skipped. Safe to re-run: one voucher per customer per year."""
	d = getdate(run_date)
	pairs = [(d.month, d.day)]
	if d.month == 2 and d.day == 28 and not _is_leap(d.year):
		pairs.append((2, 29))  # Feb 29 birthdays are celebrated on Feb 28 in non-leap years

	contacts = []
	for m, dd in pairs:
		contacts += frappe.db.sql(
			"""SELECT name, first_name, full_name, email_id FROM `tabContact`
			WHERE custom_is_member = 1 AND custom_date_of_birth IS NOT NULL
			AND MONTH(custom_date_of_birth) = %s AND DAY(custom_date_of_birth) = %s""",
			(m, dd), as_dict=True)

	res = {"run_date": str(d), "dry_run": bool(dry_run), "issued": [], "skipped_already_issued": [],
		"emails": {}}
	for c in contacts:
		if frappe.db.exists("HSK Voucher", {"customer": c.name, "voucher_type": "Birthday",
				"birthday_year": d.year, "status": ["!=", "Revoked"]}):
			res["skipped_already_issued"].append(c.name)
			continue
		if dry_run:
			res["issued"].append({"customer": c.name, "would_expire": str(add_days(d, VALID_DAYS))})
			continue
		v = frappe.get_doc({
			"doctype": "HSK Voucher", "customer": c.name, "voucher_type": "Birthday",
			"discount_type": "Percent", "discount_value": PERCENT, "max_discount": MAX_DISCOUNT,
			"min_order_value": MIN_ORDER, "valid_from": d, "valid_until": add_days(d, VALID_DAYS),
			"remarks": "Auto: birthday scan",
		}).insert(ignore_permissions=True)
		res["issued"].append(v.name)
		res["emails"][v.name] = _send_email(v, c)
	if not dry_run:
		frappe.db.commit()
	return res


def _is_leap(y):
	return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)


def _send_email(voucher, contact):
	"""Disabled unless site_config has hasaki_send_voucher_email = 1. Never mails fake/missing addresses."""
	if not frappe.conf.get("hasaki_send_voucher_email"):
		return "disabled"
	email = (contact.email_id or "").strip().lower()
	if not email or email.endswith(FAKE_EMAIL_SUFFIXES):
		return "skipped_fake_or_missing_email"
	tpl = frappe.get_doc("Email Template", TEMPLATE)
	if voucher.discount_type == "Percent":
		discount_text = f"{int(voucher.discount_value)}%"
	else:
		discount_text = fmt_money(voucher.discount_value, currency="VND")
	ctx = {"voucher": voucher, "contact": contact, "discount_text": discount_text,
		"valid_until_text": frappe.utils.formatdate(voucher.valid_until)}
	frappe.sendmail(
		recipients=[email],
		subject=frappe.render_template(tpl.subject, ctx),
		message=frappe.render_template(tpl.response, ctx),
		reference_doctype="HSK Voucher", reference_name=voucher.name,
	)
	voucher.db_set("email_sent", 1)
	return "queued"


# ---------------------------------------------------------------- one-time setup
def setup():
	"""Create the birthday email template (idempotent)."""
	if frappe.db.exists("Email Template", TEMPLATE):
		return {"email_template": "exists"}
	body = (
		"<p>Xin chào {{ contact.full_name or contact.first_name }},</p>"
		"<p>Hasaki chúc mừng sinh nhật bạn! Chúng tôi gửi tặng voucher giảm {{ discount_text }}.</p>"
		"<p>Mã voucher: <b>{{ voucher.name }}</b><br>Hạn sử dụng đến: {{ valid_until_text }}</p>"
		"<p>Chúc bạn một ngày thật vui.</p>"
	)
	frappe.get_doc({
		"doctype": "Email Template", "name": TEMPLATE,
		"subject": "Hasaki tặng bạn voucher sinh nhật {{ voucher.name }}",
		"response": body,
	}).insert(ignore_permissions=True)
	frappe.db.commit()
	return {"email_template": "created"}


# ---------------------------------------------------------------- checkout API
def _evaluate(voucher_code, customer, order_total):
	order_total = flt(order_total)
	if not voucher_code or not frappe.db.exists("HSK Voucher", voucher_code):
		return {"valid": False, "code": "NOT_FOUND"}
	v = frappe.get_doc("HSK Voucher", voucher_code)
	today_ = getdate()
	if v.status == "Used":
		return {"valid": False, "code": "ALREADY_USED"}
	if v.status == "Revoked":
		return {"valid": False, "code": "REVOKED"}
	if v.status == "Expired" or getdate(v.valid_until) < today_:
		return {"valid": False, "code": "EXPIRED"}
	if getdate(v.valid_from) > today_:
		return {"valid": False, "code": "NOT_YET_VALID"}
	if customer and v.customer != customer:
		return {"valid": False, "code": "WRONG_CUSTOMER"}
	if order_total < flt(v.min_order_value):
		return {"valid": False, "code": "BELOW_MIN_ORDER", "min_order_value": flt(v.min_order_value)}
	if v.discount_type == "Percent":
		discount = order_total * flt(v.discount_value) / 100
		if flt(v.max_discount) > 0:
			discount = min(discount, flt(v.max_discount))
	else:
		discount = flt(v.discount_value)
	discount = min(discount, order_total)
	return {"valid": True, "code": "OK", "voucher": v.name, "customer": v.customer,
		"discount": discount, "final_total": order_total - discount}


@frappe.whitelist()
def validate_voucher(voucher_code, customer=None, order_total=0):
	"""Read-only check, requires login (no guest access)."""
	frappe.has_permission("HSK Voucher", "read", throw=True)
	return _evaluate(voucher_code, customer, order_total)


@frappe.whitelist(methods=["POST"])
def redeem_voucher(voucher_code, order):
	"""Apply a voucher to an HSK Order: records usage and marks the voucher Used."""
	frappe.has_permission("HSK Voucher", "write", throw=True)
	o = frappe.db.get_value("HSK Order", order, ["customer", "grand_total"], as_dict=True)
	if not o:
		return {"valid": False, "code": "ORDER_NOT_FOUND"}
	if frappe.db.exists("HSK Voucher Usage", {"order": order}):
		return {"valid": False, "code": "ORDER_ALREADY_HAS_VOUCHER"}
	if voucher_code and frappe.db.exists("HSK Voucher", voucher_code):
		frappe.db.sql("SELECT name FROM `tabHSK Voucher` WHERE name = %s FOR UPDATE", voucher_code)
	res = _evaluate(voucher_code, o.customer, o.grand_total)
	if not res.get("valid"):
		return res
	frappe.get_doc({
		"doctype": "HSK Voucher Usage", "voucher": voucher_code, "order": order,
		"order_total": flt(o.grand_total), "discount_applied": res["discount"],
	}).insert()
	frappe.db.set_value("HSK Voucher", voucher_code, "status", "Used")
	frappe.db.commit()
	res["status"] = "Used"
	return res


# ---------------------------------------------------------------- revoke / reissue
@frappe.whitelist()
def revoke_voucher(name, reason):
	doc = frappe.get_doc("HSK Voucher", name)
	doc.check_permission("write")
	if doc.status != "Active":
		frappe.throw(_("Only Active vouchers can be revoked"))
	if not (reason or "").strip():
		frappe.throw(_("A reason is required"))
	doc.status = "Revoked"
	doc.revoked_reason = reason
	doc.save()
	return doc.name


@frappe.whitelist()
def reissue_voucher(name):
	old = frappe.get_doc("HSK Voucher", name)
	old.check_permission("write")
	if old.status not in ("Expired", "Revoked"):
		frappe.throw(_("Only Expired or Revoked vouchers can be reissued"))
	if old.status == "Expired":
		old.status = "Revoked"
		old.revoked_reason = (old.revoked_reason or "") + " Reissued."
		old.save()
	today_ = getdate()
	new = frappe.get_doc({
		"doctype": "HSK Voucher", "customer": old.customer, "voucher_type": old.voucher_type,
		"discount_type": old.discount_type, "discount_value": old.discount_value,
		"max_discount": old.max_discount, "min_order_value": old.min_order_value,
		"valid_from": today_, "valid_until": add_days(today_, VALID_DAYS),
		"reissued_from": old.name, "remarks": f"Reissued from {old.name}",
	}).insert()
	return new.name
