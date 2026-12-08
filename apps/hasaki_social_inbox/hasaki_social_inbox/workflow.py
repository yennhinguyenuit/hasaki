"""Explicit CRM02 staff actions on existing CRM documents, without schema changes.

No webhook calls this module. Every mutation checks the conversation plus native
document permissions, runs in one serialized transaction and leaves native history.
Demo CRM writes require an isolated installer-owned site. Provider sends stay in services.
"""
import hashlib
import json
import re
import time
from decimal import Decimal
from html import escape, unescape

import frappe
from frappe.core.doctype.comment.comment import get_document_comments
from frappe.utils import get_datetime, now_datetime
from hasaki_social_inbox import commerce as c, services as s
from hasaki_social_inbox.permissions import app_permission, manager


def active(conversation, channel, write=False):
    doc = c.context(conversation, lock=write, channel=channel)
    if write and doc.platform == 'Demo':
        s.enabled_demo()
        from hasaki_social_inbox.demo_acceptance import permitted
        if not permitted(doc):
            c.fail('Demo CRM writes require an isolated site or an operator-approved TEST scope')
    return doc


def target(doc, kind=None, permission='read'):
    kind = kind or ('deal' if doc.deal else 'lead')
    if kind not in ('lead','deal') or not doc.get(kind):
        c.fail('Link the required CRM record first')
    value = frappe.get_doc('CRM Deal' if kind == 'deal' else 'CRM Lead', doc.get(kind),for_update=permission=='write')
    value.check_permission(permission)
    return value


def document_version(doc):
    # Native CRM enqueues a timestamp-only update after a Comment. Bind all
    # persisted fields and child rows except that parent timestamp. This is a
    # concurrency token, not an exclusion from the preservation audit.
    def columns(row,skip=()):
        return {f:row.get(f) for f in frappe.db.get_table_columns(row.doctype) if f not in skip}
    data={'doctype':doc.doctype,'columns':columns(doc,('modified',)),
        'children':{f.fieldname:[columns(r) for r in (doc.get(f.fieldname) or [])] for f in doc.meta.get_table_fields()}}
    return c.signature(json.loads(json.dumps(data,default=str,sort_keys=True)),0)


def check_version(doc, modified, version=''):
    if modified and str(get_datetime(doc.modified)) == str(get_datetime(modified)):return
    if version and __import__('hmac').compare_digest(str(version),document_version(doc)):return
    c.fail('CRM record changed. Refresh and review before saving')


def request_key(doc, action, request_id):
    if not isinstance(request_id,str) or not re.fullmatch(r'[A-Za-z0-9-]{16,64}',request_id):
        c.fail('Invalid request ID')
    return 'hsk-'+hashlib.sha256((doc.name+':'+action+':'+request_id).encode()).hexdigest()[:48]


def eligible_users():
    from hasaki_social_inbox import social_roles
    if social_roles.enabled(): return social_roles.available_sales()
    # Reuse the group's rule membership and User availability, without rotating
    # last_user or changing the shared rule. Native Lead owner assignment creates
    # the ToDo before generic Assignment Rule runs, preventing an extra rotation.
    candidates=[]
    for name in frappe.get_all('Assignment Rule',filters={'document_type':'CRM Lead','disabled':0},pluck='name',order_by='priority desc'):
        rule=frappe.get_doc('Assignment Rule',name)
        if rule.is_rule_not_applicable_today():continue
        candidates.extend(r.user for r in rule.users if r.user)
    return [u for u in dict.fromkeys(candidates) if app_permission(u)
        and frappe.db.get_value('User',u,'enabled')
        and frappe.db.get_value('User',u,'crm_availability') == 'Available']


def available_owner():
    users=eligible_users()
    if not users:c.fail('No enabled staff in the existing Lead assignment rule is Available. Set availability in CRM first')
    return min(users,key=lambda u:(frappe.db.count('ToDo',{'allocated_to':u,'status':'Open'}),u))


