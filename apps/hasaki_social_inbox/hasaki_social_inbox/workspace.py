"""CRM workspace projections and explicit customer/checkout actions.

Existing provider, workflow, pricing and A4.8 controllers remain authoritative.
No customer identity is inferred from a Messenger ID or from message text.
"""
import json
import re
from html import unescape
import frappe
from frappe.core.doctype.comment.comment import get_document_comments
from frappe.utils import get_datetime, now_datetime, validate_email_address
from hasaki_social_inbox import services as s, commerce as c, workflow as w
from hasaki_social_inbox.permissions import require_staff, manager, app_permission


def readable(doctype, name):
    if not name:
        return None
    doc = frappe.get_doc(doctype, name)
    return doc if frappe.has_permission(doctype, 'read', doc=doc) else None


def customer_card(doc):
    from hasaki_social_inbox import profiles
    contact = readable('Contact', doc.customer)
    lead = readable('CRM Lead', doc.lead)
    deal = readable('CRM Deal', doc.deal)
    source = contact or lead or deal
    profile=profiles.load(doc.name) if doc.get('name') and (doc.get('platform')=='Facebook' or (frappe.conf.get('hasaki_messenger_sales_flow') and doc.get('platform')=='Demo')) else {}
    crm_name=((source.get('full_name') or source.get('lead_name') or
            ' '.join(filter(None,(source.get('first_name'),source.get('last_name'))))) if source else '')
    from hasaki_social_inbox import business_policy as policy
    if ((policy.enabled() or frappe.conf.get('hasaki_messenger_sales_flow')) and doc.get('platform')=='Facebook') or (frappe.conf.get('hasaki_messenger_sales_flow') and doc.get('platform')=='Demo' and profile.get('facebook_name')):
        display_name=profile.get('facebook_name') or 'Khách Messenger'
    elif policy.enabled() and doc.get('platform')=='Demo':
        from hasaki_social_inbox.business import identity_name
        display_name=(crm_name if crm_name and not crm_name.upper().startswith(('TEST','DEMO','READY')) else identity_name(doc))
    else:display_name=profile.get('manual_name') or profile.get('facebook_name') or crm_name or 'Khách Messenger'
    return {
        'name': contact.name if contact else None,
        'display_name':display_name,
        'crm_name':crm_name,
        'facebook_name':profile.get('facebook_name',''),
        'staff_name':profile.get('manual_name',''),
        'name_source':'facebook' if frappe.conf.get('hasaki_messenger_sales_flow') and profile.get('facebook_name') else 'staff' if profile.get('manual_name') else 'facebook' if profile.get('facebook_name') else 'crm' if crm_name else 'unknown',
        'first_name': source.get('first_name') if source else '',
        'last_name': source.get('last_name') if source else '',
        'email': (source.get('email_id') or source.get('email')) if source else '',
        'phone': (source.get('mobile_no') or source.get('phone')) if source else '',
        'image':profile.get('avatar') or (source.get('image') if source else None),
        'modified': str(contact.modified) if contact else None,
        'linked': bool(contact),
        'is_test': bool(contact and c.test_customer(contact.name)),
        'lead': lead.name if lead else None,
        'deal': deal.name if deal else None,
        'stage': (deal or lead).status if (deal or lead) else None,
        'lead_modified': str(lead.modified) if lead else None,
        'can_edit': bool(contact and frappe.has_permission('Contact', 'write', doc=contact)),
    }


def messages_for(names, fields=None):
    rows = []
    for pos in range(0, len(names), 200):
        chunk = frappe.get_list(s.MESSAGE, filters={'conversation': ['in', names[pos:pos+200]]},
            fields=fields or ['name','conversation','direction','sent_at','creation','sender','message_content',
                'edited_content','edit_version','delivery_status','attachments_json','message_origin','reactions_json'],
            order_by='sent_at asc, creation asc', page_length=100001)
        if len(chunk) > 100000:
            c.fail('Too many messages. Select a shorter period')
        rows.extend(chunk)
    return rows


