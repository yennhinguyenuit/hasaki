"""Purpose-scoped business actions over existing CRM02/native services.

Staff confirms qualification and purchase. No text-to-sale inference, shared
customer-name merge, external payment or carrier action is implemented here.
"""
import re
import uuid
import json
from pathlib import Path
from contextlib import contextmanager
from decimal import Decimal
import frappe
from hasaki_social_inbox import social_roles
from frappe.utils import now_datetime
from hasaki_social_inbox import business_policy as policy, services as s, commerce as c, workflow as w, crm02 as b


def feature():
    if not policy.enabled():
        frappe.throw('Quy trình mới chưa được kích hoạt trên site này.', frappe.PermissionError)


def confirmed(value):
    return str(value) in ('1','True','true')


def available(role, conversation=None):
    from hasaki_social_inbox import social_roles
    if social_roles.enabled() and role in ('marketing','care'): role='sales'
    users=frappe.get_all('User',filters={'enabled':1,'user_type':'System User','crm_availability':'Available'},pluck='name')
    eligible=[u for u in users if policy.persona(u)==role]
    if conversation and conversation.platform=='Demo':
        marker=Path(frappe.get_site_path('private','crm02_username_logins.json'))
        managed=json.loads(marker.read_text()).get('users',{}) if marker.exists() else {}
        preferred=managed.get({'marketing':'marketing','care':'cskh','sales':'sales','warehouse':'warehouse','manager':'manager'}.get(role,''))
        if preferred in eligible: return preferred
    return min(eligible,key=lambda u:(frappe.db.count('ToDo',{'allocated_to':u,'status':'Open'}),u)) if eligible else None


def identity_name(doc):
    if doc.platform=='Facebook':
        from hasaki_social_inbox.profiles import load
        profile=load(doc.name)
        return (profile.get('facebook_name') or '').strip()[:100] or 'Khách Messenger'
    names=['Minh Anh','Hải Yến','Quốc Bảo','Thùy Linh','Gia Hân','Hoàng Nam']
    match=re.search(r'KH0([1-6])',doc.external_user_id or '',re.I)
    return names[int(match.group(1))-1] if match else names[int(doc.name[:6],16)%len(names)]


def mark_demo_identity(doc,doctype,name):
    if doc.platform=='Demo':
        b.write_record('DemoIdentity',doctype+':'+name,doctype,name,
            {'conversation':doc.name,'platform':'Demo','created_at':str(now_datetime())})


def _new_lead(doc,first_name=''):
    if doc.lead: return frappe.get_doc('CRM Lead',doc.lead)
    if doc.deal: c.fail('Hội thoại đã có cơ hội bán hàng; không tạo thêm khách hàng tiềm năng.')
    from hasaki_social_inbox import social_roles
    intake_role='sales' if social_roles.enabled() else 'marketing'
    owner=doc.assigned_to if doc.assigned_to and policy.persona(doc.assigned_to)==intake_role else (frappe.session.user if policy.persona()==intake_role else available('marketing',doc))
    lead=frappe.get_doc({'doctype':'CRM Lead','first_name':first_name or identity_name(doc),
        'source':'Facebook','status':'New','lead_owner':owner})
    lead.flags.crm02_conversation=doc.name
    lead.flags.crm02_ack={}
    before_intake=frappe.flags.get('hsk_intake_conversation')
    frappe.flags.hsk_intake_conversation=doc.name
    try:lead.insert()  # Native permissions, bounded intake purpose.
    finally:frappe.flags.hsk_intake_conversation=before_intake
    mark_demo_identity(doc,'CRM Lead',lead.name)
    doc.reload()
    if owner and not doc.assigned_to:
        doc.assigned_to=owner;s.internal(doc).save(ignore_permissions=True)
    return lead


def _acknowledge(doc,state,retry_request=''):
    if state.get('ack_at'): return state
    before=frappe.flags.get('hsk_intake_ack_conversation')
    frappe.flags.hsk_intake_ack_conversation=doc.name
    try: acknowledgement=b.acknowledge_conversation(doc,retry_request)
    finally:frappe.flags.hsk_intake_ack_conversation=before
    # Live send durably reserves a message before I/O. Reload the case rather
    # than overwriting state changed by delivery hooks while the request ran.
    state=b.case(doc.lead,lock=True)
    state.update(acknowledgement)
    state['phase']='Queued' if state.get('ack_at') else 'Awaiting Acknowledgement'
    b.save_case(state)
    return state