@frappe.whitelist(methods=['GET'])
def summary(conversation, channel='Facebook'):
    doc=active(conversation,channel)
    value={'lead':None,'deal':None,'tasks':[],'quotes':[],
        'email_muted':bool(frappe.conf.get('mute_emails')),
        'available_staff_count':len(eligible_users()),'can_manual_assign':manager(),
        'lead_statuses':frappe.get_all('CRM Lead Status',fields=['name','type']),
        'deal_statuses':frappe.get_all('CRM Deal Status',fields=['name','type'])}
    for kind in ('lead','deal'):
        if doc.get(kind):
            doctype='CRM Deal' if kind=='deal' else 'CRM Lead'
            # Conversation access is independent of linked CRM ownership, in
            # both the legacy and five-department flows. Never widen CRM access
            # just to render the chat sidebar.
            if not frappe.db.exists(doctype,doc.get(kind)) or not frappe.has_permission(doctype,'read',doc.get(kind)):
                continue
            row=target(doc,kind)
            value[kind]={f:row.get(f) for f in ('name','status','modified','lead_owner','deal_owner','converted','total','net_total','lost_reason','lost_notes') if row.meta.has_field(f) or f in ('name','modified')}
            # Carry the full concurrency token explicitly across the HTTP API.
            value[kind]['modified']=str(row.modified)
            value[kind]['version']=document_version(row)
            value[kind]['can_write']=bool(frappe.has_permission(row.doctype,'write',row))
    if value['lead'] or value['deal']:
        ref=target(doc,'deal' if value['deal'] else 'lead')
        value['tasks']=frappe.get_list('CRM Task',filters={'reference_doctype':ref.doctype,'reference_docname':ref.name},fields=['name','title','status','due_date','assigned_to','modified','description'],order_by='due_date',page_length=50)
        for task in value['tasks']:task['app_owned']=task.pop('description',None)=='HSK CRM02 '+doc.name
    if value['deal']:
        value['quotes']=get_document_comments('CRM Deal',doc.deal,fields=['name','creation','owner'],extra_filters=[['subject','like',quote_subject(doc)+'%']],order_by='creation desc',page_length=20)
    from hasaki_social_inbox import quotations
    value['quotes']=quotations.listing(doc)+value['quotes']
    return value


@frappe.whitelist(methods=['POST'])
def create_lead(conversation, first_name, last_name='', email='', mobile_no='', channel='Facebook',manual_owner=''):
    with s.inbound_transaction(channel):
        return _create_lead(conversation,first_name,last_name,email,mobile_no,channel,manual_owner)


def _create_lead(conversation,first_name,last_name='',email='',mobile_no='',channel='Facebook',manual_owner=''):
    doc=active(conversation,channel,True)
    if doc.lead:
        value=target(doc,'lead');return {'lead':value.name,'duplicate':True}
    if doc.deal:c.fail('Link the existing Deal Lead instead of creating another Lead')
    if not frappe.has_permission('CRM Lead','create'):frappe.throw('Lead create permission required',frappe.PermissionError)
    first_name=s.text(first_name,100).strip()
    for value,maximum in ((last_name,100),(email,140),(mobile_no,30)):
        if not isinstance(value,str) or len(value)>maximum:c.fail('Invalid customer details')
    # Identity collisions require staff resolution; never auto-merge by phone/email.
    for field,value in (('email',email),('mobile_no',mobile_no)):
        if value and frappe.db.exists('CRM Lead',{field:value}):c.fail('A Lead already has this contact detail. Verify and link it first')
    from hasaki_social_inbox import crm02
    if manual_owner:
        if not manager():frappe.throw('Manager permission required for manual assignment',frappe.PermissionError)
        if manual_owner not in eligible_users():c.fail('Manual owner must be Available in the existing assignment rule')
    ack=crm02.acknowledge_conversation(doc)
    lead=frappe.get_doc({'doctype':'CRM Lead','first_name':first_name,'last_name':last_name,
        'email':email or None,'mobile_no':mobile_no or None,'source':'Facebook','status':'New'})
    lead.flags.crm02_conversation=doc.name
    lead.flags.crm02_ack=ack
    lead.flags.crm02_requested_owner=manual_owner or None
    lead.insert()
    lead.reload();doc.reload()
    return {'lead':lead.name,'assigned_to':lead.lead_owner,'assignment_mode':'Queued' if not lead.lead_owner else 'Available','duplicate':False}