def visible_conversations(mode='Live'):
    require_staff()
    rows = frappe.get_list(s.CONVERSATION, filters=s.mode_filters('Facebook', mode),
        fields=['name','creation','modified','customer','lead','deal','status','assigned_to','last_message_at','platform'],
        order_by='last_message_at desc, creation desc', page_length=10001)
    if len(rows) > 10000:
        c.fail('Conversation scope is too large')
    return rows


def read_key():
    return 'hasaki-social-read:' + s.key(frappe.local.site, frappe.session.user)


def list_projection(mode='Live'):
    rows = visible_conversations(mode)
    names = [r.name for r in rows]
    grouped = {}
    for message in messages_for(names):
        grouped.setdefault(message.conversation, []).append(message)
    for row in rows:
        # Rendering reads only cached/persisted metadata; Graph runs in a job.
        from hasaki_social_inbox import profiles
        full=frappe.get_doc(s.CONVERSATION,row.name)
        profiles.schedule(full)
        row['customer_info'] = customer_card(row)
        msgs = grouped.get(row.name, [])
        last = msgs[-1] if msgs else None
        row['last_message'] = ((last.edited_content if last.edit_version else last.message_content) or '')[:160] if last else ''
        row['last_direction'] = last.direction if last else None
        seen = frappe.cache.hget(read_key(), row.name)
        row['unread_count'] = sum(1 for msg in msgs if msg.direction == 'Inbound' and (not seen or get_datetime(msg.sent_at) > get_datetime(seen)))
        user = readable('User', row.assigned_to)
        row['agent_name'] = user.full_name if user else None
        from hasaki_social_inbox.business_policy import redact_links
        redact_links(row)
    return rows


@frappe.whitelist(methods=['GET'])
def inbox(search='', tab='all', mode='Live', assigned_to=''):
    from hasaki_social_inbox.social_roles import require_chat
    require_chat()
    if not isinstance(search, str) or len(search) > 100:
        c.fail('Invalid search')
    if tab not in ('all','unread','active','resolved'):
        c.fail('Invalid inbox tab')
    rows = list_projection(mode)
    needle = search.casefold().strip()
    if needle:
        rows = [r for r in rows if needle in ' '.join(str(v or '') for v in
            (r.customer_info['display_name'], r.customer_info['phone'], r.customer_info['email'],
             r['last_message'], r['customer'], r['lead'], r['deal'])).casefold()]
    if assigned_to:
        if not manager() and assigned_to != frappe.session.user:
            frappe.throw('Manager permission required', frappe.PermissionError)
        rows = [r for r in rows if r.assigned_to == assigned_to]
    counts = {'all':len(rows),'unread':sum(r['unread_count'] > 0 for r in rows),
        'active':sum(r.status in ('New','Open','Pending') for r in rows),
        'resolved':sum(r.status in ('Resolved','Closed') for r in rows)}
    if tab == 'unread': rows = [r for r in rows if r['unread_count']]
    if tab == 'active': rows = [r for r in rows if r.status in ('New','Open','Pending')]
    if tab == 'resolved': rows = [r for r in rows if r.status in ('Resolved','Closed')]
    return {'rows':rows[:100], 'counts':counts, 'has_more':len(rows)>100}


@frappe.whitelist(methods=['POST'])
def mark_read(conversation, last_message):
    doc = s.get_conversation('Facebook', conversation)
    msg = frappe.get_doc(s.MESSAGE, last_message)
    msg.check_permission('read')
    if msg.conversation != doc.name:
        frappe.throw('Message belongs to another conversation', frappe.PermissionError)
    previous = frappe.cache.hget(read_key(), doc.name)
    if not previous or get_datetime(previous) < get_datetime(msg.sent_at):
        frappe.cache.hset(read_key(), doc.name, str(msg.sent_at))
    return {'ok':True}


