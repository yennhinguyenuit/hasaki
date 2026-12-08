"""Read-only inventory for the explicitly authorized 2026-11-28 TEST records."""
import json
from pathlib import Path
import frappe
from hasaki_social_inbox import commerce as c,services as s
from hasaki_social_inbox.messenger_settings import require_admin


def plan():
    require_admin()
    path=Path(frappe.get_site_path('private','crm02_controlled_test_20261128.json'))
    if not path.exists():return {'present':False,'modified_database':False}
    data=json.loads(path.read_text(encoding='utf-8'))
    doc=frappe.get_doc(s.CONVERSATION,data['conversation'])
    if doc.customer!=data['contact'] or not c.test_customer(doc.customer):
        frappe.throw('TEST Contact linkage changed; manual review required')
    records={dt:[] for dt in ('Contact','CRM Lead','CRM Deal','Comment','HSK Order','HSK Payment','HSK Message Log','CRM Task')}
    records['Contact']=[doc.customer]
    for field,dt in (('lead','CRM Lead'),('deal','CRM Deal'),('order','HSK Order'),('payment','HSK Payment'),('quote_message',s.MESSAGE),('pdf_message',s.MESSAGE)):
        if data.get(field) and frappe.db.exists(dt,data[field]):records[dt].append(data[field])
    if data.get('order'):
        order=c.linked_order(doc,data['order'])
        if not c.test_order(order):frappe.throw('Order no longer has TEST identity')
        if data.get('payment') and frappe.db.get_value('HSK Payment',data['payment'],'order')!=order.name:frappe.throw('Payment linkage changed')
    for dt,ids in list(records.items()):
        if ids:
            records['Comment']+=frappe.get_all('Comment',filters={'reference_doctype':dt,'reference_name':['in',[str(i) for i in ids]]},pluck='name')
    for kind,dt in (('lead','CRM Lead'),('deal','CRM Deal')):
        if data.get(kind):records['CRM Task']+=frappe.get_all('CRM Task',filters={'reference_doctype':dt,'reference_docname':data[kind],'description':'HSK CRM02 '+doc.name},pluck='name')
    records={dt:list(dict.fromkeys(ids)) for dt,ids in records.items()}
    return {'present':True,'test_marker':data['test_marker'],'records':records,
        'keep_original_conversation_and_non_test_messages':True,
        'private_manifest':'private/crm02_controlled_test_20261128.json',
        'original_link_fields_present':sorted(data.get('original_conversation_fields',{})),
        'owner_confirmed_pdf':bool(data.get('phone_pdf_open_confirmed')),
        'modified_database':False,'deleted_records':0}
