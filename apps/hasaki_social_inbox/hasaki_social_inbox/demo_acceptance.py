"""Operator-approved TEST scope on an existing site; never a global demo flag.

The private grant is created by the site owner for an acceptance window. Normal
installers do not create it. Existing customer records cannot enter this scope.
"""
import json
import re
from pathlib import Path
import frappe
from frappe.utils import get_datetime, now_datetime


def read_grant():
    try:
        return json.loads(Path(frappe.get_site_path('private', 'crm02_acceptance_scope.json')).read_text())
    except (OSError, ValueError, TypeError):
        return {}


def permitted(doc):
    if doc.platform != 'Demo':
        return False
    if frappe.local.site != 'crm.localhost' and frappe.conf.get('hasaki_handoff_demo_site'):
        return True
    grant = read_grant()
    try:
        prefix = grant['peer_prefix']
        after, expiry, now = get_datetime(grant['created_after']), get_datetime(grant['expires_at']), now_datetime()
        if (grant['site'] != frappe.local.site or not re.fullmatch(r'crm02-[a-f0-9]{32}-', prefix)
                or frappe.session.user not in grant['users'] or not after <= now < expiry
                or (expiry-after).total_seconds() > 8*86400
                or doc.provider_account_id != 'demo-facebook' or doc.demo_channel != 'Facebook'
                or not doc.external_user_id.startswith(prefix) or not doc.creation or get_datetime(doc.creation) < after):
            return False
        # Every linked identity must have been created inside this TEST window.
        # A TEST name alone never authorizes modifying an old customer record.
        for dt, name in (('Contact', doc.customer), ('CRM Lead', doc.lead), ('CRM Deal', doc.deal)):
            if not name:
                continue
            row = frappe.db.get_value(dt, name, ['first_name', 'creation'], as_dict=True)
            if not row or get_datetime(row.creation) < after:
                return False
            if not str(row.first_name or '').upper().startswith(('TEST - DEMO', 'TEST – DEMO')):
                from hasaki_social_inbox import business_policy
                from hasaki_social_inbox.crm02 import read_record
                identity=read_record('DemoIdentity',dt+':'+name) if business_policy.enabled() else None
                if not identity or identity.get('platform')!='Demo' or identity.get('conversation')!=doc.name: return False
        return True
    except (KeyError, TypeError, ValueError, AttributeError):
        return False