@frappe.whitelist(methods=['GET'])
def detail(conversation):
    from hasaki_social_inbox.social_roles import require_chat
    require_chat()
    value = s.history('Facebook', conversation)
    doc = frappe._dict(value['conversation'])
    value['can_write'] = bool(frappe.has_permission(s.CONVERSATION,'write',conversation))
    value['customer_info'] = customer_card(doc)
    from hasaki_social_inbox import business_policy
    value['capabilities']=business_policy.capabilities()
    value['restricted_links']=[f for f,dt in [('customer','Contact'),('lead','CRM Lead'),('deal','CRM Deal')] if doc.get(f) and not frappe.has_permission(dt,'read',doc.get(f))] if business_policy.enabled() else []
    value['conversation']['assigned_to_name']=frappe.db.get_value('User',doc.assigned_to,'full_name') if doc.assigned_to else ''
    from hasaki_social_inbox import profiles
    value['profile_status']=profiles.status(doc.name) if doc.platform=='Facebook' else 'not_available'
    value['workflow'] = w.summary(conversation)
    from hasaki_social_inbox import crm02
    value['crm02']=crm02.summary(conversation)
    if value['crm02'].get('enrolled'):
        value['workflow']['tasks']=[t for t in value['workflow'].get('tasks',[]) if not crm02.task_metadata(t['name'])]+value['crm02']['tasks']
    value['orders'] = frappe.get_list('HSK Order', filters={'customer':doc.customer,
        'integration_key':['like', c.order_prefix(doc)+'%']},
        fields=['name','lead','status','payment_status','grand_total','order_date','modified'],
        order_by='creation desc',page_length=30) if doc.customer else []
    for row in value['orders']:row['modified']=str(row.modified)
    value['notes'] = []
    refs=[('HSK Social Conversation',doc.name)]
    for dt,name in (('CRM Lead',doc.lead),('CRM Deal',doc.deal)):
        ref = readable(dt,name)
        if ref:
            refs.append((ref.doctype,ref.name))
    for dt,name in refs:
            notes = get_document_comments(dt,name,fields=['name','content','creation','owner'],
                extra_filters=[['subject','=','HSK CRM02 '+doc.name]],order_by='creation desc',page_length=20)
            value['notes'].extend([{'name':n.name,'text':unescape(re.sub('<[^>]+>', ' ', n.content or '')),
                'created_at':n.creation} for n in notes])
    value['notes'].sort(key=lambda n:str(n['created_at']),reverse=True)
    value['customer_orders']=frappe.get_list('HSK Order',filters={'customer':doc.customer},
        fields=['name','order_date','status','payment_status','grand_total','source_channel','source_store'],
        order_by='order_date desc,creation desc',page_length=10) if doc.customer and readable('Contact',doc.customer) else []
    if business_policy.enabled():
        if business_policy.persona()=='marketing':value['notes']=[]
        business_policy.redact_links(value['conversation'])
        if not business_policy.technical():
            for key in ('external_user_id','external_conversation_id','conversation_key'):
                value['conversation'].pop(key,None)
    return value


@frappe.whitelist(methods=['GET'])
def order_detail(conversation, order):
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled(): policy.require('order_read')
    doc = s.get_conversation('Facebook', conversation)
    row = c.linked_order(doc, order)
    return order_projection(doc,row)