def schedule_intake(message):
    if frappe.conf.get('hasaki_messenger_sales_flow'):return
    if not policy.enabled() or message.direction!='Inbound' or message.delivery_status!='Received': return
    frappe.enqueue('hasaki_social_inbox.business.process_inbound_intake',message=message.name,
        enqueue_after_commit=True,queue='short',job_id='crm02-intake-'+message.name)


def process_inbound_intake(message):
    feature()
    previous=frappe.session.user
    try:
        frappe.set_user('Administrator')
        with s.inbound_transaction('Facebook'):
            return _process_inbound_intake(message)
    finally:frappe.set_user(previous)


def _process_inbound_intake(message):
    row=frappe.get_doc(s.MESSAGE,message)
    if row.direction!='Inbound' or row.delivery_status!='Received':c.fail('Chỉ tiếp nhận tin nhắn đến hợp lệ đã được lưu.')
    doc=frappe.get_doc(s.CONVERSATION,row.conversation,for_update=True)
    if doc.platform not in ('Facebook','Demo') or (doc.platform=='Demo' and doc.demo_channel!='Facebook'):
        c.fail('Kênh tiếp nhận không hợp lệ.')
    if doc.lead or doc.deal:
        return {'conversation':doc.name,'existing_process_preserved':True}
    # Only new/unlinked intake can leave a technical owner's inbox. An existing
    # customer's sales/aftercare assignment is never reset by another message.
    if not doc.assigned_to or policy.technical(doc.assigned_to):
        doc.assigned_to=available('marketing',doc)
        s.internal(doc).save(ignore_permissions=True)
    content=(row.edited_content or row.message_content or '').casefold()
    intent=any(word in content for word in ('tư vấn','tu van','báo giá','bao gia','sản phẩm','san pham','muốn mua','muon mua','đặt hàng','dat hang'))
    if not intent:return {'conversation':doc.name,'queued':True,'lead_created':False}
    lead=_new_lead(doc)
    doc.reload();state=_acknowledge(doc,b.case(lead.name,lock=True))
    return {'conversation':doc.name,'lead_created':True,'acknowledged':bool(state.get('ack_at')),'awaiting_marketing_acceptance':True}


@frappe.whitelist(methods=['POST'])
def accept_intake(conversation,request_id,first_name=''):
    feature();policy.require('intake')
    with s.inbound_transaction('Facebook'):
        doc=s.get_conversation('Facebook',conversation)
        w.request_key(doc,'accept',request_id)
        old=b.read_record('Intake',doc.name)
        if old and old.get('accepted_by')==frappe.session.user:
            state=b.case(doc.lead) if doc.lead else {}
            return {'accepted':True,'duplicate':True,'acknowledged':bool(state.get('ack_at')),'assigned_to':raw_owner if policy.persona(raw_owner:=doc.assigned_to)==('sales' if social_roles.enabled() else 'care') else None,'queued':policy.persona(doc.assigned_to)!=('sales' if social_roles.enabled() else 'care'),
                'conversation_access':frappe.has_permission(s.CONVERSATION,'read',doc)}
        doc.check_permission('write')
        if doc.deal or (doc.lead and frappe.db.get_value('CRM Lead',doc.lead,'converted')):
            c.fail('Khách hàng đang có tiến trình bán hàng hoặc hậu mãi; giữ bộ phận phụ trách hiện tại.')
        if not doc.lead:_new_lead(doc,str(first_name or '').strip()[:100])
        doc.reload();state=b.case(doc.lead,lock=True)
        if not state:c.fail('Hồ sơ cũ cần quản lý kiểm tra trước khi đưa vào quy trình tư vấn.')
        b.write_record('Intake',doc.name,s.CONVERSATION,doc.name,
            {'conversation':doc.name,'lead':doc.lead,'accepted_by':frappe.session.user,'accepted_at':str(now_datetime()),'request_id':request_id})
        state.update(intake_accepted=True,intake_owner=frappe.session.user)
        b.save_case(state)
        state=_acknowledge(doc,state)
        assigned=b.try_assign(state) if state.get('ack_at') else False
        doc.reload()
        return {'accepted':True,'duplicate':False,'acknowledged':bool(state.get('ack_at')),
            'assigned_to':doc.assigned_to if assigned else None,'queued':not assigned,
            'conversation_access':frappe.has_permission(s.CONVERSATION,'read',doc)}