@frappe.whitelist(methods=['POST'])
def convert_lead(conversation, identity_confirmed=0, channel='Facebook'):
    with s.inbound_transaction(channel):return _convert_lead(conversation,identity_confirmed,channel)


def _convert_lead(conversation,identity_confirmed=0,channel='Facebook'):
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled() and not policy.technical() and frappe.flags.get('hsk_qualify_conversation')!=conversation:
        frappe.throw('Sử dụng hành động xác nhận đủ điều kiện và bàn giao Kinh doanh.',frappe.PermissionError)
    doc=active(conversation,channel,True)
    c.verified_customer(doc,identity_confirmed,require_order_permission=False)
    lead=target(doc,'lead','write')
    if not frappe.has_permission('CRM Deal','create'):frappe.throw('Deal create permission required',frappe.PermissionError)
    if doc.deal:
        deal=target(doc,'deal')
        if deal.lead != lead.name:c.fail('Lead and Deal do not match')
        return {'deal':deal.name,'duplicate':True}
    organization=None
    if lead.organization:
        organization=frappe.db.exists('CRM Organization',{'organization_name':lead.organization})
        if not organization:c.fail('Resolve the existing Organization before conversion; this operation does not create masters')
        frappe.get_doc('CRM Organization',organization).check_permission('read')
    from crm.fcrm.doctype.crm_lead.crm_lead import convert_to_deal
    name=convert_to_deal(lead.name,existing_contact=doc.customer,existing_organization=organization,if_converted='Return Existing')
    deal=frappe.get_doc('CRM Deal',name);deal.check_permission('read')
    contacts={r.contact for r in deal.contacts}
    if doc.customer not in contacts and deal.get('contact') != doc.customer:c.fail('Existing Deal Contact mismatch')
    # CRM02 Deal hooks may already have linked this conversation during native
    # conversion. Refresh before saving; retain Frappe's concurrency validation.
    doc.reload()
    if doc.deal != name:
        doc.deal=name;s.internal(doc).save(ignore_permissions=True)
    from hasaki_social_inbox.crm02 import converted_links
    converted_links(lead.name,name)
    return {'deal':name,'duplicate':False}


@frappe.whitelist(methods=['POST'])
def set_stage(conversation, kind, status, modified, lost_reason='', lost_notes='', channel='Facebook',version=''):
    with s.inbound_transaction(channel):return _set_stage(conversation,kind,status,modified,lost_reason,lost_notes,channel,version)


def _set_stage(conversation,kind,status,modified,lost_reason='',lost_notes='',channel='Facebook',version=''):
    doc=active(conversation,channel,True);value=target(doc,kind,'write');check_version(value,modified,version)
    master='CRM Lead Status' if kind=='lead' else 'CRM Deal Status'
    if not frappe.db.exists(master,status):c.fail('Status is not in the team pipeline')
    if kind=='lead' and status in ('Qualified','Converted'):
        c.fail('Use verified native Lead conversion for qualified Leads')
    value.status=status
    value.lost_reason=lost_reason or None;value.lost_notes=lost_notes or None
    value.save()
    return {'name':value.name,'status':value.status,'modified':str(value.modified)}


@frappe.whitelist(methods=['POST'])
def add_note(conversation, note, request_id, channel='Facebook'):
    with s.inbound_transaction(channel):return _add_note(conversation,note,request_id,channel)


def _add_note(conversation,note,request_id,channel='Facebook'):
    doc=active(conversation,channel,True);value=target(doc,permission='write')
    note=s.text(note,4000).strip();name=request_key(doc,'note',request_id)
    content='<p>'+escape(note).replace('\n','<br>')+'</p>'
    if frappe.db.exists('Comment',name):
        old=frappe.get_doc('Comment',name)
        if old.reference_doctype!=value.doctype or old.reference_name!=value.name or old.content!=content:c.fail('Request ID reused with different note')
        return {'name':name,'duplicate':True}
    comment=frappe.get_doc({'doctype':'Comment','name':name,'comment_type':'Comment','subject':'HSK CRM02 '+doc.name,
        'reference_doctype':value.doctype,'reference_name':value.name,'content':content})
    comment.flags.name_set=True;comment.insert(ignore_permissions=True)
    return {'name':comment.name,'duplicate':False}