def order_projection(doc,row):
    fields = ('name','customer','lead','deal','order_date','status','payment_status','grand_total',
        'discount_total','shipping_total','currency','source_store','modified')
    data = {f:row.get(f) for f in fields}
    data['modified'] = str(row.modified)
    data['items'] = []
    for item in row.items:
        product = readable('CRM Product', item.product)
        data['items'].append({f:item.get(f) for f in ('product','sku','qty','unit_price','discount_amount','line_total')})
        data['items'][-1].update({'product_name':product.product_name if product else item.sku,
            'image':product.image if product else None})
    data['status_history'] = [{f:r.get(f) for f in ('status','changed_at','changed_by','note')} for r in row.status_history]
    data['payments'] = frappe.get_list('HSK Payment',filters={'order':row.name},
        fields=['name','status','amount','payment_method','paid_at','creation'],order_by='creation desc',page_length=1001)
    if len(data['payments'])>1000:c.fail('Too many payments for this order')
    from decimal import Decimal
    paid=sum((Decimal(str(p.amount)) for p in data['payments'] if p.status=='Paid'),Decimal(0))
    data['paid_total']=str(paid)
    data['outstanding_total']=str(max(Decimal(0),Decimal(str(row.grand_total))-paid))
    data['customer_info'] = customer_card(doc)
    data['is_test'] = c.test_order(row)
    data['source_label']='Messenger' if (row.integration_key or '').startswith('social:') else row.source_store
    from hasaki_social_inbox import crm02
    data['delivery_result']=crm02.delivery(row.name) if crm02.social_order(row) else {}
    data['can_deliver']=social_role_is_warehouse()
    data['can_reconcile']=crm02.finance()
    from hasaki_social_inbox.payments import records
    data['payment_confirmations']=records('Confirmation',row.name)
    for confirmation in data['payment_confirmations']:
        confirmation['order']=row.name
        key=s.key(doc.get('platform') or 'Facebook',doc.get('provider_account_id') or (frappe.db.get_value(s.CONVERSATION,doc.name,'provider_account_id') if doc.get('name') else ''),'Outbound',doc.get('name'),s.key('payment-receipt',confirmation['request_id'])[:32])
        confirmation['delivery_status']=frappe.db.get_value(s.MESSAGE,key,'delivery_status') if frappe.db.exists(s.MESSAGE,key) else None
    # Shared Order currently has no shipping-address snapshot or carrier field.
    data['shipping_address'] = None
    data['shipping_method'] = None
    from hasaki_social_inbox.fulfilment import snapshot
    shipping=snapshot(row.name)
    data.update({k:shipping.get(k) for k in ('shipping_address','shipping_method','shipping_note')})
    data['shipping_version']=shipping.get('version','')
    from hasaki_social_inbox import social_flow
    if social_flow.record(row.name):
        data['flow_managed']=True
        data['payment_method']=social_flow.method(row.name)
        data['waiting_payment']=not social_flow.ready(row)
        data['recipient_name']=shipping.get('recipient_name')
        data['recipient_phone']=shipping.get('recipient_phone')
        from hasaki_social_inbox.commerce_notifications import history
        data['flow_notifications']=history(row.name)
    return data


@frappe.whitelist(methods=['GET'])
def order_record(order):
    require_staff()
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled(): policy.require('order_read')
    row=frappe.get_doc('HSK Order',order);row.check_permission('read')
    from hasaki_social_inbox import social_flow
    if social_flow.enabled() and social_flow.roles.persona()=='warehouse':return social_flow.delivery_projection(row)
    if policy.enabled() and policy.persona()=='warehouse':return fulfillment_projection(row)
    match=re.fullmatch(r'social:(?:messenger|demo):([a-f0-9]{64}):[a-f0-9]{32}',row.integration_key or '')
    if match:
        linked=frappe.get_doc(s.CONVERSATION,match.group(1))
        doc=linked if frappe.has_permission(s.CONVERSATION,'read',doc=linked) else frappe._dict(customer=row.customer,lead=row.lead,deal=row.deal)
        if doc.get('name'):c.linked_order(doc,row.name)
    else:
        doc=frappe._dict(customer=row.customer,lead=row.lead,deal=row.deal)
    data=order_projection(doc,row)
    data['conversation']=match.group(1) if match and doc.get('name') else None
    data['capabilities']=policy.capabilities()
    policy.redact_links(data)
    return data


