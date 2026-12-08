"""Six independent synthetic entry points; never enroll old production records."""
import frappe
from hasaki_social_inbox import services as s


def seed():
    from hasaki_social_inbox import business_policy
    if business_policy.enabled():
        from hasaki_social_inbox.business_demo import prepare
        return prepare()
    if frappe.local.site == 'crm.localhost' or not frappe.conf.get('hasaki_handoff_demo_site'):
        frappe.throw('CRM02 demo scenarios require an isolated installer-owned site')
    result=[]
    for number in range(1,7):
        code='KH'+str(number).zfill(2)
        with s.inbound_transaction('Facebook'):
            row=s.ingest('Facebook','demo-facebook','crm02-demo-'+code,'crm02-demo-'+code,'crm02-demo-initial-'+code,
                'TEST - DEMO CRM02 '+code+': Tôi cần tư vấn sản phẩm.',demo=True)
            doc=frappe.get_doc(s.CONVERSATION,row['conversation'])
            if not doc.assigned_to:
                doc.assigned_to='marketing.crm02@hasaki.example'
                s.internal(doc).save(ignore_permissions=True)
            result.append({'scenario':code,'conversation':doc.name,'new':row['created']})
    return {'scenarios':result,'real_provider_called':False,'production_changed':False}
