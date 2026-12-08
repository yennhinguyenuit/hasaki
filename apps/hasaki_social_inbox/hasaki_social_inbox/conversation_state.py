"""Conversation lifecycle derived from its current CRM02 journey, not KPI rendering."""
import frappe
from hasaki_social_inbox import crm02 as b,services as s,social_flow as flow


def expected(doc):
    if not flow.enabled() or not doc.lead:return None
    value=b.case(doc.lead)
    if not value or value.get('conversation')!=doc.name:return None
    phase=value.get('phase')
    if value.get('aftercare_order'):
        order=frappe.get_doc('HSK Order',value['aftercare_order'])
        if order.lead==doc.lead and order.status=='Completed' and b.complete_conditions(order):
            task=value.get('aftercare_task');meta=b.task_metadata(task) if task else None
            if meta and meta.get('order')==order.name and meta.get('outcome') and frappe.db.get_value('CRM Task',task,'status')=='Done':return 'Closed'
            return 'Resolved'
    if doc.deal and frappe.db.get_value('CRM Deal',doc.deal,'status')=='Lost':return 'Closed'
    lead_status=frappe.db.get_value('CRM Lead',doc.lead,'status')
    if lead_status in ('Unqualified','Junk','Lost'):return 'Closed'
    if phase=='Closed':return 'Closed'
    if phase in ('Waiting','Follow-up Due','Nurture'):return 'Pending'
    if phase=='Aftercare':return 'Resolved'
    if phase in ('Consulting','Converted') or value.get('intake_accepted'):return 'Open'
    return 'New'


def sync(conversation):
    if not flow.enabled() or not frappe.db.exists(s.CONVERSATION,conversation):return None
    doc=frappe.get_doc(s.CONVERSATION,conversation)
    state=expected(doc)
    if state and state!=doc.status:
        # A status projection must not invalidate an in-flight parent document's
        # optimistic timestamp (e.g. intake/checkout saves the same conversation).
        frappe.db.set_value(s.CONVERSATION,doc.name,'status',state,update_modified=False)
        doc.status=state
        from hasaki_social_inbox.realtime import changed
        changed(doc)
    return state


def document_changed(doc,method=None):
    if not flow.enabled() or frappe.flags.in_install or frappe.flags.in_migrate:return
    if doc.doctype=='HSK Order' and not flow.record(doc.name):return
    field='lead' if doc.doctype=='CRM Lead' else 'deal' if doc.doctype=='CRM Deal' else 'lead'
    reference=doc.name if doc.doctype in ('CRM Lead','CRM Deal') else doc.lead
    if reference:
        for name in frappe.get_all(s.CONVERSATION,filters={field:reference},pluck='name'):sync(name)


def inbound_received(conversation):
    doc=frappe.get_doc(s.CONVERSATION,conversation)
    value=b.case(doc.lead) if doc.lead else None
    if value and value.get('phase')=='Nurture' and not frappe.db.get_value('CRM Lead',doc.lead,'converted'):
        value.update(phase='Consulting',wait_until=None,cycle=None,followups=0,reminded_at=None)
        b.save_case(value)
    return sync(conversation)


def reconcile():
    """Idempotent migration: business rules above; no messages or transactions."""
    if not flow.enabled():return {'updated':0}
    updated=0
    for row in frappe.get_all(s.CONVERSATION,fields=['name','status']):
        state=sync(row.name)
        updated+=bool(state and state!=row.status)
    return {'updated':updated}


def transactional_delivery_allowed(doc):
    """Only an existing signed Paid/Completed outbox item in its own journey.

    A caller cannot set this request-local flag over HTTP. Closed history remains
    readable; arbitrary staff sends are still rejected.
    """
    key=frappe.flags.get('hsk_transactional_notice')
    if frappe.session.user!='Administrator' or not key:return False
    value=b.read_record('FlowNotice',key)
    if not value or value.get('conversation')!=doc.name or value.get('event') not in ('paid','completed') or not value.get('order'):return False
    order=frappe.get_doc('HSK Order',value['order'])
    return order.lead==doc.lead and order.payment_status=='Paid' and (value['event']=='paid' or order.status=='Completed')


def journey_references(doc):
    """Signed links inside one already-authorized conversation; no peer data."""
    import json,re
    from html import unescape
    result=[{'lead':doc.get('lead'),'deal':doc.get('deal')}]
    for row in frappe.get_all('Comment',filters={'reference_doctype':s.CONVERSATION,'reference_name':doc.name,'subject':'HSK CRM02 PreviousJourney'},fields=['content'],page_length=100):
        match=re.fullmatch(r'<pre>(.*?)</pre>',row.content,re.S)
        raw=json.loads(unescape(match.group(1))) if match else {}
        if not raw.get('key'):continue
        value=b.read_record('PreviousJourney',raw['key'])
        if value and value.get('conversation')==doc.name:
            result.append({'lead':value.get('lead'),'deal':value.get('deal')})
    return result