@frappe.whitelist(methods=['GET'])
def order_list(search='',status='',view=''):
    require_staff()
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled(): policy.require('order_read')
    if not isinstance(search,str) or len(search)>100:c.fail('Invalid order search')
    if view not in ('','delivery','payments'):c.fail('Chế độ xem đơn hàng không hợp lệ.')
    if policy.enabled() and view:policy.require('fulfill' if view=='delivery' else 'reconcile')
    filters={}
    if view:filters['integration_key']=['like','social:%']
    if view=='delivery' and not status:filters['status']='Shipping'
    if view=='payments':filters.update(payment_status=['!=','Paid'],status=['!=','Cancelled'])
    if status:
        if status not in w.ORDER_NEXT:c.fail('Invalid order status')
        filters['status']=status
    result=frappe.get_list('HSK Order',filters=filters,or_filters={f:['like','%'+search+'%'] for f in ('name','source_store','guest_full_name')},
        fields=['name','customer','order_date','status','payment_status','grand_total','source_store'],order_by='order_date desc',page_length=100)
    if policy.enabled():
        for item in result:
            recipient=frappe.db.get_value('Contact',item.customer,'full_name') if item.customer else ''
            item['customer_name']=recipient or 'Khách hàng'
            if policy.persona()=='warehouse':item['customer']=None
            else:policy.redact_links(item)
    from hasaki_social_inbox import social_flow
    if social_flow.enabled() and social_flow.roles.persona()=='warehouse':
        for item in result:
            shipping=__import__('hasaki_social_inbox.fulfilment',fromlist=['snapshot']).snapshot(item.name)
            item['customer_name']=shipping.get('recipient_name') or 'Người nhận';item['customer']=None
    for item in result:item['source_label']='Messenger' if str(item.source_store or '').startswith('Messenger') else item.source_store
    return result


@frappe.whitelist(methods=['GET'])
def bootstrap():
    result=s.options('Facebook')
    from hasaki_social_inbox.adapters import config
    from hasaki_social_inbox.provider_health import sending_error
    result['send_error']=sending_error(config('Facebook'))
    result['server_time']=str(now_datetime())
    result['user']=frappe.session.user
    result['full_name']=frappe.db.get_value('User',frappe.session.user,'full_name')
    from hasaki_social_inbox import business_policy
    result['capabilities']=business_policy.capabilities()
    result['agents']=lookup('User') if manager() else []
    if business_policy.enabled():
        for agent in result['agents']:agent['business_role']=business_policy.persona(agent['name'])
    result['available_staff_count']=len(w.eligible_users())
    return result


@frappe.whitelist(methods=['GET'])
def catalog(conversation,search=''):
    rows=c.products(conversation,search)
    for row in rows:row['image']=frappe.db.get_value('CRM Product',row.name,'image')
    return rows


@frappe.whitelist(methods=['GET'])
def product_record(conversation,product):
    c.context(conversation)
    item=frappe.get_doc('CRM Product',product);item.check_permission('read')
    if item.disabled:c.fail('Product is disabled')
    return {f:item.get(f) for f in ('name','product_code','product_name','standard_rate','image','custom_brand','custom_skin_type','custom_benefits','custom_ingredients','custom_usage_instructions')}


@frappe.whitelist(methods=['POST'])
def send_product(conversation,product,request_id):
    from hasaki_social_inbox.social_roles import require_chat
    require_chat()
    doc=c.context(conversation)
    if doc.platform not in ('Facebook','Demo'):c.fail('Product sending requires a Messenger conversation')
    item=frappe.get_doc('CRM Product',product);item.check_permission('read')
    if item.disabled:c.fail('Product is disabled')
    content='\n'.join(filter(None,(item.product_name,item.custom_benefits,item.custom_usage_instructions,
        'Giá: '+str(c.amount(item.standard_rate))+' VND')))
    result=s.send('Facebook',conversation,content,request_id)
    message=frappe.get_doc(s.MESSAGE,result['name']);message.message_origin='CRM Product'
    if result.get('duplicate'):
        previous=json.loads(message.attachments_json or '[]')
        if not previous or previous[0].get('product')!=product:c.fail('Request ID reused for a different product message')
        return result
    message.attachments_json=json.dumps([{'type':'product','product':item.name,'product_name':item.product_name,
        'price':str(c.amount(item.standard_rate)),'image':item.image,'brand':item.custom_brand}])
    s.internal(message).save(ignore_permissions=True)
    return result