def quote_subject(doc):return 'HSK Quote '+doc.name+' '


def quote_data(doc,items,deal=None):
    c.verified_customer(doc,1)
    if not doc.deal:c.fail('Convert or link the verified Deal before quotation')
    value=deal or target(doc,'deal')
    if value.get('currency') not in (None,'','VND'):c.fail('Quotation requires the Deal currency VND')
    data=c.snapshot(doc,items,0)
    data['items']=[{k:v for k,v in r.items() if k!='cost_price'} for r in data['items']]
    data.pop('account');data.pop('user');data['deal_version']=document_version(value)
    data['test_demo']=c.test_customer(doc.customer)
    return data


@frappe.whitelist(methods=['POST'])
def preview_quote(conversation,items,identity_confirmed=0,channel='Facebook'):
    doc=active(conversation,channel);c.verified_customer(doc,identity_confirmed)
    data=quote_data(doc,items);expiry=int(time.time())+600
    return {'preview':data,'preview_token':str(expiry)+'.'+c.signature(data,expiry),'demo':doc.platform=='Demo'}


@frappe.whitelist(methods=['POST'])
def save_quote(conversation,items,preview_token,request_id,identity_confirmed=0,channel='Facebook'):
    with s.inbound_transaction(channel):return _save_quote(conversation,items,preview_token,request_id,identity_confirmed,channel)


def _save_quote(conversation,items,preview_token,request_id,identity_confirmed=0,channel='Facebook'):
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled():policy.require('quote')
    doc=active(conversation,channel,True);c.verified_customer(doc,identity_confirmed)
    deal=target(doc,'deal','write');name=request_key(doc,'quote',request_id)
    if frappe.db.exists('Comment',name):
        old=read_quote(doc,name)
        rows=c.cart_rows(items)
        if [(r['product'],r['qty']) for r in rows]!=[(r['product'],r['qty']) for r in old['items']]:c.fail('Request ID reused with another quotation')
        return {'quote':name,'duplicate':True,'total':old['grand_total']}
    data=quote_data(doc,items,deal)
    try:expiry,sig=preview_token.split('.',1);expiry=int(expiry)
    except (ValueError,AttributeError):c.fail('Invalid quotation preview')
    if not time.time() <= expiry <= time.time()+600 or not __import__('hmac').compare_digest(sig,c.signature(data,expiry)):
        c.fail('Quotation changed or expired. Review a new preview')
    if frappe.db.get_value('CRM Deal Status',deal.status,'type') in ('Won','Lost'):c.fail('Reopen the closed Deal before quotation')
    deal.set('products',[{'product_code':r['product'],'product_name':r['product_name'],'qty':r['qty'],
        'rate':r['unit_price'],'discount_percentage':0,'discount_amount':0,'amount':r['line_total'],'net_amount':r['line_total']} for r in data['items']])
    deal.total=deal.net_total=deal.deal_value=deal.expected_deal_value=Decimal(data['grand_total'])
    deal.currency='VND';deal.exchange_rate=1;deal.status='Proposal/Quotation';deal.save()
    data['created_at']=str(now_datetime());data['created_by']=frappe.session.user
    data['quote_signature']=c.signature(data,0)
    comment=frappe.get_doc({'doctype':'Comment','name':name,'comment_type':'Comment','subject':quote_subject(doc)+name,
        'reference_doctype':'CRM Deal','reference_name':deal.name,'content':'<pre>'+escape(json.dumps(data,ensure_ascii=False,sort_keys=True))+'</pre>'})
    comment.flags.name_set=True;comment.insert(ignore_permissions=True)
    return {'quote':name,'duplicate':False,'total':data['grand_total']}


