"""Idempotent demo login and linked sample, only on installer-owned demo sites."""
import json
import os
import secrets
from pathlib import Path
import frappe


def ensure():
    if frappe.local.site == 'crm.localhost' or not frappe.conf.get('hasaki_handoff_demo_site'):
        frappe.throw('Demo bootstrap requires an isolated installer-owned site.')
    from hasaki_social_inbox import services as s
    email = 'demo@hasaki.example'
    credentials = Path(frappe.get_site_path('private', 'hasaki_demo_login.json'))
    new_user = not frappe.db.exists('User', email)
    password = None
    if new_user:
        if credentials.exists():
            frappe.throw('Unmatched private demo login file. Review before retry; setup will not overwrite it.')
        password = os.environ.get('HASAKI_DEMO_PASSWORD') or secrets.token_urlsafe(32)
        if len(password) < 20 or password.startswith('CHANGE_ME'):
            frappe.throw('Generate a private demo password before setup.')
        frappe.get_doc({'doctype': 'User', 'email': email, 'first_name': 'Hasaki Demo', 'enabled': 1,
                        'send_welcome_email': 0, 'user_type': 'System User', 'crm_availability': 'Available',
                        'roles': [{'role': 'Sales Manager'}, {'role': 'CSKH Hasaki'}]}).insert(ignore_permissions=True)
        from frappe.utils.password import update_password
        update_password(email, password, logout_all_sessions=False)
    name = s.key('Demo', 'demo-facebook', 'demo-customer')
    if not frappe.db.exists(s.CONVERSATION, name):
        frappe.throw('Seed the demo conversation first.')
    doc = frappe.get_doc(s.CONVERSATION, name)
    # Never relink a sample someone has already edited/linked.
    if not doc.customer and not doc.lead and not doc.deal:
        contact = frappe.get_doc({'doctype': 'Contact', 'first_name': 'TEST - DEMO Social Customer'}).insert(ignore_permissions=True)
        lead = frappe.get_doc({'doctype': 'CRM Lead', 'first_name': 'TEST - DEMO Social Customer',
                               'source': 'Facebook', 'lead_owner': email}).insert(ignore_permissions=True)
        from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal
        deal = convert_to_deal(lead.name, existing_contact=contact.name, if_converted='Return Existing')
        doc.customer, doc.lead, doc.deal, doc.assigned_to = contact.name, lead.name, deal, email
        s.internal(doc).save(ignore_permissions=True)
    if new_user:
        # Write only after CRM validation; remove only our newly created file if commit fails.
        fd = os.open(credentials, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump({'user': email, 'password': password}, stream)
            frappe.db.commit()
        except Exception:
            credentials.unlink(missing_ok=True)
            raise
    else:
        frappe.db.commit()
    return {'demo_user': email, 'private_login_file': 'private/hasaki_demo_login.json' if credentials.is_file() else None, 'password_reset': False, 'credentials_returned': False}
