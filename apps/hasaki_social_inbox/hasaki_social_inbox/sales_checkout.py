"""One atomic customer/recipient/checkout action; stable Messenger identity."""
import hashlib,json,time,uuid,hmac
from decimal import Decimal
import frappe
from frappe.utils import now_datetime,validate_email_address
from hasaki_social_inbox import services as s,commerce as c,workflow as w,crm02 as b,payments as pay,social_flow as flow

FIELDS=('customer_name','phone','email','recipient_name','recipient_phone','address_line1','ward','district','city','country','shipping_note')


def draft(doc):
    old=b.read_record('CustomerDetails',doc.name) or {}
    lead=frappe.get_doc('CRM Lead',doc.lead) if doc.lead else None
    contact=frappe.get_doc('Contact',doc.customer) if doc.customer else None
    values={k:old.get(k,'') for k in FIELDS}
    values['customer_name']=(lead.lead_name or lead.first_name) if lead else contact.full_name if contact else values['customer_name']
    values['phone']=(contact.mobile_no if contact else None) or (lead.mobile_no if lead else None) or values['phone']
    values['email']=(contact.email_id if contact else None) or (lead.email if lead else None) or values['email']
    values['country']=values['country'] or ('Vietnam' if frappe.db.exists('Country','Vietnam') else '')
    values['version']=old.get('version','')
    return values


def clean(values,checkout=False):
    if isinstance(values,str):values=json.loads(values)
    if not isinstance(values,dict):c.fail('Thông tin khách hàng không hợp lệ.')
    result={}
    for key in FIELDS:
        value=values.get(key,'')
        if not isinstance(value,str) or len(value)> (1000 if key in ('shipping_note','address_line1') else 150) or any(ord(ch)<32 and ch not in '\n\t' for ch in value):c.fail('Thông tin quá dài hoặc không hợp lệ: '+key)
        result[key]=value.strip()
    if not result['customer_name']:c.fail('Nhập họ tên khách hàng.')
    if result['email'] and not validate_email_address(result['email']):c.fail('Email không hợp lệ.')
    import re
    for key in ('phone','recipient_phone'):
        if result[key]:
            from hasaki_social_inbox.shipping_extraction import phone
            normalized=phone(result[key])
            if not normalized:c.fail('Số điện thoại Việt Nam không hợp lệ.')
            result[key]=normalized
    if checkout and (not result['phone'] or not result['address_line1'] or not result['city'] or not result['country']):c.fail('Bổ sung điện thoại, địa chỉ, tỉnh/thành và quốc gia để giao hàng.')
    if result['country'] and not frappe.db.exists('Country',result['country']):c.fail('Quốc gia chưa có trong Master Data.')
    result['version']=str(values.get('version',''))
    return result


@frappe.whitelist(methods=['GET'])
def prepare(conversation,quote=''):
    flow.require_sales();doc=w.active(conversation,'Facebook',True)
    from hasaki_social_inbox.profiles import load
    from hasaki_social_inbox import quotations as quotations
    choices=[q for q in quotations.listing(doc) if q.get('current_journey') is not False]
    selected=quote or (choices[0]['name'] if choices else '')
    quoted=w.read_quote(doc,selected) if selected else None
    return {'quotes':choices,'quote':selected,'quote_summary':{k:quoted.get(k) for k in ('code','revision','discount_percent','shipping_total','grand_total','items')} if quoted else None,'quote_shipping':quoted['shipping_total'] if quoted else None,'customer':draft(doc),'facebook_name':load(doc.name).get('facebook_name',''),'practice_allowed':bool(frappe.conf.get('hasaki_social_payment_simulation')),
            'methods':[{'value':'COD','label':'COD — thu khi giao hàng'},{'value':'Bank Transfer','label':'Banking — chờ thanh toán đủ'}]}