def _contact_for_qualification(doc,lead):
    if doc.customer:
        contact=frappe.get_doc('Contact',doc.customer);contact.check_permission('read');return contact
    # Verified unique contact details may locate an existing accessible Contact.
    # Name alone never matches identities; ambiguous/out-of-scope matches stop.
    candidates=[]
    if lead.email:
        candidates.append(set(frappe.get_all('Contact Email',filters={'email_id':lead.email},pluck='parent')))
    if lead.mobile_no:
        candidates.append(set(frappe.get_all('Contact Phone',filters={'phone':lead.mobile_no},pluck='parent')))
    matches=set().union(*candidates) if candidates else set()
    if len(matches)>1:c.fail('Thông tin liên hệ khớp nhiều hồ sơ; cần xác minh trước khi chuyển đổi.')
    if matches:
        contact=frappe.get_doc('Contact',next(iter(matches)));contact.check_permission('read')
    else:
        if not lead.first_name or lead.first_name=='Khách Messenger':c.fail('Bổ sung tên khách hàng đã xác minh trước khi chuyển đổi.')
        contact=frappe.get_doc({'doctype':'Contact','first_name':lead.first_name,'last_name':lead.last_name or ''})
        if lead.email:contact.append('email_ids',{'email_id':lead.email,'is_primary':1})
        if lead.mobile_no:contact.append('phone_nos',{'phone':lead.mobile_no,'is_primary_mobile_no':1})
        contact.insert()
        mark_demo_identity(doc,'Contact',contact.name)
    doc.customer=contact.name;s.internal(doc).save(ignore_permissions=True)
    b.sync_profile_links(doc)
    return contact


@frappe.whitelist(methods=['POST'])
def qualify(conversation,request_id,identity_confirmed=0,needs_confirmed=0,customer_name=''):
    feature();policy.require('qualify')
    if not confirmed(identity_confirmed) or not confirmed(needs_confirmed):c.fail('Nhân viên cần xác nhận danh tính và nhu cầu đủ điều kiện.')
    with s.inbound_transaction('Facebook'):
        raw=frappe.get_doc(s.CONVERSATION,conversation)
        w.request_key(raw,'qualify',request_id)
        receipt=b.read_record('Qualification',raw.name)
        if receipt:
            frappe.get_doc('CRM Lead',receipt['lead']).check_permission('read')
            if receipt.get('performed_by')!=frappe.session.user and not policy.can('assign'):frappe.throw('Không có quyền xem kết quả chuyển đổi.',frappe.PermissionError)
            return dict(receipt,duplicate=True,conversation_access=frappe.has_permission(s.CONVERSATION,'read',raw))
        doc=w.active(conversation,'Facebook',True)
        lead=w.target(doc,'lead','write')
        if not customer_name and lead.first_name in ('Khách Messenger','Khách Facebook') and doc.platform=='Facebook':
            from hasaki_social_inbox.profiles import load
            customer_name=load(doc.name).get('facebook_name') or ''
        if customer_name:
            lead.first_name=s.text(customer_name,100).strip();lead.save()
        contact=_contact_for_qualification(doc,lead)
        old_qualification=frappe.flags.get('hsk_qualify_conversation')
        frappe.flags.hsk_qualify_conversation=doc.name
        try:result=w._convert_lead(doc.name,1)
        finally:frappe.flags.hsk_qualify_conversation=old_qualification
        doc.reload();state=b.case(doc.lead,lock=True)
        salesperson=available('sales',doc)
        if salesperson:b.handoff(doc.name,'Sales',salesperson)
        else:
            state.update(phase='Queued Sales',pending_sales=True);b.save_case(state)
        value={'conversation':doc.name,'lead':lead.name,'customer':contact.name,'deal':result['deal'],
            'assigned_to':salesperson,'performed_by':frappe.session.user,'at':str(now_datetime())}
        b.write_record('Qualification',doc.name,'CRM Lead',lead.name,value)
        doc.reload()
        return dict(value,duplicate=False,queued=not salesperson,conversation_access=frappe.has_permission(s.CONVERSATION,'read',doc))


