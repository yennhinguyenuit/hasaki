"""Extend the installed native rule only for CRM02; native ToDo writes owners."""
from frappe.automation.doctype.assignment_rule.assignment_rule import AssignmentRule
from hasaki_social_inbox import crm02


class CRM02AssignmentRule(AssignmentRule):
    def apply_assign(self, doc):
        value = crm02.case(doc.get('name')) if doc.get('doctype') == 'CRM Lead' else None
        from hasaki_social_inbox.social_roles import route_assignment
        routed = route_assignment(self, value, doc)
        if routed is not None: return routed
        if not value:
            if self.name == 'Hasaki CRM02 Intake Assignment': return False
            return super().apply_assign(doc)
        from hasaki_social_inbox import business_policy
        if business_policy.enabled() and not value.get('intake_accepted'):
            return False
        if not value.get('ack_at'):
            return False
        if doc.get('converted') or doc.get('status') != 'New':
            return False
        eligible = set(crm02.users_for_rule(self))
        if business_policy.enabled():eligible={u for u in eligible if business_policy.persona(u)=='care'}
        requested = value.get('requested_owner')
        if requested:
            eligible.intersection_update({requested})
        if not eligible:
            return False
        original = self.users
        try:
            self.users = [r for r in original if r.user in eligible]
            return super().apply_assign(doc)
        finally:
            self.users = original
