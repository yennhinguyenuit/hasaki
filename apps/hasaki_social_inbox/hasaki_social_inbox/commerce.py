"""Staff-reviewed Messenger orders using existing A4.8 documents unchanged.

No Contact/Payment creation, pipeline transition, public PDF URL or auto-send.
The signed preview binds prices, cart, CRM links, user and conversation for 10m.
"""
import hashlib
import hmac
import json
import re
import time
from functools import wraps
from decimal import Decimal, InvalidOperation
from html import escape

import frappe
from frappe.utils import now_datetime
from hasaki_social_inbox import services as s


def safe_pdf_operation(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (frappe.PermissionError, frappe.ValidationError):
            raise
        except Exception:
            # Credential-bearing locals must never reach an exception snapshot.
            # A previously committed Pending reservation stays for reconciliation.
            frappe.db.rollback()
            frappe.logger('hasaki_social_inbox').error('PDF operation failed; details suppressed')
            frappe.local.response['http_status_code'] = 500
            return {'ok':False,'message':'Không thể tạo hoặc gửi phiếu PDF. Kiểm tra cấu hình PDF và quyền trên server; không tự gửi lại yêu cầu Pending.'}
    return wrapped


def fail(message):
    frappe.throw(frappe._(message), frappe.ValidationError)


def test_customer(customer):
    from hasaki_social_inbox import business_policy as policy
    if customer and (policy.enabled() or frappe.conf.get('hasaki_messenger_sales_flow')):
        from hasaki_social_inbox.crm02 import read_record
        identity=read_record('DemoIdentity','Contact:'+customer)
        if identity and identity.get('platform')=='Demo': return True
    first=frappe.db.get_value('Contact',customer,'first_name') if customer else ''
    return str(first or '').upper().startswith(('TEST - DEMO','TEST – DEMO'))


def test_order(order):
    return 'TEST - DEMO' in str(order.source_store or '') or test_customer(order.customer)


def amount(value, maximum=Decimal('1000000000')):
    try:
        value = Decimal(str(value))
        if not value.is_finite() or value < 0 or value > maximum or value != value.quantize(Decimal('0.01')):
            raise InvalidOperation
        return value
    except (ValueError, TypeError, InvalidOperation):
        fail('Invalid monetary amount')


def context(conversation, lock=False, channel='Facebook'):
    doc = s.get_conversation(channel, conversation)
    if lock:
        doc = frappe.get_doc(s.CONVERSATION, doc.name, for_update=True)
        doc.check_permission('read')
    if lock and doc.status == 'Closed':
        fail('Reopen the conversation first')
    return doc


def verified_customer(doc, confirmed, require_order_permission=True):
    if str(confirmed) not in ('1', 'True', 'true') or not doc.customer:
        fail('Staff must verify the linked Contact with the customer before creating an order')
    frappe.get_doc('Contact', doc.customer).check_permission('read')
    for field, dt in (('lead', 'CRM Lead'), ('deal', 'CRM Deal')):
        if doc.get(field):
            frappe.get_doc(dt, doc.get(field)).check_permission('read')
    if doc.deal:
        deal = frappe.get_doc('CRM Deal', doc.deal,for_update=True)
        contacts = {r.contact for r in (deal.get('contacts') or []) if r.get('contact')}
        if deal.get('contact'): contacts.add(deal.contact)
        if contacts and doc.customer not in contacts:
            fail('Linked Deal belongs to a different Contact')
        if doc.lead and deal.get('lead') and doc.lead != deal.lead:
            fail('Linked Deal and Lead do not match')
    if require_order_permission and not frappe.has_permission('HSK Order', 'create'):
        frappe.throw('Order creation is not permitted', frappe.PermissionError)


@frappe.whitelist(methods=['GET'])
def products(conversation, search='', channel='Facebook'):
    from hasaki_social_inbox import business_policy as policy
    if policy.enabled(): policy.require('products')
    context(conversation, channel=channel)
    if not isinstance(search, str) or len(search) > 100:
        fail('Invalid product search')
    fields = ['name', 'product_code', 'product_name', 'standard_rate', 'custom_brand',
        'custom_skin_type', 'custom_benefits', 'custom_ingredients', 'custom_usage_instructions']
    return frappe.get_list('CRM Product', filters={'disabled': 0},
        or_filters={f: ['like', '%'+search+'%'] for f in ('product_code','product_name','custom_brand','custom_skin_type')},
        fields=fields, order_by='product_name', page_length=30)


def cart_rows(items):
    if isinstance(items, str):
        try: items = json.loads(items)
        except (TypeError, ValueError): fail('Invalid cart')
    if not isinstance(items, list) or not 1 <= len(items) <= 30:
        fail('Cart requires 1 to 30 products')
    rows = []; seen = set()
    for item in items:
        if not isinstance(item, dict) or set(item) != {'product', 'qty'}:
            fail('Only product and qty are accepted; prices come from CRM')
        name = item['product']
        if not isinstance(name, str) or name in seen:
            fail('Duplicate or invalid product')
        seen.add(name)
        qty = amount(item['qty'], Decimal('1000'))
        if qty <= 0 or qty != int(qty): fail('Quantity must be a positive whole number')
        product = frappe.get_doc('CRM Product', name); product.check_permission('read')
        if product.disabled or not product.product_code:
            fail('Product is disabled or has no SKU')
        price = amount(product.standard_rate or 0)
        rows.append({'product': product.name, 'sku': product.product_code,
            'product_name': product.product_name, 'qty': int(qty), 'unit_price': str(price),
            'discount_amount': '0', 'line_total': str(price*qty),
            'cost_price': str(amount(product.get('custom_cost_price') or 0))})
    quote=frappe.flags.get('hsk_checkout_quote')
    if quote:
        from hasaki_social_inbox.quotations import priced_rows
        rows=priced_rows(rows,quote)
    return rows


def snapshot(doc, items, shipping_total=0):
    rows = cart_rows(items); shipping = amount(shipping_total, Decimal('10000000'))
    total = sum(Decimal(r['line_total']) for r in rows) + shipping
    amount(total)
    return {'conversation': doc.name, 'user': frappe.session.user,
        'customer': doc.customer, 'lead': doc.lead, 'deal': doc.deal,
        'platform': doc.platform, 'account': doc.provider_account_id,
        'items': rows, 'shipping_total': str(shipping), 'grand_total': str(total), 'currency': 'VND'}


def signature(data, expiry):
    value = json.dumps([data, expiry], sort_keys=True, ensure_ascii=False, separators=(',',':'))
    return hmac.new(frappe.conf.encryption_key.encode(), value.encode(), hashlib.sha256).hexdigest()


@frappe.whitelist(methods=['POST'])
def preview_order(conversation, items, identity_confirmed=0, shipping_total=0, channel='Facebook'):
    doc = context(conversation, channel=channel); verified_customer(doc, identity_confirmed)
    data = snapshot(doc, items, shipping_total); expiry = int(time.time()) + 600
    public = dict(data)
    public['items'] = [{k:v for k,v in row.items() if k != 'cost_price'} for row in data['items']]
    public.pop('account'); public.pop('user')
    return {'preview': public, 'preview_token': str(expiry)+'.'+signature(data, expiry),
        'demo': doc.platform == 'Demo', 'creates_payment': False}


def order_prefix(doc):
    return 'social:'+('demo' if doc.platform == 'Demo' else 'messenger')+':'+doc.name+':'


@frappe.whitelist(methods=['POST'])
def create_order(conversation, items, preview_token, request_id, identity_confirmed=0, shipping_total=0, channel='Facebook'):
    s.check_channel(channel)
    with s.inbound_transaction(channel):
        return _create_order(conversation, items, preview_token, request_id, identity_confirmed, shipping_total, channel)


def _create_order(conversation, items, preview_token, request_id, identity_confirmed=0, shipping_total=0, channel='Facebook'):
    doc = context(conversation, lock=True, channel=channel); verified_customer(doc, identity_confirmed)
    if doc.platform == 'Demo':
        s.enabled_demo()
        from hasaki_social_inbox.demo_acceptance import permitted
        if not permitted(doc) or not test_customer(doc.customer):
            fail('Demo orders require an isolated demo site and a TEST Contact')
    if not isinstance(request_id, str) or not re.fullmatch(r'[A-Za-z0-9-]{16,64}', request_id):
        fail('Invalid order request ID')
    ikey = order_prefix(doc)+hashlib.sha256(request_id.encode()).hexdigest()[:32]
    # Unique integration_key remains the final cross-worker safeguard.
    with frappe.cache.lock('social-order-'+ikey, timeout=30, blocking_timeout=5):
        existing = frappe.db.get_value('HSK Order', {'integration_key': ikey}, 'name')
        if existing:
            order = linked_order(doc, existing)
            requested = cart_rows(items)
            expected = [(r['product'],r['qty']) for r in requested]
            actual = [(r.product,int(r.qty)) for r in order.items]
            if actual != expected or Decimal(str(order.shipping_total)) != amount(shipping_total):
                fail('Request ID reused with a different cart')
            return {'order': order.name, 'duplicate': True, 'payment_status': order.payment_status}
        data = snapshot(doc, items, shipping_total)
        try:
            expiry, sig = preview_token.split('.',1); expiry=int(expiry)
        except (ValueError, AttributeError): fail('Invalid preview token')
        if expiry < time.time() or expiry > time.time()+600 or not hmac.compare_digest(sig, signature(data, expiry)):
            fail('Preview expired or cart, prices or CRM links changed. Review a new preview')
        store='Messenger'+(' TEST - DEMO' if doc.platform=='Demo' or test_customer(doc.customer) or frappe.flags.get('hsk_social_order_is_test') else '')
        order = frappe.get_doc({'doctype':'HSK Order', 'source_channel':'Manual', 'source_store':store,
            'integration_key':ikey, 'external_order_id':request_id, 'customer':doc.customer,
            'lead':doc.lead, 'deal':doc.deal, 'order_date':now_datetime(), 'status':'Pending',
            'currency':'VND', 'grand_total':data['grand_total'], 'discount_total':sum(Decimal(r['discount_amount']) for r in data['items']),
            'shipping_total':data['shipping_total'], 'items':[{k:v for k,v in r.items() if k!='product_name'} for r in data['items']]})
        order.insert()  # Normal A4.8 controller and permissions; no ignore_permissions.
        return {'order':order.name,'duplicate':False,'payment_status':order.payment_status}


def linked_order(doc, name):
    order = frappe.get_doc('HSK Order', name); order.check_permission('read')
    if not doc.customer or order.customer != doc.customer or not (order.integration_key or '').startswith(order_prefix(doc)):
        frappe.throw('Order is not linked to this conversation and verified Contact', frappe.PermissionError)
    return order


@frappe.whitelist(methods=['GET'])
def orders(conversation, channel='Facebook'):
    doc = context(conversation, channel=channel)
    if not doc.customer: return []
    rows=frappe.get_list('HSK Order',filters={'integration_key':['like',order_prefix(doc)+'%'],'customer':doc.customer},
        fields=['name','status','payment_status','grand_total','order_date','modified'],order_by='creation desc',page_length=30)
    for row in rows:row['modified']=str(row.modified)
    return rows


def pdf_bytes(order, extra_html=""):
    # Generated HTML uses only escaped text. No remote URLs, images or local paths.
    from frappe.utils.pdf import get_pdf
    def e(value): return escape(str(value or ''), quote=True)
    def money(value): return '{:,.0f}'.format(Decimal(str(value or 0)))+' VND'
    rows = ''.join('<tr><td>'+e(r.sku)+'</td><td>'+e(frappe.db.get_value('CRM Product',r.product,'product_name'))+
        '</td><td>'+e(r.qty)+'</td><td>'+e(money(r.unit_price))+'</td><td>'+e(money(r.line_total))+'</td></tr>' for r in order.items)
    html = '<!doctype html><html><head><meta charset="utf-8"><style>body{font-family:DejaVu Sans,sans-serif;font-size:12px}table{border-collapse:collapse;width:100%}td,th{border:1px solid #aaa;padding:7px}</style></head><body>'+\
        ('<h1>TEST – DEMO · KHÔNG GIAO HÀNG / KHÔNG THU TIỀN</h1>' if test_order(order) else '')+\
        '<h1>HASAKI — PHIẾU XÁC NHẬN ĐƠN HÀNG</h1><p>Mã đơn: '+e(order.name)+'</p><p>Ngày: '+e(order.order_date)+\
        '</p><p>Trạng thái: '+e({'Pending':'Chờ xử lý','Processing':'Đang chuẩn bị','Shipping':'Đang giao','Completed':'Hoàn tất','Cancelled':'Đã hủy'}.get(order.status,order.status))+' · Thanh toán: '+e({'Pending':'Chưa thanh toán','Paid':'Đã thanh toán','Refunded':'Đã hoàn tiền','PartiallyRefunded':'Hoàn một phần'}.get(order.payment_status,order.payment_status))+\
        '</p><p>Phiếu xác nhận đặt hàng, không phải hóa đơn thuế hoặc chứng từ đã thanh toán.</p>'+\
        '<table><tr><th>SKU</th><th>Sản phẩm</th><th>SL</th><th>Đơn giá</th><th>Thành tiền</th></tr>'+rows+\
        '</table><p>Phí giao hàng: '+e(money(order.shipping_total))+'</p><h2>Tổng: '+e(money(order.grand_total))+'</h2></body></html>'
    from hasaki_social_inbox.fulfilment import snapshot
    shipping=snapshot(order.name)
    if shipping:
        html=html.replace('</body>', '<h3>Giao hàng</h3><p>'+e(shipping.get('shipping_address'))+'</p><p>'+e(shipping.get('shipping_method'))+'</p><p>'+e(shipping.get('shipping_note'))+'</p></body>')
    if extra_html: html=html.replace('</body>', extra_html+'</body>')
    data = get_pdf(html, options={'disable-local-file-access':'','disable-javascript':'','encoding':'UTF-8'})
    if not data.startswith(b'%PDF-') or len(data)>10*1024*1024: fail('Invalid PDF output')
    return data


@frappe.whitelist(methods=['POST'])
@safe_pdf_operation
def download_confirmation(conversation, order, channel='Facebook'):
    doc = context(conversation, channel=channel); value = linked_order(doc, order)
    if not frappe.has_permission('HSK Order','print',doc=value):
        frappe.throw('Print permission required',frappe.PermissionError)
    frappe.local.response.update({'type':'pdf','filename':value.name+'.pdf','filecontent':pdf_bytes(value),'display_content_as':'attachment'})
    from hasaki_social_inbox.messenger_settings import no_store
    no_store()


def require_window(doc):
    latest = frappe.db.get_value(s.MESSAGE, {'conversation':doc.name,'direction':'Inbound'},'sent_at',order_by='sent_at desc')
    if not latest or not 0 <= (now_datetime()-frappe.utils.get_datetime(latest)).total_seconds() < 86400:
        fail('A customer message within the last 24 hours is required')


@frappe.whitelist(methods=['POST'])
@safe_pdf_operation
def send_confirmation(conversation, order, request_id, channel='Facebook'):
    from hasaki_social_inbox.social_roles import require_chat
    require_chat()
    doc = context(conversation, lock=True, channel=channel); value = linked_order(doc,order)
    if doc.platform=='Demo':
        if not frappe.has_permission('HSK Order','print',doc=value):frappe.throw('Print permission required',frappe.PermissionError)
        if not isinstance(request_id,str) or not re.fullmatch(r'[A-Za-z0-9-]{16,64}',request_id):fail('Invalid request ID')
        demo_key=s.key('Demo',doc.provider_account_id,'Outbound',doc.name,request_id)
        if frappe.db.exists(s.MESSAGE,demo_key):
            previous=frappe.get_doc(s.MESSAGE,demo_key);info=json.loads(previous.attachments_json or '[]')
            if not info or info[0].get('order')!=value.name:fail('Request ID reused with another order')
            return {'name':demo_key,'delivery_status':previous.delivery_status,'duplicate':True,'demo':True}
        from hasaki_social_inbox.attachments import send_binary
        return send_binary(conversation,pdf_bytes(value),value.name+'.pdf',request_id,order=value.name)
    if doc.platform!='Facebook': fail('PDF sending requires a live Messenger conversation')
    if not frappe.has_permission('HSK Order','print',doc=value):
        frappe.throw('Print permission required',frappe.PermissionError)
    from hasaki_social_inbox.adapters import configured
    cfg = configured('Facebook',sending=True,account=doc.provider_account_id)
    require_window(doc)
    if not isinstance(request_id,str) or not re.fullmatch(r'[A-Za-z0-9-]{16,64}',request_id): fail('Invalid request ID')
    key = s.key('Facebook',doc.provider_account_id,'Outbound',doc.name,request_id)
    content = ('TEST – DEMO · ' if test_order(value) else '')+'Phiếu xác nhận đơn hàng '+value.name
    with frappe.cache.lock('social-send-'+key,timeout=90,blocking_timeout=5):
        if frappe.db.exists(s.MESSAGE,key):
            old=frappe.get_doc(s.MESSAGE,key)
            if old.message_content!=content: fail('Request ID reused with different content')
            return {'name':key,'delivery_status':old.delivery_status,'duplicate':True}
        data = pdf_bytes(value)
        msg=frappe.get_doc({'doctype':s.MESSAGE,'name':key,'message_key':key,'conversation':doc.name,
            'external_message_id':request_id,'direction':'Outbound','sender':frappe.session.user,
            'message_content':content,'sent_at':now_datetime(),'delivery_status':'Pending','message_origin':'CRM PDF',
            'attachments_json':json.dumps([{'type':'file','order':value.name,'filename':value.name+'.pdf'}])})
        msg.flags.name_set=True;s.internal(msg).insert(ignore_permissions=True)
        frappe.db.commit()  # Reserve before any provider request. Never auto-retry unknown sends.
        from hasaki_social_inbox.adapters.messenger import send_pdf
        from hasaki_social_inbox.messenger_events import echo_metadata,RANK,replay_pending
        result=send_pdf(cfg,doc.external_user_id,data,value.name+'.pdf',echo_metadata(key))
        msg=frappe.get_doc(s.MESSAGE,key,for_update=True)
        if msg.delivery_status=='Pending' or RANK.get(result['status'],0)>RANK.get(msg.delivery_status,0):
            msg.delivery_status=result['status']
        msg.provider_message_id=result.get('id') or msg.provider_message_id
        msg.error_code=result.get('error') if msg.delivery_status in ('Pending','Failed') else None
        s.internal(msg).save(ignore_permissions=True);frappe.db.commit()
        if msg.provider_message_id:
            with s.inbound_transaction('Facebook'): replay_pending(doc.provider_account_id,doc.external_user_id)
        return {'name':key,'delivery_status':msg.delivery_status,'duplicate':False}


@frappe.whitelist(methods=['POST'])
def create_pending_payment(conversation,order,identity_confirmed=0,channel='Facebook'):
    s.check_channel(channel)
    with s.inbound_transaction(channel):return _create_pending_payment(conversation,order,identity_confirmed,channel)


def _create_pending_payment(conversation,order,identity_confirmed=0,channel='Facebook'):
    doc=context(conversation,lock=True,channel=channel);verified_customer(doc,identity_confirmed)
    if doc.platform=='Demo':
        s.enabled_demo()
        from hasaki_social_inbox.demo_acceptance import permitted
        if not permitted(doc) or not test_customer(doc.customer):
            fail('Demo payments require an isolated demo site and a TEST Contact')
    value=linked_order(doc,order)
    value=frappe.get_doc('HSK Order',value.name,for_update=True)
    value.check_permission('read')
    if not frappe.has_permission('HSK Payment','create'):frappe.throw('Payment create permission required',frappe.PermissionError)
    key='social-pending:'+value.integration_key
    previous=frappe.db.get_value('HSK Payment',{'payment_integration_key':key},'name')
    if previous:
        payment=frappe.get_doc('HSK Payment',previous);payment.check_permission('read')
        return {'payment':payment.name,'status':payment.status,'duplicate':True}
    existing=frappe.db.sql('SELECT name FROM `tabHSK Payment` WHERE `order`=%s FOR UPDATE',(value.name,))
    if value.payment_status!='Pending' or value.status=='Cancelled' or existing:
        fail('Review existing payments before creating another payment reservation')
    payment=frappe.get_doc({'doctype':'HSK Payment','order':value.name,'amount':value.grand_total,
        'payment_method':'TEST - DEMO / no collection' if test_customer(doc.customer) else 'Pending customer confirmation',
        'status':'Pending','payment_integration_key':key})
    payment.insert()  # Existing A4.8 aggregate/controller; never mark Paid here.
    return {'payment':payment.name,'status':payment.status,'duplicate':False}
