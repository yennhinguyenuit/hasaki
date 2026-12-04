import frappe
from frappe.model.document import Document


class HSKVoucherUsage(Document):
	def validate(self):
		if self.voucher:
			self.customer = frappe.db.get_value("HSK Voucher", self.voucher, "customer")
