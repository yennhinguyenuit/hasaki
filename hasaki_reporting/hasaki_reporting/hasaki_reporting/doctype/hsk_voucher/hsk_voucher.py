import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime


class HSKVoucher(Document):
	def before_naming(self):
		if not self.voucher_code:
			prefix = "BDAY" if self.voucher_type == "Birthday" else "VCH"
			year = getdate(self.valid_from).year if self.valid_from else getdate().year
			self.voucher_code = f"{prefix}{year}-{frappe.generate_hash(length=6).upper()}"

	def validate(self):
		if self.valid_from and self.valid_until and getdate(self.valid_until) < getdate(self.valid_from):
			frappe.throw(_("Valid Until must not be before Valid From"))
		if (self.discount_value or 0) <= 0:
			frappe.throw(_("Discount Value must be greater than 0"))
		if self.discount_type == "Percent" and self.discount_value > 100:
			frappe.throw(_("Percent discount cannot exceed 100"))
		if self.voucher_type == "Birthday":
			self.birthday_year = getdate(self.valid_from).year
			clash = frappe.db.exists("HSK Voucher", {
				"customer": self.customer, "voucher_type": "Birthday",
				"birthday_year": self.birthday_year, "status": ["!=", "Revoked"],
				"name": ["!=", self.name],
			})
			if clash:
				frappe.throw(_("Customer already has a birthday voucher for {0}: {1}").format(self.birthday_year, clash))
		if not self.issued_on:
			self.issued_on = now_datetime()