def save_details(doc,values,contact=False,require_shipping=True):
    values=clean(values,contact and require_shipping);old=b.read_record('CustomerDetails',doc.name) or {}
    if values['version']!=old.get('version',''):c.fail('Thông tin đã thay đổi; mở lại dialog trước khi lưu.')
    lead=frappe.get_doc('CRM Lead',doc.lead)
    previous_sync=frappe.flags.get('hsk_sales_customer_sync')
    frappe.flags.hsk_sales_customer_sync={'conversation':doc.name,'lead':doc.lead,'actor':frappe.session.user}
    try:
        lead.check_permission('write')
        lead.first_name=values['customer_name'];lead.last_name='';lead.email=values['email'] or None;lead.mobile_no=values['phone'] or None;lead.save()
    finally:frappe.flags.hsk_sales_customer_sync=previous_sync
    customer=None
    if doc.customer:
        customer=frappe.get_doc('Contact',doc.customer);customer.check_permission('write')
    elif contact:
        customer=frappe.get_doc({'doctype':'Contact','first_name':values['customer_name']})
    if customer:
        customer.first_name=values['customer_name'];customer.last_name=''
        # Explicit verified details on this identity only, never merge by name/phone.
        if values['phone']:
            entry=next((r for r in customer.phone_nos if r.phone==values['phone']),None)
            if not entry:entry=customer.append('phone_nos',{'phone':values['phone']})
            for r in customer.phone_nos:r.is_primary_mobile_no=int(r==entry)
        if values['email']:
            entry=next((r for r in customer.email_ids if r.email_id==values['email']),None)
            if not entry:entry=customer.append('email_ids',{'email_id':values['email']})
            for r in customer.email_ids:r.is_primary=int(r==entry)
        customer.save() if not customer.is_new() else customer.insert()
        if doc.customer!=customer.name:doc.customer=customer.name;s.internal(doc).save(ignore_permissions=True)
        if doc.platform=='Demo':b.write_record('DemoIdentity','Contact:'+customer.name,'Contact',customer.name,{'conversation':doc.name,'platform':'Demo'})
    address=None
    if contact and require_shipping:
        if old.get('address'):
            address=frappe.get_doc('Address',old['address']);address.check_permission('write')
            if not any(v.link_doctype=='Contact' and v.link_name==customer.name for v in address.links):c.fail('Địa chỉ không thuộc Contact của hội thoại.')
        else:
            address=frappe.get_doc({'doctype':'Address','address_title':values['recipient_name'] or values['customer_name'],'address_type':'Shipping',
                'links':[{'link_doctype':'Contact','link_name':customer.name}]})
        for key in ('address_line1','city','country'):address.set(key,values[key])
        address.address_line2=', '.join(v for v in (values['ward'],values['district']) if v)
        address.phone=values['recipient_phone'] or values['phone'];address.email_id=values['email']
        address.save() if not address.is_new() else address.insert()
    if doc.deal:
        deal=frappe.get_doc('CRM Deal',doc.deal);deal.check_permission('write')
        deal.first_name=values['customer_name'];deal.last_name='';deal.email=values['email'] or None;deal.mobile_no=values['phone'] or None;deal.save()
    identity=b.read_record('MessengerIdentity',doc.lead)
    if identity:
        identity['crm_name_edited']=True;b.write_record('MessengerIdentity',doc.lead,'CRM Lead',doc.lead,identity,replace=True)
    result={**values,'conversation':doc.name,'lead':doc.lead,'customer':doc.customer,'address':address.name if address else old.get('address'),
            'version':uuid.uuid4().hex,'updated_by':frappe.session.user,'updated_at':str(now_datetime())}
    b.write_record('CustomerDetails',doc.name,s.CONVERSATION,doc.name,result,replace=True)
    return result


@frappe.whitelist(methods=['POST'])
def save_customer(conversation,values):
    flow.require_sales()
    with s.inbound_transaction('Facebook'):
        doc=frappe.get_doc(s.CONVERSATION,conversation,for_update=True);doc.check_permission('write')
        if not doc.lead:c.fail('Chờ hệ thống tiếp nhận Lead; tải lại hội thoại.')
        return save_details(doc,values)



@frappe.whitelist(methods=['POST'])
def qualify(conversation,identity_confirmed=0):
    """Explicit staff qualification before an optional quotation; no Order/payment."""
    flow.require_sales()
    if str(identity_confirmed) not in ('1','True','true'):c.fail('Xác nhận thông tin khách trước khi tạo cơ hội/báo giá.')
    with s.inbound_transaction('Facebook'):
        doc=frappe.get_doc(s.CONVERSATION,conversation,for_update=True);doc.check_permission('write')
        if not doc.lead:c.fail('Chờ hệ thống tiếp nhận Lead từ tin nhắn mới.')
        if doc.customer and doc.deal:
            c.verified_customer(doc,1);return {'customer':doc.customer,'deal':doc.deal,'duplicate':True}
        save_details(doc,draft(doc),contact=True,require_shipping=False);doc.reload()
        old=frappe.flags.get('hsk_qualify_conversation');frappe.flags.hsk_qualify_conversation=doc.name
        try:w._convert_lead(doc.name,1)
        finally:frappe.flags.hsk_qualify_conversation=old
        doc.reload();return {'customer':doc.customer,'lead':doc.lead,'deal':doc.deal,'duplicate':False}