def read_quote(doc,name):
    from hasaki_social_inbox.quotations import read
    current=read(doc,name)
    if current:return current
    target(doc,'deal')
    row=frappe.get_doc('Comment',name)
    permitted=get_document_comments('CRM Deal',doc.deal,fields=['name'],extra_filters=[['name','=',name]],page_length=1)
    if not permitted:frappe.throw('Quotation access denied',frappe.PermissionError)
    if row.reference_doctype!='CRM Deal' or row.reference_name!=doc.deal or not (row.subject or '').startswith(quote_subject(doc)):
        frappe.throw('Quotation belongs to another conversation',frappe.PermissionError)
    try:
        match=re.fullmatch(r'<pre>(.*?)</pre>',row.content,re.S)
        data=json.loads(unescape(match.group(1)));sig=data.pop('quote_signature')
        if data['conversation']!=doc.name or data['customer']!=doc.customer or data['deal']!=doc.deal or not __import__('hmac').compare_digest(sig,c.signature(data,0)):raise ValueError()
    except (ValueError,AttributeError,KeyError,TypeError):c.fail('Quotation snapshot is invalid or CRM links changed')
    return data


@frappe.whitelist(methods=['POST'])
@c.safe_pdf_operation
def download_quote(conversation,quote,channel='Facebook'):
    doc=active(conversation,channel);deal=target(doc,'deal');data=read_quote(doc,quote)
    if not frappe.has_permission('CRM Deal','print',doc=deal):frappe.throw('Deal print permission required',frappe.PermissionError)
    from frappe.utils.pdf import get_pdf
    rows=''.join('<tr><td>'+escape(r['product_name'])+'</td><td>'+str(r['qty'])+'</td><td>'+escape(r['unit_price'])+'</td><td>'+escape(r['line_total'])+'</td></tr>' for r in data['items'])
    label='<h1>TEST – DEMO · KHÔNG GIAO HÀNG / KHÔNG THU TIỀN</h1>' if data.get('test_demo') or c.test_customer(doc.customer) else ''
    html='<!doctype html><html><head><meta charset="utf-8"></head><body>'+label+'<h1>HASAKI — BÁO GIÁ</h1><p>'+escape(quote)+'</p><p>Contact: '+escape(data['customer'])+'</p><p>'+escape(data['created_at'])+'</p><table border="1"><tr><th>Sản phẩm</th><th>SL</th><th>Đơn giá VND</th><th>Thành tiền VND</th></tr>'+rows+'</table><h2>Tổng '+escape(data['grand_total'])+' VND</h2><p>Báo giá tham khảo tại thời điểm lập; chưa xác nhận thanh toán hoặc đặt hàng.</p></body></html>'
    pdf=get_pdf(html,options={'disable-local-file-access':'','disable-javascript':'','encoding':'UTF-8'})
    if not pdf.startswith(b'%PDF-') or len(pdf)>10*1024*1024:c.fail('Invalid PDF output')
    frappe.local.response.update({'type':'pdf','filename':quote+'.pdf','filecontent':pdf,'display_content_as':'attachment'})
    from hasaki_social_inbox.messenger_settings import no_store
    no_store()


@frappe.whitelist(methods=['POST'])
def send_quote(conversation,quote,request_id,identity_confirmed=0,channel='Facebook'):
    doc=active(conversation,channel);c.verified_customer(doc,identity_confirmed)
    if doc.platform=='Demo':c.fail('Demo quotation cannot be sent to a provider')
    data=read_quote(doc,quote)
    prefix='TEST – DEMO · KHÔNG GIAO HÀNG / KHÔNG THU TIỀN\n' if data.get('test_demo') or c.test_customer(doc.customer) else ''
    rows='\n'.join(r['product_name'][:120]+' × '+str(r['qty'])+' = '+r['line_total']+' VND' for r in data['items'][:6])
    content=prefix+'BÁO GIÁ HASAKI\n'+quote+'\n'+rows+('\nVà '+str(len(data['items'])-6)+' sản phẩm khác.' if len(data['items'])>6 else '')+'\nTổng: '+data['grand_total']+' VND\nChưa gồm phí giao hàng. Chưa xác nhận đặt hàng hoặc thu tiền.'
    result=s.send(channel,doc.name,content,request_id)
    msg=frappe.get_doc(s.MESSAGE,result['name']);msg.message_origin='CRM Quote'
    msg.attachments_json=json.dumps([{'type':'file','quote':quote,'filename':quote+'.pdf'}])
    s.internal(msg).save(ignore_permissions=True)
    return result


