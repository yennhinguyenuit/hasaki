"""Conversation-scoped quotations: immutable revisions before Contact/Deal."""
import hmac
import json
import time
from decimal import Decimal

import frappe
from frappe.utils import now_datetime, format_datetime, add_days
from hasaki_social_inbox import commerce as c, crm02 as b, workflow as w, services as s, documents as d


def priced_rows(rows, quote):
    """Revalidate native catalog price, then carry only signed discounts forward."""
    from frappe.utils import get_datetime
    if quote.get('valid_until') and get_datetime(quote['valid_until']) < now_datetime():
        c.fail('Báo giá đã hết hạn; lập phiên bản mới trước khi chốt đơn.')
    if len(rows)!=len(quote['items']):c.fail('Giỏ hàng khác báo giá.')
    result=[]
    for row, quoted in zip(rows,quote['items']):
        if (row['product'],row['qty'],Decimal(row['unit_price'])) != (quoted['product'],quoted['qty'],Decimal(quoted['unit_price'])):
            c.fail('Sản phẩm, số lượng hoặc giá đã thay đổi; xem lại báo giá.')
        discount=c.amount(quoted.get('discount_amount',0))
        gross=Decimal(row['unit_price'])*row['qty']
        if discount>gross:c.fail('Giảm giá không hợp lệ.')
        result.append(dict(row,discount_amount=str(discount),line_total=str(gross-discount)))
    return result


def scope(conversation, write=False):
    from hasaki_social_inbox.social_flow import require_sales
    require_sales()
    doc = w.active(conversation, 'Facebook', write)
    if not doc.lead: c.fail('Chờ tiếp nhận Lead trước khi lập báo giá.')
    w.target(doc, 'deal' if doc.deal else 'lead', 'write' if write else 'read')
    if write and doc.deal and frappe.db.get_value('CRM Deal',doc.deal,'status') in ('Won','Lost'):
        c.fail('Cơ hội đã kết thúc; chỉ xem lại báo giá đã lưu.')
    return doc


def payload(doc, items, shipping_total=0, discount_percent=0, validity_days=7, notes=''):
    rows = c.cart_rows(items)
    percent = c.amount(discount_percent, Decimal(100)); shipping = c.amount(shipping_total, Decimal(10_000_000))
    try: days = int(validity_days)
    except (ValueError, TypeError): c.fail('Thời hạn báo giá không hợp lệ.')
    if str(days) != str(validity_days) or not 1 <= days <= 90: c.fail('Thời hạn báo giá từ 1 đến 90 ngày.')
    if not isinstance(notes, str) or len(notes)>2000: c.fail('Ghi chú tối đa 2.000 ký tự.')
    for row in rows:
        row.pop('cost_price', None)
        discount = (Decimal(row['line_total']) * percent / 100).quantize(Decimal('1'))
        row['discount_amount'] = str(discount); row['line_total'] = str(Decimal(row['line_total']) - discount)
    lead = frappe.get_doc('CRM Lead', doc.lead)
    return {'version':2, 'conversation':doc.name, 'lead':doc.lead, 'customer':doc.customer, 'deal':doc.deal,
        'customer_name':lead.lead_name or lead.first_name, 'items':rows, 'discount_percent':str(percent), 'shipping_total':str(shipping),
        'grand_total':str(sum(Decimal(r['line_total']) for r in rows)+shipping), 'validity_days':days, 'notes':notes.strip(), 'currency':'VND',
        'test_demo':doc.platform=='Demo' or c.test_customer(doc.customer)}


@frappe.whitelist(methods=['POST'])
def preview(conversation, items, shipping_total=0, discount_percent=0, validity_days=7, notes=''):
    doc=scope(conversation); value=payload(doc,items,shipping_total,discount_percent,validity_days,notes); expiry=int(time.time())+600
    return {'preview':value,'preview_token':str(expiry)+'.'+c.signature(value,expiry)}