@frappe.whitelist(methods=['GET'])
def lookup(doctype, search=''):
    require_staff()
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled() and doctype in ('Contact','CRM Lead','CRM Deal'):
        policy.require({'Contact':'contact','CRM Lead':'lead','CRM Deal':'deal'}[doctype])
    if doctype not in ('Contact','CRM Lead','CRM Deal','User') or not isinstance(search,str) or len(search)>100:
        c.fail('Unsupported lookup')
    if doctype=='User' and not manager():frappe.throw('Manager permission required',frappe.PermissionError)
    fields = {'Contact':['name','full_name','email_id','mobile_no'],
        'CRM Lead':['name','lead_name','email','mobile_no'],
        'CRM Deal':['name','lead_name','status','lead'], 'User':['name','full_name']}[doctype]
    filters={'enabled':1,'user_type':'System User'} if doctype=='User' else {}
    rows=frappe.get_list(doctype,filters=filters,or_filters={f:['like','%'+search+'%'] for f in fields},fields=fields,page_length=30)
    if doctype=='User':rows=[r for r in rows if app_permission(r.name)]
    return rows


def validate_identity(first_name,last_name,email,phone):
    first_name=s.text(first_name,100).strip()
    for value,limit in ((last_name,100),(email,140),(phone,30)):
        if not isinstance(value,str) or len(value)>limit:c.fail('Invalid customer details')
    if email:validate_email_address(email,throw=True)
    if phone and not re.fullmatch(r'[+\d ().-]{5,30}',phone):c.fail('Invalid phone number')
    return first_name,last_name.strip(),email.strip(),phone.strip()