@frappe.whitelist(methods=['POST'])
def confirm_sale(conversation,quote,request_id,identity_confirmed=0,customer_agreed=0,shipping_total=0):
    feature();policy.require('close_sale')
    if not confirmed(identity_confirmed) or not confirmed(customer_agreed):c.fail('Xác nhận thông tin đơn hàng và sự đồng ý mua hàng của khách.')
    with s.inbound_transaction('Facebook'):
        raw=frappe.get_doc(s.CONVERSATION,conversation)
        w.request_key(raw,'close-sale',request_id)
        if not raw.deal:c.fail('Cần có cơ hội bán hàng và báo giá trước khi chốt đơn.')
        deal=frappe.get_doc('CRM Deal',raw.deal);deal.check_permission('read')
        key=raw.name+':'+deal.name
        previous=b.read_record('Sale',key)
        if previous:
            frappe.get_doc('HSK Order',previous['order']).check_permission('read')
            if previous['quote']!=quote:c.fail('Cơ hội đã có đơn hàng từ báo giá khác; mở đơn hiện có để xử lý.')
            return dict(previous,duplicate=True,conversation_access=frappe.has_permission(s.CONVERSATION,'read',raw))
        deal.check_permission('write')
        doc=w.active(conversation,'Facebook',True)
        newest=frappe.get_all('Comment',filters={'reference_doctype':'CRM Deal','reference_name':doc.deal,'subject':['like',w.quote_subject(doc)+'%']},pluck='name',order_by='creation desc',limit=1)
        if not newest or newest[0]!=quote:c.fail('Báo giá đã có phiên bản mới; xác nhận lại báo giá hiện hành trước khi chốt đơn.')
        agreed=w.read_quote(doc,quote)
        items=[{'product':r['product'],'qty':r['qty']} for r in agreed['items']]
        preview=c.preview_order(doc.name,items,1,shipping_total)
        quoted=[(r['product'],Decimal(str(r['qty'])),Decimal(str(r['unit_price']))) for r in agreed['items']]
        actual=[(r['product'],Decimal(str(r['qty'])),Decimal(str(r['unit_price']))) for r in preview['preview']['items']]
        if quoted!=actual:c.fail('Giá sản phẩm đã thay đổi; lập và xác nhận lại báo giá trước khi chốt đơn.')
        if deal.status in ('Won','Lost'):c.fail('Cơ hội đã kết thúc; không tạo thêm đơn hàng.')
        deal.status='Ready to Close';deal.save()
        operation=uuid.uuid5(uuid.NAMESPACE_URL,'hasaki-sale:'+key).hex
        old_pending=frappe.flags.get('hsk_pending_payment_order')
        old_close=frappe.flags.get('hsk_confirm_sale')
        frappe.flags.hsk_confirm_sale=key
        try:
            created=c._create_order(doc.name,items,preview['preview_token'],operation,1,shipping_total)
            frappe.flags.hsk_pending_payment_order=created['order']
            payment=c._create_pending_payment(doc.name,created['order'],1)
        finally:
            frappe.flags.hsk_pending_payment_order=old_pending;frappe.flags.hsk_confirm_sale=old_close
        finance=available('manager',doc);warehouse=available('warehouse',doc)
        if finance:b.handoff(doc.name,'Management',finance,created['order'])
        else:
            state=b.case(doc.lead,lock=True);state.update(pending_finance=created['order']);b.save_case(state)
        if warehouse:b.handoff(doc.name,'Warehouse',warehouse,created['order'])
        else:
            state=b.case(doc.lead,lock=True);state.update(pending_warehouse=created['order']);b.save_case(state)
        value={'conversation':doc.name,'lead':doc.lead,'customer':doc.customer,'deal':doc.deal,
            'quote':quote,'order':created['order'],'payment':payment['payment'],
            'warehouse':warehouse,'finance':finance,'performed_by':frappe.session.user,'at':str(now_datetime())}
        b.write_record('Sale',key,'CRM Deal',doc.deal,value)
        doc.reload()
        return dict(value,duplicate=False,conversation_access=frappe.has_permission(s.CONVERSATION,'read',doc))


