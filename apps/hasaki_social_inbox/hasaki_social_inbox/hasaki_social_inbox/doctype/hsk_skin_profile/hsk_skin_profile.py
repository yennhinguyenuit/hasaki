import frappe
from decimal import Decimal
from frappe.model.document import Document
from frappe.utils import now_datetime
from hasaki_social_inbox import crm02


class HSKSkinProfile(Document):
    def before_insert(self):
        self.profile_key = crm02.identifier('Skin', self.lead)

    def validate(self):
        if not self.consent:
            frappe.throw('Customer consent is required to store a skin profile; consultation can continue without one')
        lead = frappe.get_doc('CRM Lead', self.lead)
        lead.check_permission('read')
        if not crm02.case(self.lead):
            frappe.throw('Skin Profile requires a CRM02 consultation')
        if self.conversation:
            from hasaki_social_inbox import services as s
            doc = s.get_conversation('Facebook', self.conversation)
            if (doc.lead, doc.customer or None, doc.deal or None) != (self.lead, self.customer or None, self.deal or None):
                frappe.throw('Skin Profile links must match the verified consultation')
        if self.deal and frappe.db.get_value('CRM Deal', self.deal, 'lead') != self.lead:
            frappe.throw('Skin Profile Deal belongs to another Lead')
        previous = self.get_doc_before_save()
        if previous and previous.lead != self.lead:
            frappe.throw('The Skin Profile Lead cannot be changed')
        budget = Decimal(str(self.budget or 0))
        if not budget.is_finite() or budget < 0:
            frappe.throw('Consultation budget cannot be negative')
        for field in ('skin_condition', 'needs', 'notes', 'allergies'):
            if len(self.get(field) or '') > 2000:
                frappe.throw('Skin Profile text is too long')
        self.profile_key = crm02.identifier('Skin', self.lead)
        self.consultant = frappe.session.user
        self.updated_at = now_datetime()
        if not previous:
            self.consent_at = now_datetime()