@frappe.whitelist(methods=['POST'])
def schedule_task(conversation,purpose,due_date,request_id,channel='Facebook'):
    with s.inbound_transaction(channel):return _schedule_task(conversation,purpose,due_date,request_id,channel)


def _schedule_task(conversation,purpose,due_date,request_id,channel='Facebook'):
    doc=active(conversation,channel,True);ref=target(doc,permission='write')
    if purpose not in ('followup','aftercare'):c.fail('Invalid task purpose')
    due=get_datetime(due_date)
    if not 0 < (due-now_datetime()).total_seconds() <= 366*86400:c.fail('Task due date must be within the next year')
    from hasaki_social_inbox import crm02
    state=crm02.case(doc.lead,lock=True) if doc.lead else None
    if state:
        if purpose=='aftercare':
            eligible=[r.name for r in c.orders(doc.name) if r.status=='Completed' and crm02.complete_conditions(frappe.get_doc('HSK Order',r.name))]
            if not eligible:c.fail('Aftercare requires a completed, delivered and reconciled order')
            return {'task':crm02.open_task(state,purpose,get_datetime(due_date),eligible[0]),'duplicate':True}
        if state['phase'] not in ('Waiting','Follow-up Due'):c.fail('Record an actual contact before scheduling a follow-up')
        if not state.get('cycle'):c.fail('No active contact cycle')
        if int(state.get('followups') or 0)>=1:c.fail('This cycle already used its one follow-up contact')
        task=crm02.open_task(state,purpose,get_datetime(due_date))
        state.update(followup_task=task,phase='Follow-up Due',task_due=str(get_datetime(due_date)),wait_until=None)
        crm02.save_case(state)
        return {'task':task,'duplicate':True}

    due=get_datetime(due_date)
    if not 0 < (due-now_datetime()).total_seconds() <= 366*86400:c.fail('Task due date must be within the next year')
    name=request_key(doc,'task',request_id)
    title=('CRM02 Follow-up ' if purpose=='followup' else 'CRM02 Aftercare ')+doc.name
    if frappe.db.exists('Comment',name):
        marker=frappe.get_doc('Comment',name)
        if marker.reference_doctype!='CRM Task' or marker.subject!='HSK Task '+doc.name:c.fail('Invalid task request marker')
        old=frappe.get_doc('CRM Task',marker.reference_name);old.check_permission('read')
        if old.title!=title or old.reference_doctype!=ref.doctype or old.reference_docname!=ref.name or get_datetime(old.due_date)!=due:c.fail('Request ID reused with different task')
        return {'task':old.name,'duplicate':True}
    if not frappe.has_permission('CRM Task','create'):frappe.throw('Task create permission required',frappe.PermissionError)
    owner=doc.assigned_to or frappe.session.user
    if not app_permission(owner) or not frappe.db.get_value('User',owner,'enabled'):c.fail('Assign the conversation to active CRM staff first')
    task=frappe.get_doc({'doctype':'CRM Task','title':title,'status':'Todo','priority':'Medium',
        'start_date':now_datetime().date(),'due_date':due,'assigned_to':owner,'reference_doctype':ref.doctype,'reference_docname':ref.name,
        'description':'HSK CRM02 '+doc.name})
    task.insert()  # CRM Task uses the native integer auto-increment name.
    marker=frappe.get_doc({'doctype':'Comment','name':name,'comment_type':'Comment','subject':'HSK Task '+doc.name,
        'reference_doctype':'CRM Task','reference_name':str(task.name),'content':'<p>CRM02 request marker</p>'})
    marker.flags.name_set=True;marker.insert(ignore_permissions=True)
    return {'task':task.name,'duplicate':False}


@frappe.whitelist(methods=['POST'])
def complete_task(conversation,task,status='Done',channel='Facebook'):
    with s.inbound_transaction(channel):return _complete_task(conversation,task,status,channel)