@contextmanager
def fulfillment_context(order):
    policy.require('fulfill');order.check_permission('read')
    if not policy.technical() and policy.persona()!='manager' and not policy.own_assignment('HSK Order',order.name,frappe.session.user):
        frappe.throw('Đơn hàng chưa được giao cho bạn.',frappe.PermissionError)
    doc=b.social_order(order)
    if not doc:c.fail('Thao tác này chỉ áp dụng cho đơn hội thoại được bàn giao.')
    old=frappe.flags.get('hsk_fulfillment_order');frappe.flags.hsk_fulfillment_order=order.name
    try:yield doc
    finally:frappe.flags.hsk_fulfillment_order=old


@frappe.whitelist(methods=['POST'])
def fulfill(order,action,request_id,modified='',status='',note='',confirmed_result=0,address='',method='',shipping_version=''):
    feature();policy.require('fulfill')
    with s.inbound_transaction('Facebook'):
        row=frappe.get_doc('HSK Order',order,for_update=True)
        with fulfillment_context(row) as doc:
            w.request_key(doc,'fulfill',request_id)
            previous=b.read_record('Fulfillment',row.name+':'+request_id)
            if previous:return dict(previous,duplicate=True)
            row.check_permission('write')
            if action in ('confirm','ship'):
                expected='Pending' if action=='confirm' else 'Processing'
                target='Processing' if action=='confirm' else 'Shipping'
                if row.status!=expected:c.fail('Trạng thái đơn đã thay đổi; tải lại trước khi xử lý.')
                result=w._track_order(doc.name,row.name,target,modified or str(row.modified))
            elif action=='delivery':
                result=b.record_delivery(doc.name,row.name,status,request_id,note,confirmed_result)
            elif action=='shipping':
                from hasaki_social_inbox.fulfilment import save
                result=save(doc.name,row.name,address,method,note,shipping_version)
            else:c.fail('Thao tác giao nhận không hợp lệ.')
            value={'order':row.name,'action':action,'status':frappe.db.get_value('HSK Order',row.name,'status'),
                'performed_by':frappe.session.user,'at':str(now_datetime())}
            b.write_record('Fulfillment',row.name+':'+request_id,'HSK Order',row.name,value)
            return dict(value,duplicate=False)


@frappe.whitelist(methods=['POST'])
def retry_ack(conversation,request_id):
    feature();policy.require('intake')
    with s.inbound_transaction('Facebook'):
        doc=w.active(conversation,'Facebook',True);w.request_key(doc,'ack-retry',request_id)
        state=b.case(doc.lead,lock=True) if doc.lead else None
        if not state:c.fail('Chưa có yêu cầu tư vấn để xác nhận tiếp nhận.')
        if state.get('ack_at'):return {'acknowledged':True,'duplicate':True}
        previous=frappe.db.get_value(s.MESSAGE,state.get('ack_ref'),'delivery_status') if state.get('ack_ref') else None
        if previous=='Pending':return {'acknowledged':False,'pending':True}
        state=_acknowledge(doc,state,request_id)
        if state.get('ack_at') and state.get('intake_accepted'):b.try_assign(state)
        return {'acknowledged':bool(state.get('ack_at')),'pending':not bool(state.get('ack_at'))}


def assign_waiting_sales():
    if not policy.enabled():return
    for record in frappe.get_all('Comment',filters={'subject':b.CASE_SUBJECT},fields=['reference_name']):
        state=b.case(record.reference_name)
        if not state or not any(state.get(k) for k in ('pending_sales','pending_warehouse','pending_finance')):continue
        with s.inbound_transaction('Facebook'):
            old=frappe.session.user
            try:
                frappe.set_user('Administrator');state=b.case(record.reference_name,lock=True)
                doc=frappe.get_doc(s.CONVERSATION,state['conversation'])
                for key,role,department in [('pending_sales','sales','Sales'),('pending_finance','manager','Management'),('pending_warehouse','warehouse','Warehouse')]:
                    pending=state.get(key)
                    if not pending:continue
                    user=available(role,doc)
                    if not user:continue
                    b.handoff(doc.name,department,user,None if key=='pending_sales' else pending)
                    state=b.case(record.reference_name,lock=True);state[key]=False
                    if key=='pending_sales':state['phase']='Converted'
                    b.save_case(state)
            finally:frappe.set_user(old)