@frappe.whitelist(methods=['POST'])
def save_customer(conversation, first_name='', last_name='', email='', phone='', identity_confirmed=0,
                  contact='', lead='', manual_owner='', contact_modified='', lead_modified='', action='create'):
    if str(identity_confirmed) not in ('1','True','true'):c.fail('Confirm customer identity before saving')
    if action not in ('create','create_lead','create_contact','link','edit'):c.fail('Invalid customer action')
    if action!='link':first_name,last_name,email,phone=validate_identity(first_name,last_name,email,phone)
    with s.inbound_transaction('Facebook'):
        doc=w.active(conversation,'Facebook',True)
        from hasaki_social_inbox import business_policy as policy
        if not policy.enabled() and doc.platform=='Demo' and action in ('create','create_lead','create_contact','edit') and not str(first_name).upper().startswith(('TEST - DEMO','TEST – DEMO')):
            first_name='TEST - DEMO '+first_name[:80]
        if policy.enabled():
            policy.require('intake' if action=='create_lead' else 'contact')
        if action=='create_lead' and policy.enabled():
            from hasaki_social_inbox.business import _new_lead
            created=_new_lead(doc,first_name);created.last_name=last_name;created.email=email or None;created.mobile_no=phone or None;created.save()
            return {'lead':created.name,'contact':doc.customer,'duplicate':False,'conversation_access':True}
        if action=='create_lead':
            result=w._create_lead(doc.name,first_name,last_name,email,phone,'Facebook',manual_owner)
            doc.reload()
            return {'contact':doc.customer,'lead':result['lead'],'duplicate':result['duplicate'],
                'conversation_access':bool(frappe.has_permission(s.CONVERSATION,'read',doc))}
        if action=='create' and doc.customer:
            # Successful retry returns the existing pair, never creates a second master.
            if not doc.lead:c.fail('Link the existing Lead before continuing')
            previous=frappe.get_doc('Contact',doc.customer);previous.check_permission('read')
            if (previous.first_name or '',previous.last_name or '',previous.email_id or '',previous.mobile_no or '') != (first_name,last_name,email,phone):
                c.fail('Customer already saved with different details. Review before editing')
            return {'contact':doc.customer,'lead':doc.lead,'duplicate':True}
        if action=='link':
            contact=contact or doc.customer;lead=lead or doc.lead
            if not contact and not lead:c.fail('Select the verified Contact or Lead')
            customer=frappe.get_doc('Contact',contact) if contact else None
            prospect=frappe.get_doc('CRM Lead',lead) if lead else None
            if customer:customer.check_permission('read')
            if prospect:prospect.check_permission('read')
            for a,b in (((customer.email_id,prospect.email),(customer.mobile_no,prospect.mobile_no)) if customer and prospect else []):
                if a and b and str(a).strip().casefold()!=str(b).strip().casefold():c.fail('Contact and Lead identity do not match')
            if doc.deal:
                deal=w.target(doc,'deal')
                if (lead and deal.lead!=lead) or (contact and deal.contact and deal.contact!=contact):c.fail('Existing Deal identity does not match')
            doc.customer=contact;doc.lead=lead;s.internal(doc).save(ignore_permissions=True)
        elif action=='edit':
            if not doc.customer or contact!=doc.customer or (lead or '')!=(doc.lead or ''):c.fail('Edit only the currently linked customer and Lead')
            customer=frappe.get_doc('Contact',contact,for_update=True);customer.check_permission('write');w.check_version(customer,contact_modified)
            prospect=frappe.get_doc('CRM Lead',lead,for_update=True) if lead else None
            if prospect:
                prospect.check_permission('write');w.check_version(prospect,lead_modified)
                if prospect.converted:c.fail('Customer already has a converted Lead. Edit Contact and Deal through their CRM records')
            customer.first_name=first_name;customer.last_name=last_name
            # Preserve secondary contact details; update only the primary entries.
            primary=next((r for r in customer.email_ids if r.is_primary),None)
            if primary and not email:customer.remove(primary)
            elif primary:primary.email_id=email;primary.is_primary=1
            elif email:customer.append('email_ids',{'email_id':email,'is_primary':1})
            primary_phone=next((r for r in customer.phone_nos if r.is_primary_mobile_no),None)
            if primary_phone and not phone:customer.remove(primary_phone)
            elif primary_phone:primary_phone.phone=phone;primary_phone.is_primary_mobile_no=1
            elif phone:customer.append('phone_nos',{'phone':phone,'is_primary_mobile_no':1})
            customer.save()
            if prospect:
                prospect.first_name=first_name;prospect.last_name=last_name;prospect.email=email or None;prospect.mobile_no=phone or None;prospect.save()
        else:
            if (doc.lead and action!='create_contact') or doc.deal:c.fail('Link the Contact for the existing CRM record instead of creating a duplicate')
            if action=='create_contact':
                if doc.customer:c.fail('A Contact is already linked')
                if doc.lead:
                    prospect=w.target(doc,'lead')
                    for actual,provided in ((prospect.email,email),(prospect.mobile_no,phone)):
                        if actual and provided and str(actual).strip().casefold()!=provided.casefold():c.fail('Contact details differ from the linked Lead')
            if not frappe.has_permission('Contact','create'):frappe.throw('Contact create permission required',frappe.PermissionError)
            for dt,field,value in (('Contact Email','email_id',email),('Contact Phone','phone',phone),('CRM Lead','email',email),('CRM Lead','mobile_no',phone)):
                match=frappe.db.exists(dt,{field:value}) if value else None
                if match and not(dt=='CRM Lead' and action=='create_contact' and match==doc.lead):c.fail('Matching customer details already exist. Verify and link existing records')
            customer=frappe.get_doc({'doctype':'Contact','first_name':first_name,'last_name':last_name,
                'email_ids':[{'email_id':email,'is_primary':1}] if email else [],
                'phone_nos':[{'phone':phone,'is_primary_mobile_no':1}] if phone else []})
            customer.insert()
            if policy.enabled() and doc.platform=='Demo':
                from hasaki_social_inbox.business import mark_demo_identity
                mark_demo_identity(doc,'Contact',customer.name)
            doc.customer=customer.name;s.internal(doc).save(ignore_permissions=True)
            if action!='create_contact':w._create_lead(doc.name,first_name,last_name,email,phone,'Facebook',manual_owner)
        doc.reload()
        from hasaki_social_inbox.crm02 import sync_profile_links
        sync_profile_links(doc)
        return {'contact':customer.name if customer else None,'lead':doc.lead,'duplicate':False,
            'conversation_access':bool(frappe.has_permission(s.CONVERSATION,'read',doc))}