def cart(doc,items,quote=''):
    if not quote:
        from hasaki_social_inbox.quotations import listing
        if any(q.get('current_journey') is not False for q in listing(doc)):
            c.fail('Hội thoại đã có báo giá. Chọn phiên bản báo giá trước khi chốt đơn; thay đổi điều kiện bán hàng cần một phiên bản mới.')
    if quote:
        q=w.read_quote(doc,quote)
        if q.get('version')==2 and q['lead']!=doc.lead:c.fail('Báo giá thuộc lượt tư vấn trước; lập báo giá mới cho lượt hiện tại.')
        rows=[{'product':i['product'],'qty':i['qty']} for i in q['items']]
        if (json.loads(items) if isinstance(items,str) else items):
            selected=c.cart_rows(items)
            if [(x['product'],x['qty']) for x in selected]!=[(x['product'],x['qty']) for x in c.cart_rows(rows)]:c.fail('Giỏ hàng khác báo giá đã chọn.')
        return rows
    if isinstance(items,str):items=json.loads(items)
    c.cart_rows(items)
    return items


def payload(doc,items,values,payment_method,shipping_total,is_test,quote=''):
    if payment_method not in ('COD','Bank Transfer'):c.fail('Chọn COD hoặc Banking.')
    if is_test and not frappe.conf.get('hasaki_social_payment_simulation'):c.fail('Site chưa bật thực hành thanh toán.')
    details=clean(values,True);rows=c.cart_rows(items);shipping=c.amount(shipping_total)
    if quote:
        from hasaki_social_inbox.quotations import priced_rows
        quoted=w.read_quote(doc,quote);rows=priced_rows(rows,quoted)
        if shipping!=c.amount(quoted['shipping_total']):c.fail('Phí vận chuyển khác báo giá; lập phiên bản mới hoặc sửa lại phí.')
    return {'conversation':doc.name,'lead':doc.lead,'deal':doc.deal,'customer':doc.customer,'details':details,'items':rows,
        'shipping_total':str(shipping),'grand_total':str(sum((c.amount(i['line_total']) for i in rows),Decimal(0))+shipping),
        'payment_method':payment_method,'is_test':bool(is_test),'quote':quote}


@frappe.whitelist(methods=['POST'])
def preview(conversation,items,values,payment_method='COD',shipping_total=0,is_test=1,quote=''):
    flow.require_sales();doc=w.active(conversation,'Facebook',True)
    selected=cart(doc,items,quote);value=payload(doc,selected,values,payment_method,shipping_total,str(is_test) in ('1','True','true'),quote)
    expiry=int(time.time())+600
    return {'preview':value,'preview_token':str(expiry)+'.'+c.signature(value,expiry)}


