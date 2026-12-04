import frappe
from frappe import _
from frappe.model.document import Document

MARKETING = ("Advertising", "Promotion")


class HSKCostEntry(Document):
	def validate(self):
		if (self.amount or 0) < 0:
			frappe.throw(_("Amount must not be negative"))
		is_marketing_activity = self.activity in MARKETING
		if self.cost_type == "Marketing" and not is_marketing_activity:
			frappe.throw(_("Marketing cost must use activity Advertising or Promotion"))
		if self.cost_type == "Operations" and is_marketing_activity:
			frappe.throw(_("Operations cost cannot use activity Advertising or Promotion"))