@frappe.whitelist(methods=['POST'])
def add_consultation_note(conversation,note,request_id):
    with s.inbound_transaction('Facebook'):
        doc=w.active(conversation,'Facebook',True)
        if doc.lead or doc.deal:return w._add_note(conversation,note,request_id)
        from html import escape
        content='<p>'+escape(s.text(note,4000)).replace('\n','<br>')+'</p>'
        name=w.request_key(doc,'note',request_id)
        if frappe.db.exists('Comment',name):
            old=frappe.get_doc('Comment',name)
            if old.reference_doctype!=s.CONVERSATION or old.reference_name!=doc.name or old.content!=content:c.fail('Request ID reused with different note')
            return {'name':name,'duplicate':True}
        row=frappe.get_doc({'doctype':'Comment','name':name,'comment_type':'Comment','subject':'HSK CRM02 '+doc.name,
            'reference_doctype':s.CONVERSATION,'reference_name':doc.name,'content':content})
        row.flags.name_set=True;row.insert(ignore_permissions=True)
        return {'name':row.name,'duplicate':False}


@frappe.whitelist(methods=['POST'])
def checkout(conversation,items,preview_token,request_id,identity_confirmed=0,shipping_total=0):
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled() and not policy.technical(): c.fail('Sử dụng Xác nhận chốt đơn từ báo giá đã được khách đồng ý.')
    with s.inbound_transaction('Facebook'):
        doc=c.context(conversation,lock=True)
        if not doc.lead:c.fail('Save the customer and Lead before confirming an order')
        w.target(doc,'lead')
        result=c._create_order(conversation,items,preview_token,request_id,identity_confirmed,shipping_total)
        payment=c._create_pending_payment(conversation,result['order'],identity_confirmed)
        result['payment']=payment['payment']
        return result


def fulfillment_projection(row):
    """Purpose-scoped delivery snapshot. No CRM IDs, messages, skin or receipts."""
    from hasaki_social_inbox import business as x, crm02 as b, business_policy as p
    from hasaki_social_inbox.fulfilment import snapshot
    from contextlib import nullcontext
    actionable=bool(b.social_order(row))
    with (x.fulfillment_context(row) if actionable else nullcontext()):
        data={f:row.get(f) for f in ('name','order_date','status','payment_status','grand_total','shipping_total','discount_total','currency','source_store')}
        data['modified']=str(row.modified)
        shipping=snapshot(row.name)
        data.update({k:shipping.get(k) for k in ('shipping_address','shipping_method','shipping_note')})
        data['shipping_version']=shipping.get('version','')
        recipient=frappe.db.get_value('Contact',row.customer,['full_name','mobile_no'],as_dict=True) if row.customer else {}
        data['customer_info']={'display_name':(recipient or {}).get('full_name') or row.get('guest_full_name') or 'Khách hàng','phone':(recipient or {}).get('mobile_no') or row.get('guest_phone') or ''}
        data['items']=[]
        for item in row.items:
            values={f:item.get(f) for f in ('sku','qty','unit_price','discount_amount','line_total')}
            values['product_name']=frappe.db.get_value('CRM Product',item.product,'product_name') or item.sku
            data['items'].append(values)
        data['status_history']=[{f:h.get(f) for f in ('status','changed_at','changed_by')} for h in row.status_history]
        data['delivery_result']=b.delivery(row.name)
        data['capabilities']=p.capabilities()
        data['fulfillment_only']=True
        data['can_fulfill']=actionable
        return data


def social_role_is_warehouse():
    from hasaki_social_inbox.social_roles import persona
    return persona()=='warehouse'