@frappe.whitelist(methods=['POST'])
def confirm(conversation,items,values,preview_token,request_id,payment_method='COD',shipping_total=0,is_test=1,quote='',customer_confirmed=0):
    flow.require_sales()
    if str(customer_confirmed) not in ('1','True','true'):c.fail('Sale cần xác nhận thông tin với khách hàng trước khi tạo đơn.')
    pay.request_id(request_id)
    with s.inbound_transaction('Facebook'):
        doc=frappe.get_doc(s.CONVERSATION,conversation,for_update=True);doc.check_permission('write')
        selected=cart(doc,items,quote);value=payload(doc,selected,values,payment_method,shipping_total,str(is_test) in ('1','True','true'),quote)
        fingerprint=hashlib.sha256(json.dumps({'items':selected,'details':value['details'],'method':payment_method,'shipping':str(shipping_total),'test':value['is_test'],'quote':quote},sort_keys=True,default=str).encode()).hexdigest()
        previous=b.read_record('CheckoutCycle',doc.lead)
        if previous:
            if previous['fingerprint']!=fingerprint:c.fail('Lead đã có đơn xác nhận; mở đơn hiện có, không tạo đơn thứ hai bằng cách bấm lại.')
            return dict(previous,duplicate=True)
        try:expiry,sig=preview_token.split('.',1);expiry=int(expiry)
        except (ValueError,AttributeError):c.fail('Preview token không hợp lệ.')
        if expiry<time.time() or expiry>time.time()+600 or not hmac.compare_digest(sig,c.signature(value,expiry)):c.fail('Thông tin hoặc giá đã thay đổi; xem trước lại.')
        details=save_details(doc,value['details'],True);doc.reload()
        if not doc.deal:
            old=frappe.flags.get('hsk_qualify_conversation');frappe.flags.hsk_qualify_conversation=doc.name
            try:w._convert_lead(doc.name,1)
            finally:frappe.flags.hsk_qualify_conversation=old
            doc.reload()
        deal=frappe.get_doc('CRM Deal',doc.deal);deal.check_permission('write')
        if deal.status in ('Won','Lost'):c.fail('Deal đã kết thúc; cần một lượt tư vấn mới.')
        deal.deal_owner=frappe.session.user;deal.status='Ready to Close';deal.save()
        old={k:frappe.flags.get(k) for k in ('hsk_confirm_sale','hsk_pending_payment_order','hsk_payment_request_order','hsk_social_order_is_test','hsk_checkout_quote')}
        try:
            frappe.flags.hsk_confirm_sale=doc.name;frappe.flags.hsk_social_order_is_test=value['is_test']
            frappe.flags.hsk_checkout_quote=w.read_quote(doc,quote) if quote else None
            inner=c.preview_order(doc.name,selected,1,shipping_total)
            created=c._create_order(doc.name,selected,inner['preview_token'],request_id,1,shipping_total)
            frappe.flags.hsk_pending_payment_order=created['order'];payment=c._create_pending_payment(doc.name,created['order'],1)
            frappe.flags.hsk_payment_request_order=created['order']
            pending=frappe.get_doc('HSK Payment',payment['payment']);pending.payment_method=payment_method;pending.save()
        finally:
            for k,v in old.items():frappe.flags[k]=v
        order=frappe.get_doc('HSK Order',created['order']);version=uuid.uuid4().hex
        shipping={'conversation':doc.name,'shipping_address':', '.join(v for v in (details['address_line1'],details['ward'],details['district'],details['city'],details['country']) if v),
            'shipping_method':'Giao hàng tiêu chuẩn','shipping_note':details['shipping_note'],'version':version,'updated_by':frappe.session.user,'updated_at':str(now_datetime()),
            'recipient_name':details['recipient_name'] or details['customer_name'],'recipient_phone':details['recipient_phone'] or details['phone'],'address':details['address']}
        pay.save_record('Shipping',version,order.name,shipping)
        result={'conversation':doc.name,'lead':doc.lead,'deal':doc.deal,'customer':doc.customer,'address':details['address'],'order':order.name,'payment':pending.name,
                'payment_method':payment_method,'is_test':value['is_test'],'fingerprint':fingerprint,'request_id':request_id,'created_by':frappe.session.user,'created_at':str(now_datetime())}
        if quote:
            result.update(quote=quote,quote_revision=w.read_quote(doc,quote).get('revision'))
        b.write_record('CheckoutOrder',order.name,'HSK Order',order.name,result)
        b.write_record('CheckoutCycle',doc.lead,'CRM Lead',doc.lead,result)
        # Native Deal totals/products are synchronized from the confirmed Order snapshot.
        deal.reload();deal.set('products',[])
        for i in order.items:
            if deal.meta.has_field('products'):deal.append('products',{'product_code':i.product,'product_name':frappe.db.get_value('CRM Product',i.product,'product_name'),'qty':i.qty,'rate':i.unit_price,'discount_percentage':0,'discount_amount':i.discount_amount,'amount':i.line_total,'net_amount':i.line_total})
        if deal.meta.has_field('products'):
            deal.total=deal.net_total=deal.deal_value=deal.expected_deal_value=Decimal(str(order.grand_total));deal.currency='VND';deal.exchange_rate=1;deal.save()
        if payment_method=='COD':result['warehouse']=flow.release(order.name)
        from hasaki_social_inbox.commerce_notifications import queue
        queue(order.name,'created')
        return dict(result,duplicate=False)