@frappe.whitelist(methods=['POST'])
def save(conversation,items,preview_token,request_id,shipping_total=0,discount_percent=0,validity_days=7,notes=''):
    with s.inbound_transaction('Facebook'):
        doc=scope(conversation, True); key=w.request_key(doc,'quote-v2',request_id)
        value=payload(doc,items,shipping_total,discount_percent,validity_days,notes)
        old=b.read_record('Quotation',key)
        if old:
            if old['input']!=value:c.fail('Mã yêu cầu đã dùng cho nội dung khác.')
            return {'quote':key,'duplicate':True,'total':old['grand_total']}
        try: expiry,sig=preview_token.split('.',1);expiry=int(expiry)
        except (AttributeError,ValueError):c.fail('Xem trước báo giá không hợp lệ.')
        if not time.time()<=expiry<=time.time()+600 or not hmac.compare_digest(sig,c.signature(value,expiry)):c.fail('Thông tin hoặc giá đã thay đổi; xem trước lại báo giá.')
        revision=frappe.db.count('Comment',{'reference_doctype':s.CONVERSATION,'reference_name':doc.name,'subject':'HSK CRM02 Quotation'})+1
        now=now_datetime(); data=dict(value,input=value,revision=revision,code='BG-'+key[-12:].upper()+'-V'+str(revision),created_at=str(now),created_by=frappe.session.user,
            advisor=frappe.db.get_value('User',frappe.session.user,'full_name'),valid_until=str(add_days(now,value['validity_days'])))
        data['items']=d.snapshot_items(data['items'])
        b.write_record('Quotation',key,s.CONVERSATION,doc.name,data)
        return {'quote':key,'duplicate':False,'total':value['grand_total'],'revision':revision}


def read(doc,key):
    value=b.read_record('Quotation',key)
    if not value:return None
    if not frappe.has_permission(s.CONVERSATION,'read',doc.name):
        frappe.throw('Không có quyền đọc hội thoại.',frappe.PermissionError)
    previous=b.read_record('PreviousJourney',doc.name+':'+str(value['lead'])) if value['lead']!=doc.lead else None
    if value['conversation']!=doc.name or (value['lead']!=doc.lead and not (previous and previous.get('lead')==value['lead'] and previous.get('conversation')==doc.name)):
        frappe.throw('Báo giá không thuộc hội thoại.',frappe.PermissionError)
    return value


def listing(doc):
    result=[]
    for row in frappe.get_all('Comment',filters={'reference_doctype':s.CONVERSATION,'reference_name':doc.name,'subject':'HSK CRM02 Quotation'},fields=['name','creation','owner'],order_by='creation desc',limit=100):
        # Read the signed record, not unchecked Comment content.
        import re
        from html import unescape
        raw=json.loads(unescape(re.fullmatch(r'<pre>(.*?)</pre>',frappe.get_doc('Comment',row.name).content,re.S).group(1)))
        value=read(doc,raw['key'])
        result.append({'name':value['key'],'creation':row.creation,'owner':row.owner,'revision':value['revision'],'code':value['code'],'current_journey':value['lead']==doc.lead})
    return result


def document(value):
    return {'title':'BÁO GIÁ SẢN PHẨM','code':value['code'],'date':format_datetime(value['created_at'],'dd/MM/yyyy HH:mm'),
        'customer_name':value['customer_name'],'items':value['items'],'subtotal':str(sum(Decimal(r['unit_price'])*r['qty'] for r in value['items'])),
        'discount_total':str(sum(Decimal(r['discount_amount']) for r in value['items'])),'shipping_total':value['shipping_total'],'grand_total':value['grand_total'],
        'is_test':value['test_demo'],'details':[('Phiên bản',str(value['revision'])),('Có hiệu lực đến',format_datetime(value['valid_until'],'dd/MM/yyyy HH:mm')),('Tư vấn viên',value['advisor'])],
        'notes':value['notes']}


def get_artifact(doc,key):
    value=read(doc,key)
    if not value:c.fail('Báo giá cũ chưa có mẫu ảnh; lập phiên bản báo giá mới.')
    return d.artifact('quote:'+key,s.CONVERSATION,doc.name,document(value),'png')


@frappe.whitelist(methods=['POST'])
@c.safe_pdf_operation
def download(conversation,quote):
    doc=scope(conversation);record,data=get_artifact(doc,quote)
    frappe.local.response.update(type='download',filename=record['filename'],filecontent=data,display_content_as='attachment')
    from hasaki_social_inbox.messenger_settings import no_store
    no_store()


@frappe.whitelist(methods=['POST'])
@c.safe_pdf_operation
def send(conversation,quote,request_id='',identity_confirmed=0):
    doc=scope(conversation)
    if str(identity_confirmed) not in ('1','True','true'):c.fail('Xác nhận đúng hội thoại trước khi gửi báo giá.')
    value=read(doc,quote)
    if not value:c.fail('Báo giá cũ chưa có mẫu ảnh; lập phiên bản mới.')
    if value['lead']!=doc.lead:c.fail('Báo giá thuộc lượt tư vấn trước; chỉ xem lại hoặc lập phiên bản mới cho lượt hiện tại.')
    record,data=get_artifact(doc,quote)
    # One immutable revision sends once even if another browser supplies a new request ID.
    from hasaki_social_inbox.attachments import send_binary
    return send_binary(doc.name,data,record['filename'],s.key('quote-png',doc.name,quote)[:32],quote=quote)