def _complete_task(conversation,task,status='Done',channel='Facebook'):
    doc=active(conversation,channel,True);row=frappe.get_doc('CRM Task',task);row.check_permission('write')
    from hasaki_social_inbox.crm02 import task_metadata
    if task_metadata(task):c.fail('Record the CRM02 contact or aftercare outcome before completing this task')
    valid={('CRM Lead',doc.lead),('CRM Deal',doc.deal)}
    if (row.reference_doctype,row.reference_docname) not in valid or row.description!='HSK CRM02 '+doc.name:frappe.throw('Task belongs to another conversation',frappe.PermissionError)
    if status not in ('Done','Canceled'):c.fail('Invalid task outcome')
    row.status=status;row.save();return {'task':row.name,'status':row.status}


ORDER_NEXT={'Pending':('Processing','Cancelled'),'Processing':('Shipping','Cancelled'),'Shipping':('Completed','Cancelled'),'Completed':(),'Cancelled':()}


@frappe.whitelist(methods=['POST'])
def track_order(conversation,order,status,modified,channel='Facebook'):
    with s.inbound_transaction(channel):return _track_order(conversation,order,status,modified,channel)


def _track_order(conversation,order,status,modified,channel='Facebook'):
    doc=active(conversation,channel,True);value=c.linked_order(doc,order);value.check_permission('write');check_version(value,modified)
    if status!=value.status and status not in ORDER_NEXT.get(value.status,()):c.fail('Invalid order status transition')
    value.status=status;value.save()
    return {'order':value.name,'status':value.status,'payment_status':value.payment_status,'modified':str(value.modified)}


@frappe.whitelist(methods=['POST'])
def acknowledgement_preview(conversation,channel='Facebook'):
    doc=active(conversation,channel);ref=target(doc,'lead')
    return {'subject':'[Hasaki] Đã tiếp nhận yêu cầu tư vấn',
        'content':'Cảm ơn '+(ref.first_name or 'bạn')+'. Hasaki đã tiếp nhận yêu cầu tư vấn và sẽ liên hệ lại sớm.',
        'recipient_present':bool(ref.email),'email_muted':bool(frappe.conf.get('mute_emails')),'sent':False}


@frappe.whitelist(methods=['POST'])
def send_acknowledgement(conversation,request_id,channel='Facebook'):
    with s.inbound_transaction(channel):return _send_acknowledgement(conversation,request_id,channel)


def _send_acknowledgement(conversation,request_id,channel='Facebook'):
    doc=active(conversation,channel,True);ref=target(doc,'lead','write');name=request_key(doc,'ack',request_id)
    if frappe.conf.get('mute_emails'):c.fail('Email is muted on this site. Preview only; no send is claimed')
    if not ref.email:c.fail('Verified Lead email required')
    from frappe.utils import validate_email_address
    recipient=validate_email_address(ref.email,throw=True)
    if not frappe.get_all('Email Account',filters={'enable_outgoing':1,'default_outgoing':1},limit=1):c.fail('Default outgoing Email Account is not configured')
    subject='[Hasaki] Đã tiếp nhận yêu cầu tư vấn'
    existing=frappe.db.exists('Communication',name)
    if existing:
        old=frappe.get_doc('Communication',name);old.check_permission('read')
        if old.reference_doctype!=ref.doctype or old.reference_name!=ref.name or old.recipients!=recipient:c.fail('Acknowledgement request ID belongs to another CRM record or recipient')
        return {'communication':name,'duplicate':True,'queued':True}
    body='<p>Cảm ơn '+escape(ref.first_name or 'bạn')+'. Hasaki đã tiếp nhận yêu cầu tư vấn và sẽ liên hệ lại sớm.</p>'
    comm=frappe.get_doc({'doctype':'Communication','name':name,'communication_type':'Communication','communication_medium':'Email','sent_or_received':'Sent',
        'reference_doctype':ref.doctype,'reference_name':ref.name,'subject':subject,'content':body,'recipients':recipient})
    comm.flags.name_set=True;comm.insert()
    frappe.sendmail(recipients=[recipient],subject=subject,message=body,reference_doctype=ref.doctype,reference_name=ref.name,communication=comm.name,now=False)
    return {'communication':comm.name,'duplicate':False,'queued':True}
